# bslleen.github.io

Academic site of Lina Boussiala: <https://bslleen.github.io>

Static HTML built from one file, [`data/profile.yaml`](data/profile.yaml). No JavaScript,
cookies, analytics or third-party requests.

## Run it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python scripts/build.py --sync
python -m http.server -d _site      # http://localhost:8000
```

## How updates flow

| You change | What happens |
|---|---|
| `data/profile.yaml` and push | Tests run, the site and CV PDF are rebuilt and deployed |
| Your public ORCID works | Picked up by the weekly build (Mondays) |
| Anything above | [`bslleen/bslleen`](https://github.com/bslleen/bslleen) copies the new README within a week (or run its workflow by hand) |

GitHub switches off scheduled workflows in a public repository after 60 days without
activity. If the weekly runs stop, re-enable them in the Actions tab.

## Design

Warm ivory, deep charcoal and one muted burgundy; Newsreader throughout, with its display
cut for headings. A wide margin holds status and sources. Burgundy marks the thing under
study, as in the Darija negation on the opening page. Publications and Writing appear only
once they have content.

## Figures

The SVGs in `static/img/gen/` are drawn by `scripts/make_assets.py`, with text converted
to paths. Edit the script, run it, commit the output.

## Identifiers

See [docs/ACADEMIC_IDENTITY.md](docs/ACADEMIC_IDENTITY.md).

## Credits

Newsreader and Noto Naskh Arabic are used under the SIL Open Font License
(texts in `static/fonts/`). Map boundaries © OpenStreetMap contributors (ODbL), via
geoBoundaries. The ORCID iD icon belongs to ORCID and is used under its brand guidelines.

No licence is granted for the site's text and design.
