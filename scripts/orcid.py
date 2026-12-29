"""ORCID iD validation and reading public works (stdlib only).

Uses the ORCID public API, https://pub.orcid.org/v3.0/{iD}/works, which returns
only what the record owner has made public. One request per run, far below the
anonymous rate limits.
"""
import json
import re
import time
import urllib.error
import urllib.request

API = "https://pub.orcid.org/v3.0/{}/works"
USER_AGENT = "academic-site-sync/1.0"


def is_valid_orcid(orcid):
    """Format and ISO 7064 MOD 11-2 check digit."""
    if not re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", orcid or ""):
        return False
    digits = orcid.replace("-", "")
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    return digits[-1] == ("X" if check == 10 else str(check))


def _value(node, *keys):
    for key in keys:
        if not isinstance(node, dict):
            return None
        node = node.get(key)
    return node


def parse_works(payload):
    """One entry per work group, using the record owner's preferred version."""
    works = []
    for group in payload.get("group", []):
        summaries = group.get("work-summary") or []
        if not summaries:
            continue
        w = max(summaries, key=lambda s: int(s.get("display-index") or 0))
        title = _value(w, "title", "title", "value")
        if not title:
            continue
        ids = _value(w, "external-ids", "external-id") or []
        doi = next((i.get("external-id-value") for i in ids
                    if i.get("external-id-type") == "doi" and i.get("external-id-relationship") == "self"), None)
        url = f"https://doi.org/{doi}" if doi else _value(w, "url", "value")
        if url and not url.startswith(("https://", "http://")):
            url = None
        works.append({
            "title": title,
            "type": (w.get("type") or "other").replace("-", " "),
            "year": _value(w, "publication-date", "year", "value"),
            "venue": _value(w, "journal-title", "value"),
            "doi": doi,
            "url": url,
            "source": _value(w, "source", "source-name", "value"),
        })
    return sorted(works, key=lambda x: (x["year"] or "0", x["title"]), reverse=True)


def fetch_works(orcid, attempts=3, opener=urllib.request.urlopen, sleep=time.sleep):
    if not is_valid_orcid(orcid):
        raise ValueError(f"not a valid ORCID iD: {orcid!r}")
    request = urllib.request.Request(API.format(orcid), headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    for attempt in range(1, attempts + 1):
        try:
            with opener(request, timeout=30) as response:
                return parse_works(json.load(response))
        except urllib.error.HTTPError as err:
            if err.code not in (429, 500, 502, 503, 504) or attempt == attempts:
                raise
        except urllib.error.URLError:
            if attempt == attempts:
                raise
        sleep(2 ** attempt)
    raise RuntimeError("unreachable")
