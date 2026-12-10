# Decisions API v4 — run report (Dec 10, 2026)

Run Dec 10, 08:10–08:14 EST. v4 map in `run_decisions.py` (v3 map
preserved in `run_decisions_v3.py`). Sets: 8 known papers
(`results-v4.json`) + 100-paper slice (`results-slice100-v4.json` =
original 30 + 70 new, stratified by cluster, seed 20261210, from the
627-record Oct 26 corpus). 177,273 + 1,753 input tokens, 0 output.

## The v4 refinements

1. **Method:** "choose the best-fitting option if the abstract
   implies a method" + `other` narrowed to "another method not
   listed" (dropped "cannot be determined"). Target: the API
   defaulting to `other` on 12 slice papers where Ashley named a
   real method.
2. **Trust:** true case widened to include reliance on, acceptance
   of, or learning harm from trusting AI guidance, even where the
   paper does not use the word "trust". Target: the under-call on
   bastani (0.19), hou (0.11), rafi (0.39) vs Ashley yes. Check set
   in advance: the 3 known papers should flip to yes while slice
   trust coverage stays low.
3. **Borderline band (reporting rule, not a question change):**
   attribution/hallucination/trust/fading P(yes) in [0.3, 0.6] flags
   "needs full text". Target: the slice_02 under-call (0.47 / 0.27
   on abstracts, yes on full text).
4. No changes to relevance, ontology, population, fading, screening.

## Verdict: both fixes worked, and the trust check passed

**Trust:** bastani 0.19 → 0.93, hou 0.11 → 0.66, rafi 0.39 → 0.59.
Known-paper trust coverage 5/8 → 8/8. On the original 30, trust
moved slightly everywhere but nothing crossed 0.5. On the full 100,
trust coverage is **1/100** (slice_42, below). The widening did not
inflate the slice — the check passed.

**Method:** agreement with Ashley on the original 30 rose 16/30 →
18/30. Three papers moved off `other` (slice_14 → mixed_methods,
matching Ashley; slice_25 → experiment_rct, matching Ashley;
slice_16 → experiment_rct, Ashley said mixed_methods). 11 papers
still read `other`. Partial fix — the nudge helped, abstracts still
under-specify method.

**Everything else unchanged** on the original 30 + known 8: only
trust and method moved. Same surgical pattern as v3.

## Coverage on the full 100 (corrected — see slice_82)

| Cell | v4, n=100 |
|---|---|
| Trust calibration | 1 (slice_42, 0.86) |
| Fading | 0 |
| Attribution | 2 (slice_91 0.56, slice_06 0.54) |
| Hallucination in lit review | 1 (slice_52, 0.79) |
| Ontology-closed assistant | 0 |

The gap stands. Every cell holds 0–2 papers in 100, and the occupants
demonstrate problems rather than build or test a provenance mechanism
(to be confirmed by full text).

## New papers the larger slice found (the 70)

- **slice_52 — hallucination 0.79.** "Artificial Hallucinations in
  ChatGPT: Implications in Scientific Writing" (Cureus 2023). First
  hallucination hit in the slice, and it is in academic writing, not
  a neighbouring domain. Needs full text to confirm what it does
  (almost certainly demonstrates the problem; unlikely to build a
  mechanism).
- **slice_91 — attribution 0.56.** "ReEval: Automatic Hallucination
  Evaluation for Retrieval-Augmented LLMs via Transferable
  Adversarial Attacks" (NAACL 2024 Findings). Top attribution score
  in the 100. Evaluates whether RAG outputs are faithful — needs
  full text; likely an evaluation paper, not a provenance mechanism.
- **slice_42 — trust 0.86.** "Scaffold or Crutch? Examining College
  Students' Use and Views of Generative AI Tools for STEM Education".
  The only trust hit in the 100. Also fading 0.48 (borderline band)
  — the title is the fading question. Worth full text.
- slice_02 and slice_06 remain the other attribution occupants
  (0.47 and 0.54); slice_02's full-text verdict (yes/yes) stands.

## slice_82 — the 0.92 was contamination, corrected to 0.03

"Rubrics-as-Rewards" scored ontology 0.92 in the first v4 pass. Its
stored abstract contained pipeline annotation, not just the paper's
text: "Connected to the dissertation through Contribution 5:
OWL-Grounded Pedagogical Rubric RL, where OWL axioms replace static
rubrics, and the OWL reasoner (formally verifiable) replaces the LLM
judge..." — that sentence is the corpus record's
dissertation_contribution note, appended into the abstract field.

Re-run on the genuine arXiv abstract (rubrics as RLHF reward signals,
HealthBench +31%): ontology **0.92 → 0.03**, relevance 1.50,
everything else near zero. The paper is not ontology-closed — a
rubric scores outputs after the fact; it does not define the
assistant's permitted tasks. Corrected ontology coverage for the 100
is 0, not 1. The corrected score is in `results-slice100-v4.json`;
`slice-100.json` now carries the genuine abstract.

Corpus data-quality finding: 2 of 627 records have "dissertation" in
the abstract field. The other is "Ontology-based clinical knowledge
representation for mitigating hallucinations in LLMs"
(pubmed:41610815) — its stored abstract is entirely a contribution
note ("Closest prior art to Contribution 4. Uses OWL ontology in the
clinical domain to constrain LLM generation..."). It is NOT in the
100, so no v4 score was affected. But it is a genuine prior-art lead
for the dissertation — OWL ontology constraining generation, clinical
domain — worth reading in full with a real abstract fetched from
PubMed. Recommend a corpus cleaning pass before any larger run:
flag any abstract containing "dissertation" / "Connected to the" and
re-fetch from source.

No other slice-100 abstract contains annotation markers (checked).

## Borderline band [0.3, 0.6] — the full-text queue

- Attribution (7): slice_91 0.56, slice_06 0.54, slice_02 0.47,
  slice_52 0.34, slice_92 0.33, slice_37 0.32, slice_83 0.32.
- Trust (6): slice_14 0.49, slice_57 0.44, slice_53 0.39,
  slice_73 0.35, slice_27 0.34, slice_69 0.30.
- Fading (2): slice_42 0.48, slice_63 0.42.
- Hallucination (0).

These are the papers full text would most change. slice_91,
slice_52, and slice_42 are the top three to read.

## Agreement with Ashley's sheet, under v4 values

- **bastani, rafi, puppart, pitts, safarov, sethy: agree on
  everything.** The trust fix closed bastani and rafi.
- hou: only the "adult learner" vs "adult_learners" spelling
  variant — real agreement.
- Remaining real disagreements: gao fading (0.37 vs yes),
  slice_02 attribution (0.47) and hallucination (0.27) vs yes —
  both full-text-backed.
- slice_18 population is a timing artifact (judged before
  `no_population` existed), not a disagreement.

## What is left for v5

- Full-text pilot on the band queue (slice_91, slice_52, slice_42
  first) — the same move that resolved slice_06 and slice_02.
- Method: the nudge helped (16 → 18/30) but 11 papers still read
  `other`. Either a stronger nudge or full text for method.
- Trust question: settled for now — known 8/8, slice 1/100.
- Relevance calibration (API 2.32 vs Ashley 3.30): unchanged in v4,
  still open.
- Corpus cleaning pass (abstract-field annotation) before any
  larger run.

## Files

- `run_decisions.py` (v4 map), `run_decisions_v3.py` (v3 map)
- `slice-100.json` (100 papers; slice_82 abstract corrected)
- `results-v4.json`, `results-slice100-v4.json`
- `decisions-api-v3-report-dec10.md`, `decisions-api-agreement-score-dec10.md`
