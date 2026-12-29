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


def pages_for(d, works):
    """Sections appear only when they have something in them."""
    pages = [("index", "About", ""), ("research", "Research", "research/"), ("projects", "Projects", "projects/")]
    if works:
        pages.append(("publications", "Publications", "publications/"))
    if d.get("writing"):
        pages.append(("writing", "Writing", "writing/"))
    return pages + [("cv", "CV", "cv/"), ("contact", "Contact", "contact/")]


ALTS = {
    "ablation-pipeline": "Each review is classified as written, with its negation removed, and with other words removed as a control; the study compares how often the negative label is lost.",
    "pulse-pipeline": "Pipeline: Google Play data, collectors, ETL, LLM-assisted labelling, warehouse, dashboard. Filled points mark my parts.",
    "nbr-plane": "Lines of equal Normalized Burn Ratio in the plane of near-infrared and shortwave-infrared reflectance.",
    "skikda-map": "Map of north-eastern Algeria with Skikda province highlighted on the Mediterranean coast.",
}
NARROW = {"ablation-pipeline", "pulse-pipeline", "nbr-plane"}


def figure(name, prefix, cls=""):
    sources = []
    if name in NARROW:
        sources += [(f"{name}-narrow-dark", "(max-width: 46rem) and (prefers-color-scheme: dark)"),
                    (f"{name}-narrow-light", "(max-width: 46rem)")]
    sources.append((f"{name}-dark", "(prefers-color-scheme: dark)"))
    tags = "".join(f'<source srcset="{prefix}img/gen/{f}.svg" media="{m}">' for f, m in sources)
    return (f'<figure class="diagram {cls}"><picture>{tags}<img src="{prefix}img/gen/{name}-light.svg" '
            f'alt="{e(ALTS[name])}" loading="lazy"></picture></figure>')


def mi(x):
    return f"<mi>{x}</mi>"


def mo(x):
    return f"<mo>{x}</mo>"


def paren(symbol):
    return f'<mo stretchy="false">{symbol}</mo>'


def lost(argument):
    return (f'<mn>𝟏</mn>{paren("[")}<mi>f</mi>{paren("(")}{argument}{paren(")")}'
            f'{mo("≠")}<mtext>neg</mtext>{paren("]")}')


def row(left, right):
    return (f'<mtr><mtd style="text-align: right">{left}</mtd>'
            f'<mtd style="text-align: left"><mrow>{mo("=")}{right}</mrow></mtd></mtr>')


DELTA = "<msub><mi>Δ</mi><mi>i</mi></msub>"
ESTIMAND = (
    '<math display="block" aria-label="D is the average of Delta i over the reviews first labelled negative. Delta i is one if the '
    'label is lost when the negation is removed, minus the share of K controls in which it is lost."><mtable>'
    + row("<mi>D</mi>", f'<mfrac><mn>1</mn><mrow>{paren("|")}<mi>S</mi>{paren("|")}</mrow></mfrac>'
          f'<munder>{mo("∑")}<mrow><mi>i</mi>{mo("∈")}<mi>S</mi></mrow></munder>{DELTA}')
    + row(DELTA, lost("<msubsup><mi>x</mi><mi>i</mi><mo>−</mo></msubsup>")
          + f'{mo("−")}<mfrac><mn>1</mn><mi>K</mi></mfrac><munder>{mo("∑")}<mi>k</mi></munder>'
          + lost('<msub><mover><mi>x</mi><mo>~</mo></mover><mrow><mi>i</mi><mi>k</mi></mrow></msub>'))
    + '</mtable></math>')

NBR_MATH = (
    '<math display="block"><mrow><mtext>NBR</mtext><mo>=</mo><mfrac>'
    '<mrow><msub><mi>ρ</mi><mtext>NIR</mtext></msub><mo>−</mo><msub><mi>ρ</mi><mtext>SWIR</mtext></msub></mrow>'
    '<mrow><msub><mi>ρ</mi><mtext>NIR</mtext></msub><mo>+</mo><msub><mi>ρ</mi><mtext>SWIR</mtext></msub></mrow></mfrac>'
    '<mo>,</mo><mspace width="2em"/><mtext>dNBR</mtext><mo>=</mo><msub><mtext>NBR</mtext><mtext>before</mtext></msub>'
    '<mo>−</mo><msub><mtext>NBR</mtext><mtext>after</mtext></msub></mrow></math>')

EQUATIONS = {
    "darija-negation": (ESTIMAND, "S is the set of reviews first labelled negative. x⁻ is a review without its negation, "
                        "x̃ one of K controls with other words removed. A D above zero means negation matters more than any deleted word would."),
    "skikda-forest-recovery": (NBR_MATH, "ρ is surface reflectance. Fire lowers near-infrared and raises shortwave-infrared "
                               "reflectance, so a burn shows as a large positive dNBR."),
}
STUDY_FIGURES = {"ablation-pipeline": ["ablation-pipeline"], "pulse-pipeline": ["pulse-pipeline"], "skikda-map": ["skikda-map", "nbr-plane"]}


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


def status(item):
    return f'<span class="status {e(item["status"])}">{STATUSES[item["status"]]}</span>'


def annotated(aside, body, tag="section", cls="", attrs=""):
    return f'<{tag} class="annotated {cls}"{attrs}><aside>{aside}</aside><div>{body}</div></{tag}>'


def specimen():
    """The negation question, to try: a CSS-only switch between the three versions of one sentence."""
    states = [("written", "<span>اليوم</span> <b>ما</b> نقدر<b>ش</b> نحجز", "“Today I can’t book.”",
               "The two parts in burgundy carry the negation."),
              ("removed", "اليوم نقدر نحجز", "“Today I can book.”",
               "The meaning flips. A classifier that reads negation should stop saying “negative”."),
              ("control", "<b>ما</b> نقدر<b>ش</b> نحجز", "“I can’t book.”",
               "Another word is gone instead. The complaint survives, so the label should too.")]
    choices = [("written", "As written"), ("removed", "Negation removed"), ("control", "Control")]
    inputs = "".join(f'<input type="radio" name="version" id="v-{k}"{" checked" if k == "written" else ""}>' for k, _ in choices)
    stage = "".join(f'<div class="s-{k}"><p class="darija" lang="ar" dir="rtl">{text}</p><p class="gloss">{gloss}</p>'
                    f'<p class="note">{note}</p></div>' for k, text, gloss, note in states)
    labels = "".join(f'<label for="v-{k}">{label}</label>' for k, label in choices)
    return (f'<fieldset class="specimen"><legend class="hidden">Compare three versions of a constructed Darija sentence</legend>'
            f'{inputs}<div class="stage">{stage}</div><div class="choices">{labels}</div>'
            f'<p class="source">A constructed example, not taken from the study data.<br>'
            f'<a href="research/#darija-negation">How the study tests this</a></p></fieldset>')


def study(item, prefix):
    aside = f'<p>{status(item)}{e(item["kind"])}</p><p>{e(item["availability"])}</p>'
    if item.get("motivation"):
        src = item["motivation_source"]
        aside += f'<p>Burned-area figure: <a href="{e(src["url"])}">{e(src["label"])}</a></p>'
    h = [f'<div class="measure"><p class="summary">{e(item["summary"])}</p>']
    if item.get("motivation"):
        h.append(f'<p>{e(item["motivation"])}</p>')
    verb = "Planned method" if item["status"] == "planned" else "Method"
    h.append(f'<h3>{verb}</h3><ul>' + "".join(f"<li>{e(m)}</li>" for m in item["method"]) + "</ul>")
    if item.get("role"):
        h.append(f'<h3>My part</h3><p>{e(item["role"])}</p>')
    h.append("</div>")
    if item["slug"] in EQUATIONS:
        math, caption = EQUATIONS[item["slug"]]
        h.append(f'<figure class="equation">{math}<figcaption class="note">{e(caption)}</figcaption></figure>')
    for name in STUDY_FIGURES.get(item.get("figure"), []):
        h.append(figure(name, prefix, "plane" if name == "nbr-plane" else ""))
    return (f'<article class="study" id="{e(item["slug"])}"><div class="annotated"><div></div><h2>{e(item["title"])}</h2></div>'
            + annotated(aside, "".join(h), "div") + "</article>")


def works_list(works):
    out = []
    for w in works:
        title = f'<a href="{e(w["url"])}">{e(w["title"])}</a>' if w.get("url") else e(w["title"])
        line = ", ".join(e(b) for b in (w.get("type"), w.get("venue"), w.get("year")) if b)
        doi = f' DOI <a href="https://doi.org/{e(w["doi"])}">{e(w["doi"])}</a>' if w.get("doi") else ""
        src = f'<p class="note">Listed on ORCID; added by {e(w["source"])}.</p>' if w.get("source") else ""
        out.append(f'<li><h3>{title}</h3><p>{line}.{doi}</p>{src}</li>')
    return f'<ul class="entries">{"".join(out)}</ul>'


def pairs(mapping):
    return '<dl class="pairs">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in mapping) + "</dl>"


def pagehead(title, lede=""):
    return f'<header class="pagehead"><h1>{title}</h1>{f"<p>{lede}</p>" if lede else ""}</header>'


def page_bodies(d, works, prefix):
    i, aff = d["identity"], d["affiliation"]
    affiliation = f'<a href="{e(aff["url"])}">{e(aff["name"])}</a>, {e(aff["country"])}'
    questions = "".join(
        f'<li><p class="q">{e(q["text"])}</p><p>{status(q)}</p></li>' for q in d["questions"])
    current = "".join(
        f'<li><h3><a href="research/#{e(r["slug"])}">{e(r["title"])}</a></h3><p>{e(r["summary"])}</p>'
        f'<p class="note">{STATUSES[r["status"]]}. {e(r["kind"])}.</p></li>' for r in d["research"])

    bodies = {}
    bodies["index"] = (
        f'<div class="opening"><header><h1>{e(d["opening_question"])}</h1><p class="lede">{e(d["intro"])}</p>'
        f'<p class="who">{e(d["role"])} at {affiliation}.</p>{orcid_link(i, prefix)}</header>{specimen()}</div>'
        + annotated("<h2>Questions</h2><p>What I am trying to find out, and how far along each one is.</p>",
                    f'<ul class="questions">{questions}</ul>')
        + annotated('<h2>Studies</h2><p>Coursework and independent work. None of it is peer reviewed.</p>',
                    f'<ul class="entries measure">{current}</ul>')
        + annotated("<h2>Interests</h2>", pairs((x["name"], x["note"]) for x in d["interests"])))
    bodies["research"] = (pagehead("Research", "Ongoing and planned undergraduate work. Nothing here is peer reviewed.")
                          + "".join(study(r, prefix) for r in d["research"]))
    rows = []
    for p in d["engineering"]:
        name = f'<a href="{e(p["url"])}">{e(p["name"])}</a>' if p.get("url") else e(p["name"])
        note = f'<br>{e(p["note"])}' if p.get("note") else ""
        rows.append(f'<li><p class="kind">{e(p["kind"])}{note}</p><div class="measure"><h2>{name}</h2><p>{e(p["summary"])}</p>'
                    f'<p class="note">{e(", ".join(p["tags"]))}</p></div></li>')
    bodies["projects"] = (pagehead("Projects", f'Software I have built, mostly alone. More is on <a href="https://github.com/{e(i["github"])}">GitHub</a>.')
                          + f'<ul class="index">{"".join(rows)}</ul>')
    if works:
        bodies["publications"] = pagehead("Publications") + annotated("", works_list(works))
    if d.get("writing"):
        notes = "".join(f'<li><h3><a href="{e(n["url"])}">{e(n["title"])}</a></h3><p>{e(n["summary"])}</p>'
                        f'<p class="note">{e(n["date"])}</p></li>' for n in d["writing"])
        bodies["writing"] = pagehead("Writing") + annotated("", f'<ul class="entries measure">{notes}</ul>')
    cv_research = "".join(
        f'<li><h3>{e(r["title"])}</h3><p>{e(r["summary"])}</p><p class="note">{STATUSES[r["status"]]}. {e(r["kind"])}.</p></li>'
        for r in d["research"])
    cv_eng = "".join(f'<li><h3>{e(p["name"])}</h3><p>{e(p["summary"])}</p></li>' for p in d["engineering"][:4])
    contacts = "".join(f'<a href="{e(u)}">{e(u.replace("mailto:", "").replace("https://", "").replace("www.", ""))}</a>'
                       for _, u in profile_links(i)[:3])
    pubs = annotated("<h2>Publications</h2>", works_list(works)) if works else ""
    bodies["cv"] = (
        f'<header class="pagehead cv-head"><h1>{e(i["name"])}</h1><p class="contacts">{contacts}</p>{orcid_link(i, prefix)}'
        f'<p class="screen-only"><a href="{prefix}lina-boussiala-cv.pdf">Download this CV as a PDF</a></p></header>'
        + annotated("<h2>Education</h2>", f'<h3>{e(aff["name"])}</h3><p>{e(d["role"])}. Expected graduation {e(d["graduation"])}.</p>')
        + annotated("<h2>Interests</h2>", f'<p class="measure">{e("; ".join(x["name"] for x in d["interests"]))}.</p>')
        + annotated("<h2>Research in progress</h2>", f'<ul class="entries measure">{cv_research}</ul>') + pubs
        + annotated("<h2>Engineering</h2>", f'<ul class="entries measure">{cv_eng}</ul>')
        + annotated("<h2>Skills</h2>", pairs((k, ", ".join(v)) for k, v in d["expertise"].items())))
    ids = [(label, f'<a rel="me" href="{e(url)}">{e(url.replace("mailto:", "").replace("https://", "").replace("www.", ""))}</a>')
           for label, url in profile_links(i)]
    if i.get("orcid"):
        ids.insert(0, ("ORCID", orcid_link(i, prefix)))
    listing = "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in ids)
    bodies["contact"] = (pagehead("Contact", "I am interested in research internships, and in talking about Darija, evaluation and satellite data.")
                         + annotated("", f'<dl class="pairs contact-list">{listing}</dl>'))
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


def shell(d, pages, key, path, title, body, prefix, ld):
    i = d["identity"]
    full_title = i["name"] if key == "index" else f"{title} | {i['name']}"
    canonical = f"{d['site_url']}/{path}"
    desc = f"{d['role']} at {d['affiliation']['name']}. {d['headline']}"
    nav = "".join(
        f'<a href="{prefix + p or "./"}"{" aria-current=" + chr(34) + "page" + chr(34) if k == key else ""}>{label}</a>'
        for k, label, p in pages)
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
<meta name="theme-color" content="#f5efe3" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#181513" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{prefix}img/favicon.svg" type="image/svg+xml">
<link rel="preload" href="{prefix}fonts/newsreader-latin-standard-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}style.css">
{ld_tag}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<nav aria-label="Main"><a class="brand" href="{prefix or './'}"><img src="{prefix}img/favicon.svg" alt="">{e(i['name'])}</a><div>{nav}</div></nav>
<main id="main">
{body}
</main>
<footer><p>{e(i['name'])}, {e(d['affiliation']['name'])}</p><p>No cookies or tracking. <a href="https://github.com/{e(i['github'])}/{e(i['github'])}.github.io">Read the source</a></p></footer>
</body>
</html>
"""


def profile_readme(d, works):
    i, aff, site = d["identity"], d["affiliation"], d["site_url"]

    def pic(name, alt, width="100%", narrow=False):
        sources = ""
        if narrow:
            sources = (f'  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/{name}-narrow-dark.svg">\n'
                       f'  <source media="(max-width: 600px)" srcset="assets/{name}-narrow-light.svg">\n')
        return (f'<picture>\n{sources}  <source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">\n'
                f'  <img src="assets/{name}-light.svg" width="{width}" alt="{e(alt)}">\n</picture>')

    out = ["<!-- Generated from data/profile.yaml in bslleen/bslleen.github.io. Edit there, not here. -->", "",
           pic("banner", f"{i['name']}. {d['opening_question']} A constructed Darija sentence meaning 'Today I can't book', with its negation marked."), "",
           "<br>", "",
           f"{d['intro']}", "",
           f"{d['role']} at [{aff['name']}]({aff['url']}), {aff['country']}.", ""]
    links = [("Academic site", site), ("CV", f"{site}/cv/")]
    if i.get("orcid"):
        links.insert(0, (f"ORCID {i['orcid']}", f"https://orcid.org/{i['orcid']}"))
    links += [(label, url) for label, url in profile_links(i) if label != "GitHub"]
    out += ["&emsp;".join(f"[{label}]({url})" for label, url in links), "", "<br>", "", "## Questions", ""]
    out += [f"- {q['text']} *{STATUSES[q['status']]}.*" for q in d["questions"]]
    out += ["", "<br>", "", "## Studies", ""]
    for r in d["research"]:
        out += [f"### [{r['title']}]({site}/research/#{r['slug']})", "", r["summary"], ""]
        if r.get("role"):
            out += [r["role"], ""]
        if r["slug"] == "darija-negation":
            out += [pic("ablation-pipeline", ALTS["ablation-pipeline"], narrow=True), "",
                    "The quantity of interest, over reviews $S$ first labelled negative, with $K$ controls each:", "",
                    r"$$D=\frac{1}{|S|}\sum_{i\in S}\Delta_i$$", "",
                    r"$$\Delta_i=\mathbf{1}[f(x_i^{-})\neq\text{neg}]-\frac{1}{K}\sum_{k}\mathbf{1}[f(\tilde{x}_{ik})\neq\text{neg}]$$", ""]
        out += [f"*{STATUSES[r['status']]}. {r['kind']}. {r['availability']}*", ""]
    out += ["<br>", "", "## Software", ""]
    for p in d["engineering"]:
        name = f"[**{p['name']}**]({p['url']})" if p.get("url") else f"**{p['name']}** ({p.get('note', '').lower()})"
        out.append(f"- {name}. {p['summary']} *{', '.join(p['tags'])}.*")
    if works:
        out += ["", "## Publications and preprints", ""]
        for w in works:
            title = f"[{w['title']}]({w['url']})" if w.get("url") else w["title"]
            meta = ", ".join(str(x) for x in (w.get("type"), w.get("venue"), w.get("year")) if x)
            doi = f" DOI: [{w['doi']}](https://doi.org/{w['doi']})" if w.get("doi") else ""
            out.append(f"- {title}. {meta}.{doi}")
    out += ["", "<br>", "", "## Interests and tools", ""]
    out.append("; ".join(x["name"] for x in d["interests"]) + ".")
    out += [""] + [f"- *{k}:* {', '.join(v)}" for k, v in d["expertise"].items()]
    return "\n".join(out) + "\n"


def build(data=None, out=OUT):
    d = data or load()
    works = all_works(d)
    pages = pages_for(d, works)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "static", out)
    ld = json_ld(d, works)
    for key, title, path in pages:
        prefix = "../" if path else ""
        target = out / path / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(shell(d, pages, key, path, title, page_bodies(d, works, prefix)[key], prefix, ld))
    # GitHub Pages serves 404.html from any depth, so its links must be root-absolute.
    (out / "404.html").write_text(shell(d, pages, "404", "404.html", "Page not found",
                                        pagehead("Page not found", '<a href="/">Go to the start page</a>'), "/", ld))
    urls = "".join(f"<url><loc>{e(d['site_url'])}/{p}</loc></url>" for _, _, p in pages)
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
