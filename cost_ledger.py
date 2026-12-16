"""Cost ledger summary + pre-call budget guard for Litmus.

Implements two lessons filed Dec 14, 2026 from the AWS Agent Tokenomics
Framework (see adm-her-bench-lessons-dec13.md addendum):

  - Observability: the raw token-ledger.jsonl the orchestrator already
    writes gets a median/mean/p90 summary, per stage and overall, so
    token-use numbers come from the pipeline itself in the same
    reporting form as the OpenAI per-query accounting (median/mean/p90),
    never hand arithmetic. Measured (API-reported) and estimated
    (local fallback) counts are reported separately — an estimate is
    never silently averaged in as if it were measured.
  - Governance: a budget guard checked BEFORE each judge call, in the
    loop, so no call skips the check. A limit trip raises
    BudgetExceeded naming which limit applied, and the orchestrator
    stops the run cleanly instead of reconciling after the bill.

Stdlib only. No prices are baked in: dollars depend on the provider's
rate card, which changes; tokens are the durable record. Callers who
want dollars pass a rate to summarize().
"""

import json
import math
import os


class BudgetExceeded(Exception):
    """A pre-call budget check failed. `limit` names which ceiling."""

    def __init__(self, limit, ceiling, projected, stage=None, key=None):
        self.limit = limit
        self.ceiling = ceiling
        self.projected = projected
        self.stage = stage
        self.key = key
        where = f" at {stage}" + (f" for {key}" if key else "") if stage else ""
        super().__init__(
            f"{limit} token ceiling {ceiling:,} would be exceeded{where}: "
            f"projected {projected:,} tokens"
        )


class BudgetGuard:
    """Pre-call token ceilings: per run and per call.

    check() is called with the estimated input tokens before a judge
    call; record() is called with the actual logged tokens after it,
    so the run total tracks measured spend where the API reported it.
    """

    def __init__(self, run_ceiling=None, per_call_ceiling=None):
        self.run_ceiling = run_ceiling
        self.per_call_ceiling = per_call_ceiling
        self.spent = 0
        self.calls = 0

    def check(self, estimated_tokens, stage=None, key=None):
        if self.per_call_ceiling is not None and estimated_tokens > self.per_call_ceiling:
            raise BudgetExceeded(
                "per-call", self.per_call_ceiling, estimated_tokens, stage, key
            )
        if self.run_ceiling is not None and self.spent + estimated_tokens > self.run_ceiling:
            raise BudgetExceeded(
                "run", self.run_ceiling, self.spent + estimated_tokens, stage, key
            )

    def record(self, actual_tokens):
        self.spent += actual_tokens
        self.calls += 1


def read_ledger(path):
    """Ledger records from token-ledger.jsonl; [] if absent. Bad lines skipped."""
    if not os.path.exists(path):
        return []
    records = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except Exception:
                continue
    return records


def _stats(values):
    """n/total/median/mean/p90 for a list of token counts (nearest-rank p90)."""
    if not values:
        return {"n": 0, "total": 0, "median": None, "mean": None, "p90": None}
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    median = ordered[mid] if n % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    p90 = ordered[max(0, math.ceil(0.9 * n) - 1)]
    return {
        "n": n,
        "total": sum(ordered),
        "median": median,
        "mean": sum(ordered) / n,
        "p90": p90,
    }


def summarize(records, rate_per_million=None):
    """Median/mean/p90 input-token summary, overall and per stage.

    Measured and estimated records are counted separately in each
    bucket. `rate_per_million` (dollars per 1M input tokens) adds a
    total_dollars field when supplied; omitted by default because
    rate cards change and tokens are the durable record.
    """

    def bucket(recs):
        values = [r.get("input_tokens", 0) for r in recs]
        out = _stats(values)
        out["output_total"] = sum(r.get("output_tokens", 0) for r in recs)
        out["measured"] = _stats(
            [r.get("input_tokens", 0) for r in recs if not r.get("estimated")]
        )
        out["estimated"] = _stats(
            [r.get("input_tokens", 0) for r in recs if r.get("estimated")]
        )
        if rate_per_million is not None:
            out["total_dollars"] = out["total"] / 1_000_000 * rate_per_million
        return out

    stages = {}
    for rec in records:
        stages.setdefault(rec.get("stage", "unknown"), []).append(rec)
    return {
        "overall": bucket(records),
        "stages": {stage: bucket(recs) for stage, recs in sorted(stages.items())},
    }


def format_summary(summary):
    """One line per bucket, OpenAI-style median/mean/p90 reporting."""

    def line(name, b):
        if b["n"] == 0:
            return f"{name}: no calls logged"
        text = (
            f"{name}: {b['n']} calls, {b['total']:,} input tokens "
            f"(median {b['median']:,.0f}, mean {b['mean']:,.0f}, "
            f"p90 {b['p90']:,.0f}), {b['output_total']:,} output"
        )
        if b["estimated"]["n"]:
            text += (
                f" | {b['estimated']['n']} estimated "
                f"({b['estimated']['total']:,} tokens), "
                f"{b['measured']['n']} measured"
            )
        if "total_dollars" in b:
            text += f" | ${b['total_dollars']:.4f}"
        return text

    lines = [line("cost ledger overall", summary["overall"])]
    for stage, b in summary["stages"].items():
        lines.append("  " + line(stage, b))
    return "\n".join(lines)
