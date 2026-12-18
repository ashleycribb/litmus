# Judged-paper registry — design note (Dec 13, 2026)

Implemented in `registry.py`, wired into
`orchestrate_token_efficient_pipeline.py`, tested in `test_registry.py`
(19 tests, stubbed judge, no API spend). Origin: Ashley, Dec 10 — once a
paper has been through the process, its decision record goes into a
registry; when it comes up again in another Scholar Explorer query, the
stored record adds it to the list with no re-judging and no new tokens.
Full design context in `docs/token-efficient-pipeline-dec10.md`,
"The registry — judged-paper ledger."

## Baked-in defaults (decided Dec 13, recorded here)

- **Question-map version = per-question content hash**, not a manual
  version string. Each question is hashed over (id, type, instructions,
  criteria); criteria dicts are key-sorted, criteria lists keep order
  (a score legend's order is meaning). A record stores the map
  fingerprint plus per-question hashes. Nobody has to remember to bump
  a version for staleness to be detected.
- **JSONL store now, S3A Tile 12 later; per-vault.** Storage is a
  two-method interface (`load` / `append`). The JSONL implementation
  is append-only snapshots — last snapshot per record wins on load —
  so sealing, re-judging, and demotion are visible history, never
  edits in place. One file is one researcher's corpus; there is no
  shared-registry mode.
- **Scores exposed, no ranking policy.** `query()` attaches stored
  answers to candidates and lists misses/conflicts. How relevance
  orders results or gap flags filter them is the caller's decision.

## Identity resolution

Lookup resolves identity before trusting any stored scores, in order:
normalized DOI (lowercase, resolver prefix stripped) → PMID (from
`pmid` fields, OpenAlex `ids`, or `pubmed:<id>` keys) → abstract
SHA-256 (stripped abstract, the pipeline fingerprint) → normalized
title (accent-folded, punctuation collapsed).

The motivating case: the same paper arrived once under a DOI and once
under `pubmed:41610815` and was scored twice. In the registry, the
second arrival is a hit (abstract hash / title), registering it merges
the PMID into the existing record with a "pmid learned" note, and
either identifier alone finds the record afterwards. One record, one
judging.

If different identifiers resolve to **different** records, lookup
returns `status="conflict"` with both records; `register`, `seal`, and
`rejudge_stale` raise `RegistryConflict`. Conflicts are never silently
merged — a human decides which record is the paper. The orchestrator
prints the conflict and skips the paper without spending judge calls.

Same paper, changed abstract text: identity holds but freshness does
not. Lookup flags `abstract_changed`, and the orchestrator re-judges
the full map — stored answers were judged on other words.

## Trust rule

Only sealed records are authority. Lookup and query return an
`authority` flag computed from the record's sealed state; suggestions
are visible but flagged `authority=False`. Sealing requires a named
human (`registry.seal(paper, human, expected_revision=revision)`,
orchestrator `--seal --human "Reviewer" --reviewed-revision <id>`). Obtain
the ID from the reviewed suggestion’s `review_revision`.

Re-judging a sealed record — stale subset or full — demotes it back to
a suggestion with a note naming who sealed it before. The new answers
have not passed the gate, so they do not inherit its authority.

## Staleness and partial re-judge

`staleness(record, questions)` returns changed / added / removed /
unchanged question ids. `rejudge_stale(paper, questions, judge)` sends
only changed+added to the judge in one subset call, keeps unchanged
answers byte-for-byte, drops removed questions with a note, and
restamps the map fingerprint. A fresh record spends zero judge calls.
A record with no stored map is stale on everything: unknown provenance
is not freshness.

## Orchestrator integration

- Registry at `<out-dir>/registry.jsonl` (override `--registry`).
- Lookup before judging: fresh hit skips with zero judge calls; stale
  hit re-judges only the stale subset (metadata rung only when a gap
  answer was actually re-judged); conflict skips with a flag;
  `--force` re-judges the full map.
- Judged records register in the ledger and are appended to
  `decisions-suggested.jsonl` with the pre-registry fields preserved
  (`key/title/doi/abstract_sha256/answers/status`, plus registry
  fields). Hit runs append nothing — no duplicates.
- `--seal --human --reviewed-revision` promotes only matching, current
  judgments reached by this run and rebuilds `decisions-sealed.jsonl`.
  Repeat the revision option for multiple approvals. Skipped or stale
  judgments are not exported; their prior snapshots remain in the ledger.
- Pre-registry output dirs migrate once: if the registry is empty,
  `decisions-suggested.jsonl` and `decisions-sealed.jsonl` are folded
  in (sealed legacy records keep authority). Legacy records carry no
  question map, so the current map is stamped as assumed-current at
  import and noted on the record — the old skip rule keeps working,
  and future map changes are detected against that baseline.
- Dry runs read the registry but never write it.

## What is deliberately not here

- No ranking policy (see defaults).
- No shared/multi-vault registry; per-vault by construction.
- No S3A store yet — the interface is the seam, Tile 12 is the home.
- No corpus data in the repo: tests use synthetic abstracts only.
