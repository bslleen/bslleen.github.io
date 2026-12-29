# Academic identity: how the pieces connect

```
ORCID iD ──► profile.yaml ──► website (JSON-LD) ──► profile README
   │                              ▲
   └─ public works API ───────────┘   (weekly)
GitHub release ──► Zenodo ──► DOI ──► ORCID record and CITATION.cff
Hugging Face model or dataset card ──► repository and DOI
Google Scholar ◄── indexes papers and preprints once they exist
```

| Service | What it adds | State | When to act |
|---|---|---|---|
| ORCID | One identifier that stays yours across names, universities and publishers | Not configured | Now: free, 5 minutes |
| GitHub | Code, history, issues, releases | Live | |
| Website | One page you control, with structured metadata | Live | |
| Zenodo | An archived, citable copy of a release, with a DOI | Not connected | When a repository is public, licensed and worth citing |
| DOI | A permanent link to one exact version | None | Comes from Zenodo or a publisher. Cannot be undone |
| Google Scholar | Citation tracking | Not eligible yet | After a paper or preprint is public |
| Hugging Face | Models and datasets with cards | No artefact yet | When you train a model you are allowed to share |

## ORCID (do this first)

1. Register at <https://orcid.org/register>. Add your education at Université 8 Mai 1945 – Guelma.
2. In GitHub, open **Settings → Public profile → ORCID iD → Connect your ORCID iD** and sign in.
   This is the authenticated link: it proves the account and the iD are both yours.
3. Run `python scripts/set_orcid.py <your-iD> --authenticated`, commit and push.

The iD then appears on the website, the CV, the structured data and (after the weekly
sync) the profile README. Publications you make public in ORCID are listed automatically
and labelled with whoever added them.

Display follows the [ORCID iD display guidelines](https://info.orcid.org/documentation/integration-guide/orcid-id-display-guidelines):
the full `https://orcid.org/...` form with the unaltered iD icon. A static site cannot run
ORCID sign-in itself, so without step 2 the iD is shown with the unauthenticated icon.

## Zenodo (later)

1. Sign in at <https://zenodo.org> with ORCID, open the GitHub settings page and switch on one public repository.
2. Choose a licence first. Copy `docs/templates/zenodo.json` to `.zenodo.json`, or rely on `CITATION.cff`.
   If both files exist, Zenodo reads only `.zenodo.json`
   ([Zenodo help](https://help.zenodo.org/docs/github/describe-software/zenodo-json)).
3. Publish a GitHub release. **The DOI is permanent**: do not release unfinished or group work
   without your co-authors' agreement.

## Google Scholar and Hugging Face

Create a Scholar profile once something of yours is indexed, then set `google_scholar` in
`data/profile.yaml`. Create a Hugging Face account when you have a model or dataset to share,
with a card stating data sources, licences, evaluation and limits, then set `huggingface`.
