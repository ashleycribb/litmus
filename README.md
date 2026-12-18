# Litmus

The judgment layer for Scholar Explorer's literature review: a calibrated
question map over the Google Decisions API, plus a token-efficient pipeline
that judges a corpus paper by paper and escalates only the uncertain ones.

A litmus test for papers. It does not review a paper's validity — it screens
a corpus for what each paper is about, who it studies, and which research
gaps it touches, with a confidence on every answer.

## The question map (`run_decisions.py`, v4)

Eleven questions per paper, sent as one Decisions API call
(`gemini-decision-1`, zero generated text tokens — only input tokens billed):

- **Screening** (`noul`): `about_genai_learning`, `empirical`,
  `about_lit_review`
- **Classification** (`choice`): `population`, `method`
- **Relevance** (`score` 0–4): how central the paper is to the review
- **Gaps** (`noul`): `gap_trust_calibration`, `gap_fading`,
  `gap_attribution`, `gap_hallucination_litreview`, `gap_ontology_closed`

Each answer carries `P(yes)` and a confidence. Low confidence or a
borderline probability routes the paper to a human gate — the API never
seals anything. `run_decisions_v3.py` is the previous map, kept for history.

## The pipeline (`orchestrate_token_efficient_pipeline.py`)

Five stages, in order:

1. **Ingest** (code, not the model): GROBID via `grobid-agent`, 3Pass,
   `artifactIdentifier`. Each paper is fingerprinted (abstract SHA-256).
2. **Store**: the corpus is compiled into S3A once, at the end.
3. **Judge**: Decisions API on abstract only — ~1,700 input tokens/paper,
   0 output. The registry is checked first: a paper already judged is a
   hit and spends zero judge calls.
4. **Escalate**: band papers (any gap `P(yes)` in [0.3, 0.6], or any gap
   confidence < 0.6) get a metadata rung — OpenAlex metadata re-judges the
   gap questions only (metadata helps gaps, hurts method/population, so
   those stay abstract-only). Still band after that, the paper goes on an
   escalation queue with its full-text route (OpenAlex PDF, or the PMC
   article page when OpenAlex has no PDF) for full-text / paperlab
   verification.
5. **Register**: every judged paper enters the judged-paper registry
   (`registry.py`, `registry.jsonl` in the output dir) as a suggestion,
   and is appended to `decisions-suggested.jsonl` for compatibility.
   Suggestions become authoritative only when a reviewer approves their exact revision.

### Review and seal

1. Run the pipeline without `--seal`. Review the paper and its judgment in
   `decisions-suggested.jsonl`, then copy its `review_revision` value.
2. Rerun with the same inputs and output directory, adding
   `--seal --human "Reviewer" --reviewed-revision <id>`. Repeat
   `--reviewed-revision` for each approved judgment. Fresh cache hits
   still cost zero judge calls. If reviewing already-cached records from
   before revision IDs were introduced, `Registry(path).records` exposes
   the IDs without re-judging.

Only approved and current judgments reached in this run are written to
`decisions-sealed.jsonl`. A changed abstract, question map, or judgment
needs a fresh approval. A budget stop or judge failure cannot promote
the older judgment. Earlier snapshots remain in `registry.jsonl`.

Measured on a 5-paper smoke test (Dec 10, 2026): 9,356 input tokens total,
0 output, 1 of 5 escalated. The metadata rung reproduced a full-text
verdict on the escalated paper (attribution 0.85, hallucination 0.73)
while trust stayed borderline (0.52), so it stayed queued — the pipeline
working as designed.

## The registry (`registry.py`)

The judged-paper ledger that makes judging pay once. When a paper comes
up again — another query, another run — identity is resolved first
(normalized DOI → PMID → abstract SHA-256 → normalized title), so a
paper judged under a DOI is found when it reappears as `pubmed:<id>`,
not judged twice. Identifiers pointing at different records are a
flagged conflict, never silently merged.

- **Trust rule**: only sealed records are authority. Suggestions come
  back visible but flagged `authority=False`. Re-judging a sealed
  record demotes it — the new answers have not passed the human gate.
- **Staleness is per question**: each question is hashed over its id,
  type, instructions, and criteria. When the map changes, only changed
  or added questions are re-judged; unchanged answers are kept,
  removed questions dropped with a note.
- **Storage**: append-only JSONL behind a small load/append interface,
  per-vault by construction; an S3A Tile 12 store can replace the file
  later. Scores are exposed as stored — no ranking policy in the ledger.

Design note: `docs/registry.md`. Tests: `python3 -m unittest
test_registry` (stubbed judge, no API spend — a registry hit is proven
to spend zero judge calls).

## The cost ledger (`cost_ledger.py`)

Governance and observability for token spend, after the AWS Agent
Tokenomics pillars. `--token-budget N` sets a run ceiling and
`--per-call-token-ceiling N` a single-call ceiling; both are checked
in the loop before each judge call, and a trip stops the run cleanly
naming the limit — no call skips the check, nothing is reconciled
after the bill. At the end of a run the token ledger is summarized
as median/mean/p90 input tokens, overall and per stage, with
measured (API-reported) and estimated (local fallback) counts kept
separate, so cost numbers come from the pipeline itself. Tokens are
the durable record; dollars are computed only when a rate is passed
in, never baked in. Tests: `python3 -m unittest test_cost_ledger`.

## Probes

- `run_metadata_pilot.py` — abstract-only vs abstract + OpenAlex metadata.
- `run_missed_gaps_probe.py` / `run_missed_gaps_full.py` — extra gap
  questions (evaluation, learning outcomes, longitudinal, equity,
  interaction) over the corpus.
- `run_token_probe.py` / `run_token_full.py` — token-use gap probe.
- `run_ontology_pilot.py` — hallucination-taxonomy placement decisions
  for the OWL ontology.
- `run_pdf_pilot.py` — full-text verification of band papers from PDFs.
- `fetch_missing_abstracts.py` / `fetch_remaining_abstracts.py` — bulk
  abstract recovery (OpenAlex / Crossref).

## Setup

- A Google Decisions API key (`gemini-decision-1`). The scripts call a
  small helper that swaps the key in; the key itself never appears in
  this repo. Set `DECISIONS_HELPER` to your helper's path, or edit the
  default in `run_decisions.py`.
- OpenAlex (free tier) for the metadata rung. Set `OPENALEX_HELPER` to
  your OpenAlex client, or edit the default in the orchestrator.
- The ingest/store stages look for sibling repos (`grobid-agent`,
  `3Pass`, `artifactIdentifier`, `s3a-storage`, `paperlab`) and skip any
  stage whose repo is missing, rather than faking it. Override their
  locations with `GROBID_AGENT_REPO`, `THREEPASS_REPO`,
  `ARTIFACT_ID_REPO`, `S3A_REPO`, `PAPERLAB_REPO`.

## Input format

Papers JSON: a list of records with `key`, `title`, `doi`, `abstract`.

```bash
python3 orchestrate_token_efficient_pipeline.py \
  --papers-json papers.json --out-dir ./out --run --limit 5
```

`--dry-run` plans without calling anything. `--force` re-judges papers
already in the ledger.

## Rules that do not bend

- Nothing is sealed without a human gate. Suggestions are suggestions.
- A record grants no permission and is not a verdict.
- Corpus data (paper abstracts, result files, PDFs) lives outside this
  repo — code only here.
