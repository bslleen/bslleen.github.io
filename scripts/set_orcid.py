#!/usr/bin/env python3
"""Set your ORCID iD everywhere it belongs.

    python scripts/set_orcid.py 0000-0000-0000-0000
    python scripts/set_orcid.py 0000-0000-0000-0000 --authenticated
    python scripts/set_orcid.py <iD> --citation ../other-repo/CITATION.cff ../other-repo/codemeta.json

Use --authenticated only after linking the iD through ORCID sign-in
(GitHub Settings > Public profile > ORCID iD).
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from orcid import is_valid_orcid  # noqa: E402

PROFILE = Path(__file__).resolve().parent.parent / "data" / "profile.yaml"


def set_in_profile(text, orcid, authenticated):
    text, n = re.subn(r"(?m)^(  orcid:)[^#\n]*", rf"\1 {orcid}   ", text)
    text, m = re.subn(r"(?m)^(  orcid_authenticated:)[^#\n]*", rf"\1 {str(authenticated).lower()}   ", text)
    if n != 1 or m != 1:
        raise SystemExit("could not find the orcid fields in data/profile.yaml")
    return text


def set_in_cff(text, orcid):
    """Add or replace `orcid:` for the author whose family name is Boussiala."""
    url = f"https://orcid.org/{orcid}"
    text = re.sub(r'(?m)^[ \t]*#?[ \t]*orcid:.*\n', "", text)
    text, n = re.subn(r'(?m)^([ \t]*)(- |  )(family-names: "?Boussiala"?)\n',
                      lambda m: f'{m[1]}{m[2]}{m[3]}\n{m[1]}  orcid: "{url}"\n', text)
    if not n:
        raise SystemExit("no author with family-names Boussiala found")
    return text


def set_in_codemeta(text, orcid):
    data = json.loads(text)
    found = False
    for person in data.get("author", []) + data.get("maintainer", []):
        if person.get("familyName") == "Boussiala":
            person["@id"] = f"https://orcid.org/{orcid}"
            found = True
    if not found:
        raise SystemExit("no author with familyName Boussiala found")
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orcid")
    ap.add_argument("--authenticated", action="store_true")
    ap.add_argument("--citation", nargs="*", default=[], type=Path)
    args = ap.parse_args()
    if not is_valid_orcid(args.orcid):
        raise SystemExit(f"{args.orcid} is not a valid ORCID iD (check the digits)")
    PROFILE.write_text(set_in_profile(PROFILE.read_text(), args.orcid, args.authenticated))
    print(f"updated {PROFILE}")
    for path in args.citation:
        fn = set_in_codemeta if path.name == "codemeta.json" else set_in_cff
        path.write_text(fn(path.read_text(), args.orcid))
        print(f"updated {path}")


if __name__ == "__main__":
    main()
