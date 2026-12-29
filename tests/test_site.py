import io
import json
import re
import sys
import urllib.error
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build  # noqa: E402
import orcid  # noqa: E402
import set_orcid  # noqa: E402

DEMO = "0000-0002-1825-0097"  # ORCID's documented example record (Josiah Carberry)


@pytest.mark.parametrize("value,ok", [(DEMO, True), ("0000-0002-1694-233X", True),
                                      ("0000-0002-1825-0098", False), ("0000000218250097", False), ("", False)])
def test_orcid_check_digit(value, ok):
    assert orcid.is_valid_orcid(value) is ok


def test_parse_works_takes_preferred_summary_and_builds_doi_link():
    def summary(title, index):
        return {"display-index": index, "title": {"title": {"value": title}}, "type": "journal-article",
                                    "publication-date": {"year": {"value": "2012"}}, "source": {"source-name": {"value": "Crossref"}},
                                    "external-ids": {"external-id": [{"external-id-type": "doi", "external-id-value": "10.5555/1",
                                                                      "external-id-relationship": "self"}]}}

    [work] = orcid.parse_works({"group": [{"work-summary": [summary("old", "0"), summary("preferred", "2")]}]})
    assert work["title"] == "preferred"
    assert work["url"] == "https://doi.org/10.5555/1"
    assert work["type"] == "journal article"


def test_parse_works_drops_unsafe_links():
    payload = {"group": [{"work-summary": [{"title": {"title": {"value": "x"}}, "url": {"value": "javascript:alert(1)"}}]}]}
    assert orcid.parse_works(payload)[0]["url"] is None


def test_fetch_retries_rate_limit_then_succeeds():
    calls = []

    def opener(request, timeout):
        calls.append(request.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(request.full_url, 429, "slow down", {}, None)
        return io.BytesIO(b'{"group": []}')

    assert orcid.fetch_works(DEMO, opener=opener, sleep=lambda s: None) == []
    assert len(calls) == 2


def test_failed_sync_keeps_cached_records(tmp_path, monkeypatch):
    cache = tmp_path / "works.json"
    cache.write_text('[{"title": "kept"}]')
    monkeypatch.setattr(build, "WORKS", cache)

    def fail(_):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(build, "fetch_works", fail)
    build.sync_works({"identity": {"orcid": DEMO}})
    assert "kept" in cache.read_text()


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    return build.build(out=tmp_path_factory.mktemp("site") / "out")


def test_pages_are_accessible_basics(site):
    for path in site.rglob("*.html"):
        page = Page(path.read_text())
        names = [t for t, _ in page.tags]
        assert names.count("h1") == 1, path
        assert names.count("main") == 1, path
        assert ("html", {"lang": "en"}) in page.tags, path
        assert all("alt" in a for t, a in page.tags if t == "img"), path


def test_internal_links_resolve(site):
    for path in site.rglob("*.html"):
        for _tag, attrs in Page(path.read_text()).tags:
            for key in ("href", "src", "srcset"):
                url = attrs.get(key)
                if not url or re.match(r"(https?:|mailto:|#)", url):
                    continue
                if url.endswith(".pdf"):
                    continue  # the CV PDF is printed by the deploy workflow
                base = site if url.startswith("/") else path.parent
                target = (base / url.lstrip("/").split("#")[0]).resolve()
                if target.is_dir():
                    target = target / "index.html"
                assert target.exists(), f"{path.relative_to(site)} -> {url}"


def test_no_third_party_assets(site):
    for path in site.rglob("*.html"):
        for tag, attrs in Page(path.read_text()).tags:
            if tag in ("img", "source", "script") or (tag == "link" and attrs.get("rel") in ("stylesheet", "preload")):
                url = attrs.get("src") or attrs.get("srcset") or attrs.get("href") or ""
                assert not url.startswith(("http:", "https:", "//")), url


def test_no_orcid_is_shown_until_configured(site):
    data = build.load()
    if data["identity"].get("orcid"):
        pytest.skip("ORCID configured")
    assert "orcid.org" not in (site / "contact" / "index.html").read_text()
    assert "0000-0000" not in (site / "profile-readme.md").read_text()


def test_configured_orcid_reaches_every_surface(tmp_path):
    data = build.load()
    data["identity"]["orcid"] = DEMO
    out = build.build(data, tmp_path / "out")
    url = f"https://orcid.org/{DEMO}"
    for page in ("index.html", "cv/index.html", "contact/index.html", "profile-readme.md"):
        assert url in (out / page).read_text(), page
    ld = re.search(r'application/ld\+json">(.*?)</script>', (out / "index.html").read_text()).group(1)
    assert json.loads(ld)[0]["@id"] == url
    assert "orcid-id-unauthenticated.png" in (out / "contact" / "index.html").read_text()


def test_set_orcid_round_trip():
    text = (ROOT / "data" / "profile.yaml").read_text()
    updated = set_orcid.set_in_profile(text, DEMO, True)
    import yaml
    identity = yaml.safe_load(updated)["identity"]
    assert identity["orcid"] == DEMO and identity["orcid_authenticated"] is True
    cff = 'authors:\n  - family-names: Boussiala\n    given-names: Lina\n'
    once = set_orcid.set_in_cff(cff, DEMO)
    assert yaml.safe_load(once)["authors"][0]["orcid"].endswith(DEMO)
    assert set_orcid.set_in_cff(once, DEMO) == once


def _ratio(a, b):
    def lum(h):
        rgb = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, bl = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_colour_contrast_meets_wcag_aa():
    css = (ROOT / "static" / "style.css").read_text()
    blocks = re.findall(r":root \{(.*?)\}", css, re.S)[:2]  # light, dark
    for block in blocks:
        c = dict(re.findall(r"--(\w+): (#[0-9a-f]{6})", block))
        for fg in ("ink", "muted", "accent"):
            for bg in ("paper", "soft"):
                assert _ratio(c[fg], c[bg]) >= 4.5, (fg, bg, c[fg], c[bg])


def test_empty_sections_are_hidden_until_they_have_content(tmp_path):
    data = build.load()
    data["identity"]["orcid"] = None
    data["writing"] = []
    out = build.build(data, tmp_path / "empty")
    home = (out / "index.html").read_text()
    for name in ("publications", "writing"):
        assert not (out / name).exists()
        assert f'href="{name}/"' not in home

    data["publications"] = [{"title": "Fixture paper", "year": "2030"}]
    data["writing"] = [{"title": "Fixture note", "url": "https://example.org", "date": "2030-01-01", "summary": "x"}]
    out = build.build(data, tmp_path / "full")
    assert "Fixture paper" in (out / "publications" / "index.html").read_text()
    assert "Fixture note" in (out / "writing" / "index.html").read_text()
    assert 'href="writing/"' in (out / "index.html").read_text()
