# Decisions API v3 — run report (Dec 10, 2026)

Run Dec 10, 08:01–08:05 EST, same sets as v2: 8 known papers
(`results-v3.json`) + 30-paper slice (`results-slice-v3.json`).
61,265 input tokens, 0 output. v2 was 58,643 — the small increase is
the longer ontology question text plus the extra population option.

## Verdict: both fixes worked, nothing else moved

Every question except ontology and population is **identical to v2 on
all 38 papers** — same probabilities to two decimals. The API is
deterministic on unchanged questions, and the v3 edits were surgical:
they changed exactly what they were supposed to change.

### Fix 1 — ontology must constrain behaviour: worked

- slice_18 ("Educating Through Play") **0.87 → 0.06**. The false
  positive collapsed. Its ontology organises folk traditions; under
  the behaviour wording it no longer counts.
- Everything else fell too: slice_11 0.24 → 0.04, slice_23 0.21 →
  0.13, slice_24 0.14 → 0.04. No slice paper scores above 0.13 now.
- Known papers: ontology 0.01–0.12, all no, stable. Largest move was
  rafi 0.17 → 0.12.
- Slice ontology coverage: **1/30 → 0/30**. The cell is empty on
  abstracts — the honest result. No paper in the slice describes an
  ontology-constrained assistant.

### Fix 2 — no_population: worked

- Slice population v2: unclear 27, undergraduate 2, mixed_or_other 1.
- Slice population v3: **no_population 26**, undergraduate 2,
  mixed_or_other 2.
- 26 of the 27 unclear became no_population. The one exception,
  slice_14 ("My AI is Lying to Me", user-reported hallucinations in
  app reviews), moved to mixed_or_other — it has user data, so that
  is arguably the right call, or at least not no_population.
- slice_02 is now no_population, matching Ashley's judgment exactly.
- slice_18 is now no_population; Ashley's sheet says "unclear" only
  because he judged before the new option existed — not a real
  disagreement.

## Coverage after v3 (P(yes) > 0.5, abstracts)

Slice (30): trust 0, fading 0, attribution 1 (slice_06 — the
full-PDF pilot already resolved this one down to 0.30 on full text),
hallucination 0, ontology 0.
Known 8: trust 5, fading 2, attribution 0, hallucination 0, ontology 0.

The dissertation gap stands, with the slice_02 qualifier from Dec 9:
each empty cell holds at most one neighbouring-domain paper
demonstrating the problem, none building or testing a provenance
mechanism.

## Agreement with Ashley's sheet, under v3 values

- **pitts, safarov, sethy: agree on everything.**
- Remaining real disagreements: trust ×3 (bastani 0.19, hou 0.11,
  rafi 0.39 vs Ashley yes), fading ×1 (gao 0.37 vs yes),
  slice_02 attribution (0.47) and hallucination (0.27) vs yes —
  both full-text-backed, the API under-calling on abstracts.
- slice_18 population is an artifact of timing (see above), not a
  disagreement.
- Hallucination on the 7 known papers is unjudged (rushed cells
  struck Dec 10 — see agreement-score note); the question was not
  changed.

## What v3 did not fix (v4 candidates)

- **Trust under-call:** API says no on bastani, hou, rafi where
  Ashley says yes. Three known papers is a pattern, not noise.
- **Method defaults to `other`:** 12 slice papers where the API says
  other and Ashley names a real method. Abstracts under-specify
  method; the question may need a "best guess from the abstract"
  nudge, or method may simply need full text.
- **slice_02 attribution/hallucination:** the API under-calls both on
  abstracts (0.47 / 0.27) where full text says yes. Either the
  questions need tightening, or the slice needs full text for these
  two cells.
- **Relevance calibration:** API mean 2.32 vs Ashley 3.30 on the ten
  judged papers (v2 numbers; v3 relevance is unchanged). Part
  selection, part calibration.
- **Slice gap coverage still thin:** only 2/30 slice papers fully
  judged. Ashley can keep judging; each new judgment sharpens the
  next comparison.

## Files

- `results-v3.json`, `results-slice-v3.json` (raw v3 answers)
- `agreement-sheet-scored.csv` (his judgments + corrections)
- `decisions-api-agreement-score-dec10.md` (agreement scoring)
