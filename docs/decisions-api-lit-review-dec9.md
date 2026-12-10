# Decisions API for a literature review — Dec 9, 2026

Source: [Decisions API docs](https://aistudio.google.com/docs/decisions-api) (read Dec 9, 2026).
Model: `gemini-decision-1`, via `client.decisions.create` (SDK 3.2+, v1beta) or
REST `POST https://generativelanguage.googleapis.com/v1beta/decisions`.

## What it is

A judgment API, not a writing API. It evaluates typed questions over shared
input (text, JSON, PDF documents, audio, images, video) and returns calibrated
probabilities. It generates **zero text tokens** — output token usage is always
0, only input tokens are billed.

Three question types:

- `noul` (yes/no): P(yes) from 0.01 to 0.99 + confidence.
- `choice`: pick one option from a fixed list; returns the choice plus a
  probability for every option (sums to 1) + confidence.
- `score`: rate against ordered rubric levels (2–10 recommended); returns a
  probability-weighted score, per-level probabilities, a legend mapping each
  index back to its description, + confidence.

Key properties:

- 1 to 1,000 questions per request; questions run in parallel and isolated —
  they cannot see each other, latency stays nearly flat, and the shared input
  counts once per request no matter how many questions you ask.
- **Confidence tells code whether to automate or escalate.** That is the
  human gate, built into the API's design.
- Context window 262,144 tokens. No context caching, no Batch API, no
  `gs://` URIs (use Files API URI, public/signed HTTPS URL, or inline
  base64). Question instructions are text only; the model never sees question
  keys, so the full question goes in `instructions`.
- Best practices: one decision per question, explicit criteria for every
  option/level, positive phrasing, send only the fields the questions need,
  treat input as untrusted, keep a human or second check on high-stakes
  actions.
- When to use: Decisions API for calibrated probabilities over closed-ended
  outcomes; Interactions API for generated text, summaries, explanations.

## How it maps onto a literature review (Scholar Explorer)

The API is a machine-readable judgment layer. It does the judging; a
generator writes the prose; the human makes the calls that matter. That is
DP4 (AI-as-draft) and the human gate, in API form.

1. **Screening / inclusion–exclusion.** One call per paper PDF with a map of
   `noul` questions: "Does this paper study AI-assisted literature review?",
   "Does it report an empirical evaluation?", "Does it address hallucination
   or attribution?" — each with explicit true/false criteria. P(yes) above a
   threshold includes; low confidence routes to human review. Replaces
   keyword screening and brittle free-text LLM judgments with numbers code
   can branch on.

2. **Relevance ranking (DP1, explainable ranking).** A `score` question
   against a 0–4 rubric ("off-topic" to "directly addresses the RQ") ranks
   the corpus. The score comes with per-level probabilities, so the ranking
   is auditable — a relevance score as a trust signal, which is the
   semantic-query rationale.

3. **Claim verification / hallucination checks.** `noul` over a paper plus a
   claim: "Does the paper's text support this claim?" with criteria for what
   counts as support. Low P(yes) or low confidence flags the claim for the
   human gate. Maps onto verified claims (tile 20) and the verification
   layer.

4. **Gap finding — the strongest use.** Gaps come from composing checks
   across the corpus in code, not from a generated summary:
   - Classify every paper with `choice` questions (method: RCT / case study /
     survey / theory; population: doctoral / undergrad / K-12; setting, ...).
     Count coverage per cell of the matrix — **empty cells are gaps**.
   - Score every paper on each dimension of interest; dimensions where no
     paper scores high are gaps.
   - Ask `noul` per paper for a gap candidate ("Does this paper address
     trust calibration in doctoral students?"); where P(yes) is low across
     the whole corpus, you have a candidate gap.
   - The `choice` catch-all ("other") surfaces papers that fit no category —
     edge cases that often point at a gap or at a taxonomy that needs
     revising (ontology work, tiles 16–17).
   - Honest limit: the API can only judge what is in the corpus. Absence in
     your corpus is not proof of absence in the literature — the gap claim
     is only as defensible as the corpus (the 598-record audit corpus
     matters here).

5. **The human gate, by the numbers.** High confidence + clear value
   auto-routes; low confidence escalates to the human. Every decision is a
   number with a probability, a question, and criteria — so it is traceable
   (xAPI tiles 10/11: decision, question, probability, threshold, outcome)
   and can be stored in S3A as the decision record.

## Pipeline shape

1. Ingest: paper PDFs (one paper per call; a corpus does not fit one call).
2. One call per paper with a question map: include/exclude `noul`s, method /
   population `choice`s, relevance `score`, claim-support `noul`s. Input
   tokens count once per request regardless of question count, so batching
   many questions per paper is cheap.
3. Store answers (probabilities + confidence + question text + criteria) in
   S3A as the decision record — tiles 10/11 traces, tile 20 verified claims.
4. Aggregate in code: coverage matrix, ranking, gap candidates.
5. Human gate: low-confidence items surface for review; high-confidence
   auto-routes.
6. Synthesis: a separate generation step (Interactions API / structured
   outputs) writes the narrative, citing the decision records.

## What it cannot do

- No text generation: it cannot write the synthesis, summary, or narrative.
  That is a separate step.
- Calibrated probabilities are the model's calibration, not ground truth.
  Needs validation against human judgments — Phase 1/Phase 2 evaluation:
  does the API's screening agree with human screeners (inter-rater
  agreement as a metric, RQ4/RQ5 territory).
- No context caching or Batch API: repeated input counts in full, so cost
  scales with corpus size (input tokens only, and questions share the input
  cost once per request).
- Questions are isolated: no chaining inside one call except by asking both
  and ignoring one, or a second request.
- Safety filters can return HTTP 400 instead of answers — handle that.

## Quick test before building

The [Decisions Playground](https://aistudio.google.com/apps/f6cbef57-8bad-443a-813f-4d4c8f9750af?fullscreenApplet=true)
lets you test yes/no, choice, and score questions interactively on custom
text and media, then export runnable code. Good first step: run the screening
question map over a handful of known papers and compare against your own
judgments.
