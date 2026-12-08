# Public excavation record

`entries.json` is the single public entry source. The static site uses a pinned,
checksummed snapshot; it never fetches GitHub in the browser or during offline builds.

## Add an entry

1. Open **Submit an excavation / sighting** in the repository's Issues interface,
   or propose a pull request appending one object to `record/entries.json`.
2. Retain every section 8 field exactly. Add `date_added`, `type`, `title`, `note`.
   Use a unique `lia-…` ID; use HTTP(S) source references. Dates/cutoffs that are
   unknown must be explicitly described as unknown. Distinguish a suggestion from
   a performed test, proof or novelty search.
3. Types: `example`, `counterfactual`, `submission`, `rediscovery`, `practice`. Statuses:
   `candidate`, `corroborated`, `validated`, `rediscovered`, `rejected`, `unresolved`.
   A `practice` entry records LIA being practised (a tool, method or workflow) and
   makes no section 8 finding: its `status` must be the empty string, and the record
   page shows no status label for it. Every other type requires one of the statuses.
   Latency classes: `archival`, `relational`, `inferential`, `contextual`,
   `representational` (multiple classes separated by comma-space).
4. Never edit, reorder or remove prior entries. Append a new ID and state
   `Supersedes <prior ID>` in `note` when correcting evidence or changing status.
   Rejected findings stay in the record.
5. Run `python3 scripts/record.py --validate-only` and
   `python3 -m unittest discover -s tests -v`. The validator compares entries with
   committed HEAD by default. CI uses `--baseline-ref <PR-base-or-pre-push-SHA>`;
   reviewers must use the pre-change baseline, not the amended branch's HEAD.
   `type` and the other index metadata are record-page fields, not additions to §8.

## Add a revision row

Land the manuscript amendment on **main** first (never export a feature branch or
GitHub's temporary PR merge). From a full checkout of the published main, run
`python3 scripts/record.py`, then commit the generated export in a follow-up data
commit. PR CI validates entries only; published history is generated after landing.
It derives `record/revisions.json` from
first-parent Git history affecting `LIA.md` or `longform/`; each content-changing
commit adds a row per edition, preserving commit, tree and paths. The first
founding row uses the version/date printed in the text (v0.1, 2026-11-25).
Subsequent rows use commit dates. Complete Git history is required; an existing
revision baseline prevents a shallow or rewritten history from silently deleting
rows. This contribution workflow does not authorize modifying any founding text.

## Refresh the static site

With the public repository and site checked out locally, from the site root:

```
python3 scripts/build-lia-record.py --refresh /absolute/path/to/public-repo
python3 scripts/build-lia-record.py
```

Refresh validates entries against public HEAD, generates public revision metadata,
collects the site's published reader history, copies entry/revision snapshots and
pins both repository HEADs plus SHA-256 checksums in `public/lia/data/provenance.json`.
It also pins the public validator/generator as `scripts/lia-record-schema.py`.
Review and commit the public data change before the final production refresh so
the public commit resolves to the exact entry bytes; uncommitted entries are still
checksummed but do not yet have a resolvable commit permalink. Commit snapshots
and the pinned validator with the site change. Ordinary builds are fully offline.

Publication of either repository is a separate, authorized operation.
