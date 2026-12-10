# Metadata pilot — abstract-only vs abstract + OpenAlex metadata (Dec 10, 2026)

Ashley's question: what if we pull metadata from OpenAlex and run the
map over that instead of just abstracts?

## Design

Same 30 papers as the original slice. Two runs of the v4 map:
abstract-only (from `results-slice100-v4.json`) vs abstract + an
OpenAlex metadata block (type, venue, year, primary topic, top
topics, keywords, cited-by count, open-access status, full-text
availability). Metadata pulled with the new `custom.openalex`
connector — 30/30 by DOI, singletons free. Results:
`results-meta30-v4.json`. Script: `run_metadata_pilot.py`.

Cost: +6% tokens (48,906 → 52,075 for the 30).

## What metadata contains — and what it does not

- Present on all 30: type (article / preprint / review /
  conference-paper), primary topic, topics, keywords, venue,
  cited-by count.
- `study_designs`: present on 1/30. The field that would fix the
  method question is effectively empty.
- Full text available on 25/30, with a PDF location in the record.
  Metadata's best job is the route to full text, not extra words in
  the prompt.

## Results — coverage on the same 30

| Gap | Abstract-only | + Metadata |
|---|---|---|
| Trust calibration | 0 | 1 |
| Fading | 0 | 0 |
| Attribution | 1 | 2 |
| Hallucination in lit review | 0 | 1 |
| Ontology-closed assistant | 0 | 0 |

Mean |delta| per question is small (0.01–0.06), but the max moves
are large (about_lit_review 0.59, hallucination 0.44, trust 0.37,
attribution 0.35).

## The headline: slice_02 recovered without full text

- slice_02 (Jin, Leaman & Lu 2023): attribution **0.47 → 0.82**,
  hallucination **0.27 → 0.70**. Both cross 0.5 on abstract +
  metadata alone — the same verdict the full-text read gave, without
  reading the full text. The topics/keywords ("Artificial
  Intelligence in Healthcare and Education") gave the API what the
  abstract withheld.
- slice_14 ("My AI is Lying to Me"): trust **0.49 → 0.51** — just
  over the line.
- slice_21 (LLMs in Medical Education): trust 0.11 → 0.49 — nearly
  over, still a no.
- slice_16 (authorship boundaries): hallucination 0.04 → 0.21.

## Where metadata hurt

- **Method got worse.** `other` 11 → 13. Three papers flipped to
  `other` (slice_16, slice_18, slice_25), breaking two agreements
  that v4 had right: slice_18 and slice_25 were `experiment_rct`,
  matching Ashley's sheet. One flip went the other way (slice_10
  `other` → `experiment_rct`).
- **Population lost a distinction.** `mixed_or_other` 2 → 0:
  slice_14 and slice_20 moved to `no_population`. For slice_14
  (app-review user data) that is arguably wrong — the metadata
  pushed the API to read "no human participants studied" more
  strictly.
- Relevance basically unchanged (mean 1.73 → 1.79).

## Verdict

Split the input by question type. Metadata helps the gap questions
(the ones the gap map depends on) and hurts the classification
questions (method, population). Two designs follow from that:

1. **Metadata for gaps, abstract-only for classification.** Run the
   gap questions over abstract + metadata and method/population over
   the abstract alone.
2. **Metadata as a second opinion on band papers only.** Re-score
   just the [0.3, 0.6] queue with metadata added — cheap, and
   slice_02 shows it can resolve a borderline case the way full text
   does, at a fraction of the token cost.

Either way, the durable use of OpenAlex metadata is the full-text
route: 25/30 papers have a PDF location in the record, so the
metadata pull doubles as the fetch list for the full-text queue.
