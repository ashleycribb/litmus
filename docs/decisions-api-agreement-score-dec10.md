# Agreement score — sheet returned Dec 10, 2026

Sheet: `~/workspace/user/files/agreement-sheet-updated.csv` (uploaded
by Ashley Dec 10, 07:53 EST). Original blank sheet untouched at
`~/workspace/user/files/decisions-api-test/agreement-sheet.csv`.
Scored copy (relevance moved, see below):
`~/workspace/user/files/decisions-api-test/agreement-sheet-scored.csv`.

Scoring rules (per agreement-procedure.md): API P(yes) > 0.5 counts
as yes; relevance within one level counts as agreement; population
spelling variants normalized (k-12 = k12, "adult learner" =
adult_learners).

## What he filled (of 38 rows)

- **Method: 38/38.** Every paper, slice and known.
- **Full gap judgments: 10/38** — all 8 known papers + slice_02 +
  slice_18.
- **Relevance: 0/38 in ashley_relevance — but see below.** A bare
  0–4 number sits in ashley_notes on all 10 fully-judged rows
  (slice_18 = 1, matching the Dec 9 suggested relevance 1; known
  papers 3–4). Treated as relevance for scoring, flagged to confirm.
  In the scored copy the numbers are moved into ashley_relevance and
  ashley_notes cleared. If the numbers are not relevance, revert.

## Agreement on the 10 fully-judged papers

| Question | Agree | Disagreements |
|---|---|---|
| Population | 9/10 | slice_02 only — API unclear, Ashley no_population (exactly the v3 fix) |
| Method | 10/10 | — |
| Trust | 7/10 | bastani (0.19), hou (0.11), rafi (0.39) — API under-calls |
| Fading | 9/10 | gao (0.37) — API just under threshold |
| Attribution | 9/10 | slice_02 (0.47) — API just under threshold |
| Hallucination | 2/10 | slice_02 + 7 of 8 known papers — see below |
| Ontology | 9/10 | slice_18 (0.87) — the known false positive |
| Relevance | 4/10 | 6 disagree, API systematically lower (mean 2.32 vs Ashley 3.30) |

## Method on all 38: 24/38

12 of the 14 disagreements are the same shape: API says `other`,
Ashley names a real method (experiment_rct ×7, mixed_methods ×3,
qualitative_interviews, survey). The other 2 are API review_theory
vs Ashley other (slice_23, slice_29). The API defaults to `other`
when the abstract does not say; Ashley judges the method anyway.

## The three piles (per procedure)

**API wrong / question too loose or tight:**
- slice_18 ontology 0.87 vs Ashley no — known false positive, v3
  fix targets this.
- slice_02 population unclear vs no_population — v3 fix targets this.
- slice_02 attribution 0.47 / hallucination 0.27 vs Ashley yes —
  API just under threshold on both; full text supported Ashley.
- Method defaulting to `other` on 12 slice papers.

**Genuinely borderline / human-gate:**
- gao fading 0.37 vs yes; rafi trust 0.39 vs yes — near-threshold.
- bastani trust 0.19 vs yes; hou trust 0.11 vs yes — further under,
  but the papers are about trust-adjacent harms, so the call is
  genuinely judgment-shaped.

**CORRECTION Dec 10, 08:00 EST — hallucination column was rushed:**
Ashley said he "probably just went and selecting it without reading
it thinking that it had it" — the hallucination yeses on the 7 known
papers were assumptions, not judgments. Those 7 cells are struck
(blank = unjudged) in the scored copy; the uploaded file is untouched.
Hallucination agreement on genuinely-judged rows is 2/3: slice_18
agree (no), gao agree (no), slice_02 disagree (API 0.27 vs Ashley
yes — the full-text judgment, a real disagreement). The 2/10 figure
above is withdrawn. The hallucination question is NOT changed; the 7
cells need re-judging if hallucination agreement matters. Other
columns stand as judged — he flagged only hallucination.

**Relevance calibration:** API mean 2.32 vs Ashley 3.30 on the ten.
Part of this is selection (he chose the known papers as central), but
6/10 disagreeing by more than one level is a calibration signal. No
v3 change (v3 does not touch relevance); watch whether v3's
relevance moves, and consider a rubric recalibration in v4.

**Unaddressed columns (human-only, no API comparison):** all 8 known
papers marked both attribution-unaddressed and fading-unaddressed
yes; slice_02 fading-unaddressed yes, attribution no; slice_18 both
no. The uniform yes on the known eight supports the Dec 9
distinction — these papers raise the concerns without addressing
them. If the pattern holds as more slice papers get judged, that is
the evidence for adding the questions in v4.

**Two notes against Dec 9 suggestions:** slice_02 relevance is 3 in
the sheet, not the suggested 4 (his call); slice_18 method is
experiment_rct, not the suggested other — he agreed with the API
over the suggestion, even though the full-text read said the
experiment call was wrong (no participants, no methods section).

## Verdict: enough to run v3

- The two v3 fixes are testable with what is here: slice_18 ontology
  and slice_02 no_population are both judged, and the 8 known papers
  are stable anchors.
- Method is fully judged (38/38) — a complete method agreement
  score, which v2 never had.
- Thin part: only 2/30 slice papers have full gap judgments (target
  was ~12). The slice gap score is thin, but it does not block v3 —
  v3 reruns the same 38 papers, and he can keep judging slice papers
  while it runs.
- Blockers before running: none. The hallucination pattern and the
  relevance-numbers question affect interpretation and v4, not the
  v3 run.
