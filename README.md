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
   0 output. Papers already judged with the same abstract hash are skipped,
   never re-judged.
4. **Escalate**: band papers (any gap `P(yes)` in [0.3, 0.6], or any gap
   confidence < 0.6) get a metadata rung — OpenAlex metadata re-judges the
   gap questions only (metadata helps gaps, hurts method/population, so
   those stay abstract-only). Still band after that, the paper goes on an
   escalation queue with its full-text route (OpenAlex PDF, or the PMC
   article page when OpenAlex has no PDF) for full-text / paperlab
   verification.
5. **Register**: every judged paper is recorded as a suggestion in a
   ledger — `decisions-suggested.jsonl`, with the abstract hash, the
   answers, and the token ledger. Suggestions are never sealed; a human
   gate seals. A sealed record is reusable: when the same paper comes up
   in another query, the stored record adds it to the list with no
   re-judging and no new tokens.

Measured on a 5-paper smoke test (Dec 10, 2026): 9,356 input tokens total,
0 output, 1 of 5 escalated. The metadata rung reproduced a full-text
verdict on the escalated paper (attribution 0.85, hallucination 0.73)
while trust stayed borderline (0.52), so it stayed queued — the pipeline
working as designed.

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
