# Full-text pilot + ontology pilot (Dec 10, 2026)

Run Dec 10, 08:50–08:55 EST, as part of "do it all" (full-corpus run
and abstract fetch still running in background at time of writing).

## Full-text pilot — slice_91, slice_52, slice_42 (v4 map)

PDFs fetched from open-access sources (ACL Anthology, Cureus, arXiv)
and verified by first page. Pilot script `run_pdf_pilot.py` now reads
`slice-100.json` (was slice-30.json). Results in
`results-pdf-pilot.json` (merged; slice_06 from Dec 9 already there).

### slice_91 ReEval (NAACL 2024 Findings) — abstract → full text

- Attribution **0.56 → 0.19** (resolves DOWN — it evaluates
  hallucination in RAG outputs; it is not about attribution or
  provenance).
- Hallucination 0.03 → 0.03 (stays no — evaluation methodology, not
  hallucination in lit review / academic writing).
- Trust 0.29, relevance 2.66 on full text. Method still `other`
  (0.69) even on full text — a benchmark paper fits no listed
  method, so `other` is arguably correct here, not an error.
- Lesson: full text corrects downward too, not just upward.

### slice_52 Artificial Hallucinations in ChatGPT (Cureus 2023) — abstract → full text

- Hallucination **0.79 → 0.97** (confirmed and strengthened).
- Attribution **→ 0.92** on full text (was below 0.5 on abstract).
- Trust **→ 0.62** on full text (was below 0.3 on abstract).
- Relevance 3.94, about_lit_review 0.95 on full text.
- Strongest full-text-confirmed gap paper so far: hallucination,
  attribution, and trust all yes, relevance ~4. Demonstrates the
  problem in scientific writing; does not build a mechanism
  (editorial/implications paper). Method `other` (0.43) — editorial,
  no method; correct.
- Authors: Alkaissi & McFarlane (verified from the PDF first page).

### slice_42 Scaffold or Crutch? (EDUCON 2025) — abstract → full text

- Trust 0.86 → 0.89 (confirmed).
- Fading **0.48 → 0.49** — stays just under 0.5 even on full text.
  The title asks the fading question; the paper surveys use and
  views but never tests withdrawal. Under the centrality test it
  stays no. The borderline band was right to flag it.
- Population no_population → mixed_or_other (0.52, low confidence).
  Method → survey (0.72) — full text resolved method here.
- Relevance 1.90 on full text (conf 0.44, low) — does not track the
  trust yes; relevance scoring stays the weakest signal.

### Pilot lessons

1. Full text corrects both ways (91 down, 52 up, 42 flat).
2. Method `other` on full text is sometimes correct (benchmark,
   editorial) — `other` conflates "cannot tell" with "does not fit
   the list", and the v4 fix only addressed the first half.
3. Fading needs a withdrawal test, not a suggestive title — 0.49 on
   full text is a real no, not a measurement miss.
4. slice_52 is the paper to cite for the hallucination +
   attribution problem in scientific writing.

## Ontology pilot v1 — 10 decisions on the hallucination taxonomy

Script `run_ontology_pilot.py`; results `ontology-pilot-v1.json`
(1,517 input tokens, 0 output). The 4 type names are Ashley's
Contribution 4 framing; the one-line definitions are PROPOSED drafts
for him to correct. Evidence: real passages from slice_02, slice_52,
Puppart & Aru 2025, Ali et al. 2026.

### Belonging (does the type belong?)

| Type | P(yes) | Conf | Read |
|---|---|---|---|
| Fabricated Evidence | 0.97 | 0.97 | Yes, strongly supported |
| Confabulated Fact | 0.76 | 0.76 | Yes |
| Logical Hallucination | 0.49 | 0.51 | Borderline — the gate case |
| Methodological Misalignment | 0.22 | 0.78 | No |

### Distinctness (all 6 pairs)

fab_conf 0.83, fab_log 0.91, fab_meth 0.92, conf_log 0.81,
conf_meth 0.86, log_meth 0.79 — all distinct, all confident. (Moot
for pairs involving Logical/Methodological if those types do not
belong.)

### Honest reading — the pilot tested the evidence, not just the types

The input's evidence passages all show fabricated sources/facts.
There was no clean example of invalid reasoning with true facts
(Logical) and none of a misapplied method (Methodological). So the
0.49 and 0.22 partly reflect thin evidence, not necessarily weak
types. But the 0.22 also raises a substantive question for Ashley:
is a wrong method a *hallucination* at all, or a different error
class that belongs elsewhere in the ontology (methods/provenance,
not the hallucination taxonomy)?

Decisions for Ashley:
1. Logical — keep with a better example, or merge into Confabulated?
2. Methodological — keep as a hallucination type with a real example,
   or move it out of the taxonomy?
3. The two definitions as drafted — correct them before any wider run.

Nothing from this pilot enters tiles 16–17. It is a draft + a gate,
not a seal.
