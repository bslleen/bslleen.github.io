#!/usr/bin/env python3
"""Build the site and the GitHub profile README from data/profile.yaml.

    python scripts/build.py            # writes _site/
    python scripts/build.py --sync     # first refreshes data/works.json from ORCID

Output includes _site/profile-readme.md, which the bslleen/bslleen repository
pulls on a schedule, and _site/profile.json for reuse.
"""
import argparse
import datetime as dt
import html
import json
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from orcid import fetch_works, is_valid_orcid  # noqa: E402

OUT = ROOT / "_site"
WORKS = ROOT / "data" / "works.json"
STATUSES = {"ongoing": "Ongoing", "planned": "Planned", "completed": "Completed", "published": "Published"}
PAGES = [("index", "About", ""), ("research", "Research", "research/"), ("projects", "Projects", "projects/"),
         ("publications", "Publications", "publications/"), ("writing", "Writing", "writing/"),
         ("cv", "CV", "cv/"), ("contact", "Contact", "contact/")]


def e(value):
    return html.escape(str(value), quote=True)


def load(path=ROOT / "data" / "profile.yaml"):
    data = yaml.safe_load(Path(path).read_text())
    orcid = data["identity"].get("orcid")
    if orcid and not is_valid_orcid(str(orcid)):
        raise SystemExit(f"data/profile.yaml: invalid ORCID iD {orcid!r}")
    for item in data["research"]:
        if item["status"] not in STATUSES:
            raise SystemExit(f"{item['slug']}: unknown status {item['status']!r}")
    for q in data["questions"]:
        if q["status"] not in STATUSES:
            raise SystemExit(f"question: unknown status {q['status']!r}")
    return data


def sync_works(data):
    """Refresh data/works.json. A failed request keeps the last good copy."""
    orcid = data["identity"].get("orcid")
    if not orcid:
        WORKS.write_text("[]\n")
        return
    try:
        works = fetch_works(str(orcid))
    except Exception as err:  # network problems must not break the deploy
        print(f"::warning::ORCID sync failed, keeping cached records: {err}")
        return
    WORKS.write_text(json.dumps(works, indent=2, ensure_ascii=False) + "\n")


def all_works(data):
    cached = json.loads(WORKS.read_text()) if WORKS.exists() and data["identity"].get("orcid") else []
    manual = data.get("publications") or []
    known = {w["doi"].lower() for w in manual if w.get("doi")}
    return manual + [w for w in cached if not (w.get("doi") and w["doi"].lower() in known)]


def figure(name, alt, prefix):
    return (f'<figure class="diagram" tabindex="0" aria-label="Diagram (scrolls sideways on small screens)"><picture>'
            f'<source srcset="{prefix}img/gen/{name}-dark.svg" media="(prefers-color-scheme: dark)">'
            f'<img src="{prefix}img/gen/{name}-light.svg" alt="{e(alt)}" loading="lazy"></picture></figure>')


ALTS = {
    "ablation-pipeline": "Each review is classified unchanged, with its negation removed, and with random words removed as a control; the study compares how often the negative label changes.",
    "pulse-pipeline": "Pipeline: Google Play data, scheduled collectors, ETL, LLM-assisted labelling, warehouse, dashboard.",
    "skikda-map": "Map of northern Algeria with Skikda province highlighted on the eastern Mediterranean coast.",
}


def orcid_link(identity, prefix):
    orcid = identity.get("orcid")
    if not orcid:
        return ""
    url = f"https://orcid.org/{orcid}"
    icon = "orcid-id.svg" if identity.get("orcid_authenticated") else "orcid-id-unauthenticated.png"
    cls = "orcid" if identity.get("orcid_authenticated") else "orcid unauth"
    return f'<a class="{cls}" href="{e(url)}" rel="me"><img src="{prefix}img/{icon}" alt="ORCID iD"> {e(url)}</a>'


def profile_links(identity):
    links = [("GitHub", f"https://github.com/{identity['github']}"), ("Email", f"mailto:{identity['email']}")]
    for key, label in [("linkedin", "LinkedIn"), ("google_scholar", "Google Scholar"), ("huggingface", "Hugging Face"),
                       ("engineering_portfolio", "Engineering portfolio")]:
        if identity.get(key):
            links.append((label, identity[key]))
    return links


def research_block(item, prefix, level=2, full=True):
    h = [f'<article class="entry" id="{e(item["slug"])}">',
         f'<p class="meta"><span class="status {e(item["status"])}">{STATUSES[item["status"]]}</span> {e(item["kind"])}</p>',
         f'<h{level}>{e(item["title"])}</h{level}>', f'<p>{e(item["summary"])}</p>']
    if full:
        if item.get("motivation"):
            src = item["motivation_source"]
            h.append(f'<p>{e(item["motivation"])} <a class="source" href="{e(src["url"])}">Source: {e(src["label"])}</a></p>')
        verb = "Planned method" if item["status"] == "planned" else "Method"
        h.append(f'<h{level + 1}>{verb}</h{level + 1}><ul>' + "".join(f"<li>{e(m)}</li>" for m in item["method"]) + "</ul>")
        if item.get("figure"):
            h.append(figure(item["figure"], ALTS[item["figure"]], prefix))
        if item.get("role"):
            h.append(f'<p><strong>Contribution.</strong> {e(item["role"])}</p>')
        h.append(f'<p class="note">{e(item["availability"])}</p>')
    h.append("</article>")
    return "".join(h)


def engineering_list(projects):
    rows = []
    for p in projects:
        name = f'<a href="{e(p["url"])}">{e(p["name"])}</a>' if p.get("url") else e(p["name"])
        note = f' <span class="note">({e(p["note"])})</span>' if p.get("note") else ""
        rows.append(f'<li class="row"><div><h3>{name}{note}</h3><p class="meta">{e(p["kind"])}</p></div>'
                    f'<div><p>{e(p["summary"])}</p><p class="tags">{e(" · ".join(p["tags"]))}</p></div></li>')
    return f'<ul class="rows">{"".join(rows)}</ul>'


def works_list(works):
    if not works:
        return ('<p>No publications or preprints yet. Work in progress is listed under '
                '<a href="../research/">research</a> and is not presented as published.</p>')
    out = []
    for w in works:
        title = f'<a href="{e(w["url"])}">{e(w["title"])}</a>' if w.get("url") else e(w["title"])
        bits = [w.get("type"), w.get("venue"), w.get("year")]
        line = " · ".join(e(b) for b in bits if b)
        doi = f' · DOI <a href="https://doi.org/{e(w["doi"])}">{e(w["doi"])}</a>' if w.get("doi") else ""
        src = f'<p class="note">Listed on ORCID; added by {e(w["source"])}.</p>' if w.get("source") else ""
        out.append(f'<li><h3>{title}</h3><p class="meta">{line}{doi}</p>{src}</li>')
    return f'<ul class="works">{"".join(out)}</ul>'


def expertise_table(expertise):
    return '<dl class="pairs">' + "".join(
        f"<dt>{e(k)}</dt><dd>{e(', '.join(v))}</dd>" for k, v in expertise.items()) + "</dl>"


def page_bodies(d, works, prefix):
    i, aff = d["identity"], d["affiliation"]
    affiliation = f'<a href="{e(aff["url"])}">{e(aff["name"])}</a>, {e(aff["country"])}'
    questions = "".join(
        f'<li><p class="q">{e(q["text"])}</p><p class="meta"><span class="status {e(q["status"])}">{STATUSES[q["status"]]}</span></p></li>'
        for q in d["questions"])
    interests = "".join(f"<dt>{e(x['name'])}</dt><dd>{e(x['note'])}</dd>" for x in d["interests"])
    research_index = "".join(research_block(r, prefix, 3, full=False).replace(
        f'<h3>{e(r["title"])}</h3>', f'<h3><a href="research/#{e(r["slug"])}">{e(r["title"])}</a></h3>') for r in d["research"])

    bodies = {}
    bodies["index"] = (
        f'<header class="hero"><p class="eyebrow">{e(d["role"])} · {affiliation}</p>'
        f'<h1>{e(d["headline"])}</h1><p class="lede">{e(d["intro"])}</p>{orcid_link(i, prefix)}</header>'
        '<aside class="example" aria-label="Illustration of the negation question">'
        '<p class="darija" lang="ar" dir="rtl"><b>ما</b> نقدر<b>ش</b></p><p>“I can’t”. A constructed Darija example. '
        'The two marked parts carry the negation. Delete them and it reads “I can”. Does a classifier notice?</p></aside>'
        f'<section><h2>Research questions</h2><ol class="questions">{questions}</ol></section>'
        f'<section><h2>Current research</h2>{research_index}</section>'
        f'<section><h2>Interests</h2><dl class="pairs">{interests}</dl></section>')
    bodies["research"] = ('<header class="hero"><h1>Research</h1><p class="lede">Ongoing and planned undergraduate work. '
                          'Nothing here is peer reviewed.</p></header>'
                          + "".join(research_block(r, prefix) for r in d["research"]))
    bodies["projects"] = ('<header class="hero"><h1>Projects</h1><p class="lede">Engineering work, mostly built alone, '
                          f'on <a href="https://github.com/{e(i["github"])}">GitHub</a>.</p></header>'
                          + engineering_list(d["engineering"]))
    bodies["publications"] = f'<header class="hero"><h1>Publications</h1></header>{works_list(works)}'
    bodies["writing"] = ('<header class="hero"><h1>Technical writing</h1></header><p>No notes are published yet. '
                         'Planned topics: controls for word-deletion experiments, and collecting app-store data without losing days.</p>')
    cv_research = "".join(
        f'<li><h3>{e(r["title"])}</h3><p class="meta">{STATUSES[r["status"]]} · {e(r["kind"])}</p><p>{e(r["summary"])}</p></li>'
        for r in d["research"])
    cv_eng = "".join(f'<li><strong>{e(p["name"])}.</strong> {e(p["summary"])}</li>' for p in d["engineering"][:4])
    contact_line = " · ".join(f'<a href="{e(u)}">{e(u.replace("mailto:", "").replace("https://", ""))}</a>'
                              for _, u in profile_links(i)[:3])
    pubs = f"<section><h2>Publications</h2>{works_list(works)}</section>" if works else ""
    bodies["cv"] = (
        f'<header class="hero cv-head"><h1>{e(i["name"])}</h1><p class="meta">{contact_line}</p>{orcid_link(i, prefix)}'
        f'<p class="screen-only"><a class="button" href="{prefix}lina-boussiala-cv.pdf">Download PDF</a></p></header>'
        f'<section><h2>Education</h2><h3>{e(aff["name"])}</h3><p>{e(d["role"])}. Expected graduation {e(d["graduation"])}.</p></section>'
        f'<section><h2>Research interests</h2><p>{e("; ".join(x["name"] for x in d["interests"]))}.</p></section>'
        f'<section><h2>Research in progress</h2><ul class="works">{cv_research}</ul></section>{pubs}'
        f'<section><h2>Selected engineering</h2><ul>{cv_eng}</ul></section>'
        f'<section><h2>Skills</h2>{expertise_table(d["expertise"])}</section>')
    ids = "".join(f'<dt>{e(label)}</dt><dd><a rel="me" href="{e(url)}">{e(url.replace("mailto:", ""))}</a></dd>'
                  for label, url in profile_links(i))
    if i.get("orcid"):
        ids = f"<dt>ORCID</dt><dd>{orcid_link(i, prefix)}</dd>" + ids
    bodies["contact"] = ('<header class="hero"><h1>Contact and identifiers</h1><p class="lede">I am interested in '
                         'research internships and in talking about Darija, evaluation and satellite data.</p></header>'
                         f'<dl class="pairs">{ids}</dl>')
    return bodies


def json_ld(d, works):
    i, aff = d["identity"], d["affiliation"]
    person = {
        "@context": "https://schema.org", "@type": "Person", "name": i["name"], "url": d["site_url"] + "/",
        "description": d["headline"], "email": "mailto:" + i["email"],
        "affiliation": {"@type": "CollegeOrUniversity", "name": aff["name"], "url": aff["url"]},
        "knowsAbout": [x["name"] for x in d["interests"]],
        "sameAs": [u for label, u in profile_links(i) if label not in ("Email",)],
    }
    if i.get("orcid"):
        url = f"https://orcid.org/{i['orcid']}"
        person["@id"] = url
        person["identifier"] = {"@type": "PropertyValue", "propertyID": "ORCID", "value": url}
        person["sameAs"].insert(0, url)
    graph = [person]
    for w in works:
        if w.get("doi"):
            graph.append({"@context": "https://schema.org", "@type": "CreativeWork", "name": w["title"],
                          "identifier": f"https://doi.org/{w['doi']}", "author": {"@type": "Person", "name": i["name"]}})
    return json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c")


def shell(d, key, path, title, body, prefix, ld):
    i = d["identity"]
    full_title = i["name"] if key == "index" else f"{title} · {i['name']}"
    canonical = f"{d['site_url']}/{path}"
    desc = f"{d['role']} at {d['affiliation']['name']}. {d['headline']}"
    nav = "".join(
        f'<a href="{prefix + p or "./"}"{" aria-current=" + chr(34) + "page" + chr(34) if k == key else ""}>{label}</a>'
        for k, label, p in PAGES)
    ld_tag = f'<script type="application/ld+json">{ld}</script>' if key in ("index", "publications") else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(full_title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="author" content="{e(i['name'])}">
<link rel="canonical" href="{e(canonical)}">
<meta property="og:type" content="profile">
<meta property="og:title" content="{e(full_title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{e(d['site_url'])}/img/og.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="{prefix}img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{prefix}fonts/newsreader-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}style.css">
{ld_tag}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<nav aria-label="Main"><a class="brand" href="{prefix or './'}">{e(i['name'])}</a><div>{nav}</div></nav>
<main id="main">
{body}
</main>
<footer><p>{e(i['name'])} · {e(d['affiliation']['name'])}</p><p>No cookies, no analytics, no third-party requests. <a href="https://github.com/{e(i['github'])}/{e(i['github'])}.github.io">Source</a></p></footer>
</body>
</html>
"""


def profile_readme(d, works):
    i, aff, site = d["identity"], d["affiliation"], d["site_url"]

    def pic(name, alt, width="100%"):
        return (f'<picture>\n  <source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">\n'
                f'  <img src="assets/{name}-light.svg" width="{width}" alt="{e(alt)}">\n</picture>')

    out = ["<!-- Generated from data/profile.yaml in bslleen/bslleen.github.io. Edit there, not here. -->", "",
           pic("banner", f"{i['name']}. {d['headline']} A constructed example: deleting the Darija negation turns 'I can't' into 'I can'."), "",
           f"{d['role']} at [{aff['name']}]({aff['url']}), {aff['country']}. {d['intro']}", ""]
    links = [("Academic site", site), ("CV", f"{site}/cv/")]
    if i.get("orcid"):
        links.insert(0, ("ORCID " + str(i["orcid"]), f"https://orcid.org/{i['orcid']}"))
    links += [(label, url) for label, url in profile_links(i) if label != "GitHub"]
    out += [" · ".join(f"[{label}]({url})" for label, url in links), "", "## Research questions", ""]
    out += [f"{n}. {q['text']} <sub>{STATUSES[q['status']].upper()}</sub>" for n, q in enumerate(d["questions"], 1)]
    out += ["", "## Research", ""]
    for r in d["research"]:
        out += [f"### [{r['title']}]({site}/research/#{r['slug']})", "",
                f"<sub>{STATUSES[r['status']].upper()} · {r['kind'].upper()}</sub>", "", r["summary"], ""]
        if r.get("role"):
            out += [r["role"], ""]
        if r["slug"] == "darija-negation":
            out += [pic("ablation-pipeline", ALTS["ablation-pipeline"]), ""]
        out += [f"<sub>{r['availability']}</sub>", ""]
    out += ["## Engineering", "", "| Project | What it is | Built with |", "|---|---|---|"]
    for p in d["engineering"]:
        name = f"[{p['name']}]({p['url']})" if p.get("url") else f"{p['name']} <sub>{p.get('note', '')}</sub>"
        out.append(f"| {name} | {p['summary']} | {', '.join(p['tags'])} |")
    out += ["", "## Interests", ""] + [f"- **{x['name']}.** {x['note']}" for x in d["interests"]]
    out += ["", "## Expertise", ""] + [f"- **{k}:** {', '.join(v)}" for k, v in d["expertise"].items()]
    if works:
        out += ["", "## Publications and preprints", ""]
        for w in works:
            title = f"[{w['title']}]({w['url']})" if w.get("url") else w["title"]
            meta = ", ".join(str(x) for x in (w.get("type"), w.get("venue"), w.get("year")) if x)
            doi = f" DOI: [{w['doi']}](https://doi.org/{w['doi']})" if w.get("doi") else ""
            out.append(f"- {title}. {meta}.{doi}")
    return "\n".join(out) + "\n"


def build(data=None, out=OUT):
    d = data or load()
    works = all_works(d)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "static", out)
    ld = json_ld(d, works)
    for key, title, path in PAGES:
        prefix = "../" if path else ""
        target = out / path / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(shell(d, key, path, title, page_bodies(d, works, prefix)[key], prefix, ld))
    # GitHub Pages serves 404.html from any depth, so its links must be root-absolute.
    (out / "404.html").write_text(shell(d, "404", "404.html", "Page not found",
                                        '<header class="hero"><h1>Page not found</h1><p><a href="/">Go to the start page</a></p></header>',
                                        "/", ld))
    urls = "".join(f"<url><loc>{e(d['site_url'])}/{p}</loc></url>" for _, _, p in PAGES)
    (out / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {d['site_url']}/sitemap.xml\n")
    (out / ".nojekyll").write_text("")
    (out / "profile.json").write_text(json.dumps({**d, "works": works, "built": dt.date.today().isoformat()},
                                                 indent=2, ensure_ascii=False) + "\n")
    (out / "profile-readme.md").write_text(profile_readme(d, works))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sync", action="store_true", help="refresh data/works.json from ORCID first")
    args = ap.parse_args()
    data = load()
    if args.sync:
        sync_works(data)
    print(f"built {build(data)}")


if __name__ == "__main__":
    main()
