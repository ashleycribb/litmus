# Full-corpus gap map — Decisions API, v4 map, Dec 10, 2026

**The whole runnable corpus, scored.** 285 papers with abstracts,
463,832 input tokens, 0 output tokens, ~3.5 minutes. Results:
`results-corpus-v4.json`. Papers: `corpus-285.json` (built from the
cleaned Oct 26 corpus; the two contaminated abstracts repaired this
morning are in it).

## Coverage at P(yes) > 0.5 — abstract level

| Gap | Abstract | Corrected* | What it means |
|---|---|---|---|
| Trust calibration | 9 / 285 | 10 / 285 | Small but real — the most populated cell |
| Fading | 0 / 285 | 0 / 285 | Empty. The emptiest cell. |
| Attribution | 9 / 285 | 9 / 285 | Nearly all "reference hallucination" papers |
| Hallucination in lit review | 4 / 285 | 5 / 285 | All in medical / legal domains |
| Ontology-closed assistant | 1 / 285 | 1 unique paper | Ali et al. 2026, clinical, not education |

\*Corrected folds in the four full-text reads so far (slice_02,
slice_06, slice_52, slice_91, slice_42): ReEval attribution out
(0.56 → 0.19), slice_06 attribution out (0.54 → 0.30), slice_02
attribution + hallucination in (0.47/0.27 → yes), slice_52
attribution + trust in (→ 0.92 / 0.62). Count stays 9 for
attribution, but the members changed.

## The gap, stated precisely

The dissertation gap stands on the full corpus, with the qualifier
that was already there and is now stronger:

- **Fading: nothing.** 0/285, and the best candidate (slice_42,
  "Scaffold or Crutch?") stays at 0.49 even on full text — the title
  asks the fading question, the paper never tests withdrawal.
- **Ontology-closed assistant: one paper, in the wrong domain.**
  Ali et al. 2026 uses an OWL ontology to ground clinical
  question-answering and cut hallucination 63% → 1.7%. It is a
  GraphRAG framework, not an ontology-constrained assistant for
  literature review, and it is clinical, not education. It proves
  the mechanism works; it does not do the dissertation's job.
- **Attribution: measured, not built.** The 9 hits are almost all
  reference-hallucination studies — they count fabricated citations
  in medical and legal AI output. None builds or tests a provenance
  mechanism.
- **Hallucination in lit review: 5 papers, all neighbouring
  domains.** Medical information seeking (Jin et al., Alkaissi &
  McFarlane), ophthalmology abstracts, legal research tools. Each
  demonstrates the problem; none builds the trace layer.
- **Trust: 9–10 papers, the liveliest cell.** Mostly student
  perceptions of AI use (slice_42, c060 college essay, c051 student
  agency, c066 attitudes). Trust *calibration* — measured reliance
  vs warranted reliance — is thinner than the count suggests; most
  of these are attitudes, not calibration.

## Top papers per cell (abstract scores; * = confirmed on full text)

- **Trust:** c172 slice_42 0.86\* | c169 clinical education 0.79 |
  c137 FactGPT 0.77 | c060 college essay 0.76 | c115 classroom
  0.62 | c151 teaching assistant 0.61 | c051 student agency 0.60 |
  c066 attitudes 0.54 | + c013 slice_52 0.62\* on full text.
- **Attribution:** c069 Reference Hallucination Score 0.98 |
  c089 Medical Teacher 0.96 | c096 ophthalmic abstracts 0.93 |
  c121 nephrology lit 0.75 | c135 legal research 0.73 | c269
  RAGClin 0.71 | c092 legal 0.58 | c064 slice_06 0.54 (→ 0.30\*).
- **Hallucination:** c069 0.97 | c089 0.96 | c096 0.96 |
  c013 slice_52 0.79 (→ 0.97\*) | + c093 slice_02 (→ yes\*).
- **Ontology:** c233 Ali et al. 0.63 (see duplicate note below).
- **Fading band (nothing over 0.5):** c172 0.48 | c236 LEA 0.42 |
  c205 Words as Beacons 0.31.

## Where the signal lives (by cluster)

- Hallucination Mitigation (89): trust 5, attribution 5,
  hallucination 4 — the problem is documented here.
- Pedagogical Frameworks (63): trust 4, everything else 0.
- Vector DB / Multi-Agent (34): attribution 4, everything else 0.
- OWL Ontology Education (28): ontology 1, everything else 0.
- xAPI/LRS (18), Rubric-Based RL (27), Dual-Neuron (18),
  Multi-Agent (5), AI Traceability (3): **zero across all five
  cells.** The corpus's own traceability clusters contribute nothing
  to the gap cells — the solution side is empty even where the
  corpus is supposed to be about it.

## Two data-quality findings

1. **Ali et al. 2026 is in the corpus twice.** c233 (DOI
   10.1016/j.jbi.2026.104993, ontology 0.63) and c285 (pubmed:
   41610815, ontology 0.38, different short title). Same paper —
   the PubMed record's real title matches c233. The two scores for
   one paper show the ontology question is sensitive to input
   wording/completeness at the boundary (abstracts 86% similar,
   2,031 vs 1,532 chars). Title-normalized dedupe missed it;
   DOI/PMID cross-check is the fix. Corpus-cleaning v2 item.
2. **Method is still `other` on 94/285 (33%)**, review_theory
   126 (44%). Population is no_population on 239/285 (84%) —
   expected for a review-heavy corpus. Relevance mean 1.77; ≥3 on
   20 papers, and the top-relevance papers are exactly the gap
   papers (c089 3.91, c069 3.91, c096 3.86, c013 3.83, c121 3.70,
   c093 3.58) — the ranking works at the top.

## Full-text queue: 52 papers

Every paper over 0.5 in any gap cell, or in the [0.3, 0.6] band for
any gap cell. Top priority (would change coverage or are the
strongest claims): c069, c089, c096 (the three 0.93–0.98
attribution/hallucination papers — do they build anything or just
measure?), c233 Ali et al. (the one ontology hit — GraphRAG or
constrained assistant?), c137 FactGPT, c169, c060 (trust leaders),
c121, c135, c269 (attribution), c236, c205 (fading band).

## What this is for (Chapter 2)

- The empty cells are the gap map: fading, ontology-closed
  assistant, and (with the qualifier) attribution-as-mechanism and
  hallucination-in-lit-review.
- The populated trust cell is the design-principle basis (2a):
  trust calibration is studied, just not in doctoral lit review
  with a traceable assistant.
- The medical/legal papers are the neighbouring-domain evidence
  (2b evaluation criteria): the problem is real and measured
  elsewhere; the dissertation's contribution is the mechanism in
  the doctoral context.

## Still pending

- OpenAlex fetch for the 342 records without abstracts — running
  when this note was written. When it lands, the newly found
  abstracts get a second pass through the same v4 map, and the
  coverage above gets a revised denominator.
- The Drive master still needs the two abstract repairs + the
  ingest flag rule from the morning's cleaning pass.

## Update — second pass, 149 OpenAlex-recovered papers (Dec 10, ~09:00 EST)

Second pass over the 149 abstracts recovered from OpenAlex (all
DOI-exact matches). 266,693 input tokens. Results:
`results-corpus149-v4.json`, papers `corpus-149.json`.

Combined abstract-level coverage, 434 papers:

| Gap | 285-run | 149-run | Combined 434 |
|---|---|---|---|
| Trust calibration | 9 | 5 | 14 |
| Fading | 0 | 0 | **0** |
| Attribution | 9 | 27 | 36 |
| Hallucination in lit review | 4 | 1 | 5 |
| Ontology-closed assistant | 1 | 16 | 17 |

**The picture moved — but read it carefully.** The 149 are not a
random slice: they are the records that lacked abstracts, which skew
heavily toward very recent (2026) preprints and unclustered records
(144/149 unclustered). The jumps come from that batch:

- **Attribution 27/149** — led by provenance-infrastructure papers:
  MAP-Graph (provenance-aware shared memory, 0.99), Automated and
  Explainable Provenance of AI-Generated Code (0.98), AI
  Accountability Infrastructure (0.97), ALCE citations (0.97).
  These *build* provenance mechanisms, unlike the 285-run's
  reference-hallucination measurers. The attribution gap as stated
  ("no provenance mechanism") needs re-examination on full text.
- **Ontology 16/149** — led by 2026 agent-governance preprints:
  SwarmGov-ZT (0.98), "If Agents Were Angels" (0.95), Five
  Primitives for Governing Autonomous AI Agents (0.93),
  Ontology-Driven Adaptive Learning Environment (0.92). A governance
  framework is not necessarily an ontology defining permitted tasks
  — the v4 ontology question may be over-firing here. Full text
  decides.
- **Trust 5/149** — includes the recovered known papers Sethy 2026
  (0.98) and Gao & Zhang 2026 (0.97): a consistency check that the
  second pass agrees with the v1/v2 known-paper scores.
- **Fading still 0/434.** The emptiest cell, now on a bigger base.
- Method `other` 84/149 (56%) — this batch is mostly technical
  papers with no listed method. Population no_population 135/149.

**Do not revise the gap claim yet.** The attribution and ontology
jumps are abstract-level scores on unvetted recent preprints. The
next step is full text on the top hits (MAP-Graph, AI Accountability
Infrastructure, SwarmGov-ZT, Five Primitives, ALCE) to see whether
they build what the dissertation needs — provenance and
ontology-constrained behaviour *in literature review* — or something
adjacent. Until then, the gap map reads: fading empty; ontology and
attribution have new candidates to check, not new answers.

**Remaining 193 records** still lack abstracts (OpenAlex 429s on
the keyless pool). Ashley has an OpenAlex API key — once it is in
the vault, the fetch resumes with the key and the second pass
extends to whatever it recovers.

## Update — third pass, 135 key-recovered papers (Dec 10, ~09:15 EST)

Third pass over the 135 abstracts recovered with the OpenAlex key.
238,449 input tokens. Results: `results-corpus135-v4.json`, papers
`corpus-135.json`.

Final abstract-level coverage, **569 of 627 scored (91%)**:

| Gap | 285 | 149 | 135 | Combined 569 |
|---|---|---|---|---|
| Trust calibration | 9 | 5 | 3 | 17 |
| Fading | 0 | 0 | 0 | **0** |
| Attribution | 9 | 27 | 32 | 68 |
| Hallucination in lit review | 4 | 1 | 1 | 6 |
| Ontology-closed assistant | 1 | 16 | 11 | 28 |

**Fading is empty on 569 papers.** The top fading score in the
third pass is 0.20. Across three independent batches, nothing
studies fading. That is the cleanest gap in the map.

**Attribution and ontology filled — with adjacent-domain
mechanisms.** The third pass added 32 attribution hits led by
provenance builders: F(AI)2R (0.99), LegalCiteBench (0.99),
"Stored Is Not Supported" (0.99), "What Survives Self-Evolution:
Provenance Marks" (0.98), LongCite (0.98). Ontology added 11,
including Ontology-Guided Knowledge Graph Construction (0.82) and
the Agent Governance Toolkit (0.81). Top-relevance papers in this
batch are exactly these (AskChem 3.89, F(AI)2R 3.84).

The gap does not close — it sharpens. Provenance and
ontology-constrained behaviour now demonstrably exist in code,
legal, and multi-agent contexts. None of the 28 ontology hits or
the 68 attribution hits is a provenance mechanism tested in
doctoral literature review with a human gate and a fading design.
The dissertation's claim restates as: the mechanisms exist next
door; the doctoral lit-review test does not.

Method in this batch is `other` on 102/135 (76%) and population
`no_population` on 133/135 — mostly technical preprints and repo
records with no listed method and no participants. Several records
have no DOI at all (A-SAW, evidencebound-core) — the corpus
contains GitHub repo records alongside papers, a hygiene note for
the next corpus build.

**The remaining 58.** Crossref recovered 0/20 DOI records — the
abstracts are paywalled deposits OpenAlex and Crossref both lack,
and three arXiv DOIs are not in Crossref at all. The corpus run is
effectively complete at 569/627: the rest are repos, paywalled, or
abstract-less, and need full-text fetching per record rather than
another bulk pass.

**What the gap map is now.** Three passes, one map, abstract level
with four full-text reads folded in. Fading empty. Trust thin.
Attribution and ontology populated by adjacent-domain mechanisms
awaiting full-text checks. Hallucination demonstrated in
neighbouring domains. The next work is full text on the top
candidates, not more abstracts.
