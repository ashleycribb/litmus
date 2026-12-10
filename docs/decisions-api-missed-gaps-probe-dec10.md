# Missed-gaps probe (Dec 10, 2026)

Ashley's question: now that the whole corpus is run, are there gaps
the five-question map missed?

## What the composition already showed (569 scored)

- **Doctoral population: 3/569.** Only three papers study doctoral
  students — Sethy 2026 (trust calibration, 32 doctoral students),
  Gao & Zhang 2026, and one on doctoral research in business
  students. The dissertation is about doctoral students; the corpus
  has almost nothing on that population. The five gap questions never
  asked "who was studied" as a gap, so this was invisible to the map.
- **Only 38/569 papers sit at the intersection** — about GenAI in
  learning *and* about literature review. The map's denominator is
  mostly papers outside the dissertation's scope.
- **252/569 are 2026** (44%). The attribution/ontology "fill" is
  recent and mostly unvetted preprints.
- **Method is `other` on 280/569 (49%)** — half the corpus cannot
  be classified from the abstract.

## The probe: five questions the map never asked

Run over the 100-paper slice, same v4-style `noul` questions with a
centrality test. 68,858 input tokens. Results:
`results-missed-gaps-probe.json`, script `run_missed_gaps_probe.py`.

| Candidate gap | > 0.5 | Band [0.3, 0.6] | Max |
|---|---|---|---|
| Evaluation method for AI-assisted lit review | 0/100 | 0 | 0.10 |
| Student's own skill improves (learning/transfer) | 0/100 | 0 | 0.09 |
| Longitudinal (weeks/months) | 2/100 | 0 | 0.81 |
| Equity / access / cost | 0/100 | 3 | 0.49 |
| How users actually interact with the tool | 0/100 | 1 | 0.43 |

## Reading

**Evaluation: empty, and not even close.** Max 0.10 — no paper in
100 even approaches the line. Nobody has published an evaluation
method, benchmark, or metric for AI-assisted literature-review
quality. This matters directly: Baek's structure gives the lit
review a second job (Phase 2 evaluation criteria for RQ4), and the
literature hands the dissertation no evaluation method to use. The
dissertation has to build one.

**Learning outcomes: empty, and not even close.** Max 0.09. Nobody
measures whether the student's own lit-review skill improves
through using the tool — only the quality of the tool's output.
The scaffolding-and-fading premise (the student becomes an
independent researcher) has no outcome literature behind it. This
is the evidentiary gap under RQ2/RQ3: the study will have to
measure the student's growth, not just the tool's output.

**Longitudinal: 2 hits, both adjacent.** slice_05 (learning
analytics engagement) and slice_47 (automated essay scoring) are
longitudinal studies, but neither is about literature review.
In-scope longitudinal lit-review work: effectively zero.

**Equity/access: empty, three in the band** (slice_37 0.49,
slice_20 0.39, slice_73 0.34). Worth a full-text look at slice_37
before calling it empty.

**Interaction: empty, one in the band** (slice_42, 0.43 — the
Scaffold or Crutch survey of use/views, which asks about use but
does not study interaction behaviour in depth).

## The gap map, restated

Ten cells now. Empty: fading, evaluation, learning outcomes,
equity/access. Thin: longitudinal (adjacent only), interaction,
trust, hallucination. Filled by adjacent-domain mechanisms:
attribution, ontology. Plus a population gap the map never asked
about: doctoral students, 3/569.

The two missed gaps that change the dissertation most are
evaluation and learning outcomes — both are things the study
itself must build and measure, because the literature does not
supply them.

## Update — full-corpus confirmation (Dec 10, ~09:40 EST)

All 569 scored, 434,114 input tokens. Results:
`results-missed-gaps-full.json`, script `run_missed_gaps_full.py`.

| Candidate gap | Slice 100 | Full 569 |
|---|---|---|
| Evaluation method for AI-assisted lit review | 0 | 10 |
| Student's own skill improves | 0 | 1 |
| Longitudinal | 2 | 9 |
| Equity / access | 0 | 7 |
| Interaction behaviour | 0 | 5 |

**Evaluation: 10, all adjacent.** Every hit is a citation /
hallucination-accuracy benchmark in medicine or law: Reference
Hallucination Score (0.95), citation hallucination in economics
(0.88), ChatGPT validity in nephrology literature (0.85), ALCE
(0.80), AI legal research tools (0.75, 0.74). None evaluates
synthesis quality, source selection, or attribution inside a
literature-review workflow. The slice said "empty"; the full run
says "evaluation exists next door, not in the room."

**Learning outcomes: 1, borderline.** Only c061 (AI text
generators and critical thinking, 0.54) crosses the line, with
c115 in the band at 0.47. In 569 papers, one borderline study
measures whether the student's own skill improves. The fading
premise still has no outcome literature.

**Longitudinal: 9.** Real longitudinal work exists — Sethy's
trust-calibration study, a quasi-experimental GenAI governance
study, an ontology-driven adaptive environment — but none of it
studies literature review over time.

**Equity/access: 7.** Accessible arXiv HTML, low-connectivity
learning analytics, decolonizing knowledge. Real work, adjacent.

**Interaction: 5.** The strongest of the five cells. "Why Johnny
Can't Prompt" (0.92) studies prompting behaviour directly; Gao &
Zhang (0.96) and Sethy (0.90) study offloading and calibration in
use. Interaction behaviour is studied — in a handful of papers,
none of them about lit review.

## Ashley's point (Dec 10): evaluation is one we will have to create

The full run sharpens rather than softens it. Benchmarks measure
the model; ed-tech evaluation measures the human-plus-tool system:
alignment (does it measure what the tool is supposed to do?),
validity (does the score mean the synthesis is good?), authentic
task (real doctoral lit review, not a benchmark set), and learning
(did the student get better, not just the output?). None of the 10
evaluation hits does that. The dissertation's evaluation — RQ4's
synthesis quality, attribution accuracy, and source selection,
judged against the usual workflow, plus RQ5's seeded-error faculty
detection — has to be built, and the xAPI trace is what makes it
possible: attribution accuracy can only be judged because the
provenance record exists. Evaluation is not a chapter add-on; it
is built into the tool's design.

## Token use — Ashley's addition (Dec 10, ~09:41 EST)

Ashley: as AI and academic research progresses, token use will have
to be addressed. One-question probe over the 100-paper slice
(33,558 tokens): **1/100**.

The single hit is slice_33, HEMA — a hippocampus-inspired extended
memory architecture for long-context work (0.67). It addresses
token/context limits as an engineering problem, not token cost or
efficiency in research use. Everything else in the slice scores
0.12 or below — the rest of the corpus does not even approach the
line. Token use as a studied topic in AI-assisted research is
effectively empty.

Why it matters here: the corpus work itself ran well over a million
input tokens across the day's passes; the agent-factory plan priced
at $1,690/day; the SpaceX line was 70% of tokens proving, not
writing. Token use connects to the equity gap (who can afford the
tool), to the evaluation framework (tokens per verified claim, cost
per synthesis), and to S3A's design (Tile 11 could carry token
counts per step — cost provenance alongside claim provenance). The
Chapter 1 chunking story is partly a token story: a 1,500-source
corpus does not fit in one context window.

## Token use — full-corpus confirmation (Dec 10, ~09:49 EST)

All 569 scored, 233,257 input tokens. Results:
`results-token-full.json`, script `run_token_full.py`.

**7/569**, band 4. Every hit is a systems/engineering paper about
context limits, not a study of token cost or efficiency in research
use:

- ARIA, agentic framework for autonomous testing (0.92)
- StateMirror, pre-execution detection of hallucinated tool calls
  (0.91)
- LLM-based multi-agent systems in software engineering (0.91)
- **The Compaction Cliff in Long-Running AI Agent Memory** (0.89)
- LettuceDetect, span-level grounding verification for RAG (0.73)
- HEMA, hippocampus-inspired extended memory (0.67 — same as slice)
- LongGuard (0.59, band)

Two band papers are directly relevant to S3A, not just the gap
map: **Compaction Laundering: Provenance Destruction in
Context-Compacting** (0.48) and **Ask Your Advisor: Learning When
to Consult Stronger Models** (0.48). The first names the exact
threat the trace layer has to survive — compacting context
destroys provenance. Both are worth a full read.

The gap stands with its qualifier: the engineering literature
knows the compaction problem; nobody studies what AI-assisted
research costs in tokens, or what token efficiency means for a
research tool. Token use is the eleventh cell in the map — and,
with evaluation and learning outcomes, one of the three the
dissertation itself has to build or measure.
