# Token-efficient pipeline: Decisions API + agent + 3Pass / artifactIdentifier / S3A / PaperLab (Dec 10, 2026)

Ashley's idea: wire the Decisions API, an AI agent, and a script
run by 3Pass, artifactIdentifier, S3A, PaperLab, and friends, so
token use drops drastically.

## Why it works — the token math from today's receipts

Screening a paper through the Decisions API costs the abstract
plus metadata, and zero output tokens — the API never generates
text. Full-text generative screening costs the whole PDF plus
generated output, every time a new question is asked.

Measured today (input tokens, output always 0):

- 11-question gap map over 569 papers: ~969,000 input tokens
  total, ~1,700 per paper.
- 1-question probe over 569 papers: 233,257 tokens, ~410 per
  paper.
- Full-text PDF of one paper: 5,600–23,900 tokens (slice_52
  5,623; slice_42 20,353; slice_91 23,888) — before a single
  output token.

So screening via Decisions API is roughly **12x cheaper on input
than full-texting the same paper, and output tokens go to zero**.
A generative approach that re-reads a paper for every new question
pays the full-text cost again each time; this pipeline pays the
abstract cost once and reuses it.

## The pipeline

1. **Ingest — 3Pass + PaperLab + artifactIdentifier.** A paper
   comes in; 3Pass turns it into a corpus record, PaperLab /
   artifactIdentifier classify it with provenance intact. Output
   is a structured record: title, authors, DOI, abstract,
   fingerprint (SHA-256), type. Deterministic code, no LLM
   tokens for most of it.
2. **Store — S3A.** The record lands in the paper corpus (Tile
   12) with its citation fingerprint (Tile 32). Sealed once,
   never recomputed. The next question set reuses the stored
   abstract and metadata; only new papers or new questions cost
   anything.
3. **Judge — Decisions API.** The question map (v4 gaps, probe
   questions, evaluation criteria when they exist) runs over
   abstract + OpenAlex metadata. Calibrated probabilities, zero
   output tokens. Confidence routes the paper: high confidence →
   the decision record is sealed; low confidence or band
   [0.3, 0.6] → escalate.
4. **Escalate — AI agent, ontology-closed.** Only band papers
   and only the uncertain questions reach the agent. The agent
   reads full text through the PDF route the metadata already
   gives (25/30 papers in the pilot), answers the same closed
   questions, and traces every step in Tile 11 linked to human
   decisions in Tile 10. The human gate seals anything that
   matters. The metadata pilot showed metadata can sometimes
   resolve a band paper without full text at all (slice_02) — so
   escalation itself has two rungs: metadata first, full text
   second.
5. **Account — token use per step.** Every stage logs its token
   use into the trace (Tile 11 carries token counts per step).
   Cost provenance alongside claim provenance: the cost of a
   synthesis is visible and auditable, which is the token gap
   turned into a measurement.

## The escalation rule is where the savings live

From the 285-run, the band queue was 52 papers. Across 569 it is
roughly 60–80. So about **12% of papers ever get full-texted**;
the other 88% are decided on abstract + metadata. The agent — the
expensive part — only ever sees the uncertain tenth.

## What the script has to do

One orchestrator, five jobs: call the ingest tools and write the
S3A record; fetch OpenAlex metadata and attach the PDF route;
run the Decisions API map and read the confidence; escalate band
papers to the agent (metadata rung, then full-text rung); seal
the decision record with its token accounting. The script's tool
interfaces (3Pass, PaperLab, artifactIdentifier CLIs/APIs) need
verifying against the repos before it is written — this note is
the design, not the build.

## Why this is the dissertation's answer to the token gap

The token gap (7/569) says nobody studies what AI-assisted
research costs. This pipeline does not just study it — it is the
thing that makes the cost small and visible. Token efficiency
becomes an evaluation criterion (tokens per verified claim, cost
per synthesis) measured by the pipeline itself, on its own runs.

## The registry — judged-paper ledger (Ashley, Dec 10)

Once a paper has been through the process, its decision record
goes into a registry. When the same paper comes up again in
another Scholar Explorer query, the query uses the stored record
to add it to the list — no re-judging, no new tokens.

**How it works.** A query retrieves candidate papers by semantic
similarity. For each candidate, the registry is checked by
fingerprint (abstract SHA-256, plus DOI where available):

- Judged and sealed → the stored scores attach to the result
  (relevance, gaps, method, population, confidence) and the paper
  joins the list with those scores shown. Cost: zero new tokens.
- Not judged → the paper routes through the pipeline (judge on
  abstract + metadata), the result is registered, and the paper
  joins the list.
- Judged but stale (the question map changed version, e.g. v4 →
  v5) → only the changed questions are re-judged, and the record
  is updated.

**Identity is the first job.** The Ali duplicate (same paper under
a DOI and under `pubmed:41610815`, scored 0.63 and 0.38) shows the
registry must resolve identity before it trusts a lookup: DOI /
PMID cross-check first, title-normalized dedupe as fallback. A
paper already in the registry under a different identifier must
be found, not judged twice.

**Where it lives.** S3A is the durable home — the paper in the
corpus (Tile 12), the decision record riding with it. The
orchestrator's `decisions-suggested.jsonl` is the working form of
the same ledger: keyed by paper, stamped with the abstract
SHA-256, with the skip-if-already-judged rule already
implemented. The registry is that rule, made durable and
queryable.

**The trust rule.** Only sealed records are reused as authority.
Suggestions are visible but flagged as unsealed. This is the
memory model applied to the corpus: durable memory is earned —
a record earns its place in the registry by passing the human
gate, with the decision record naming its evidence. Nothing
secondhand becomes authority without that check.

**Why it matters.** The registry is what makes the token savings
compound. The first query over a new corpus pays the judging
cost; the second query over overlapping papers pays almost
nothing for the overlap. Without it, every query starts from
zero; with it, each query makes the next one cheaper — and the
relevance score on each result is the trust signal the semantic
query was designed around: a high score means the result is what
the searcher wants, backed by a sealed decision record.

**Open design points.** Question-map versioning (which records
need re-judging when the map changes); identity-resolution rules;
whether the registry is per-vault (one researcher's corpus) or
shared; how search ranking uses the stored scores (relevance as
the ranking signal, gap flags as filters).
