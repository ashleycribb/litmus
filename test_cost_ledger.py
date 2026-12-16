"""Tests for cost_ledger: median/mean/p90 summary + pre-call budget guard."""

import json
import os
import tempfile
import unittest

from cost_ledger import (
    BudgetExceeded,
    BudgetGuard,
    format_summary,
    read_ledger,
    summarize,
)


def rec(stage, tokens, estimated=False, output=0):
    return {
        "stage": stage,
        "paper": "k",
        "input_tokens": tokens,
        "output_tokens": output,
        "estimated": estimated,
    }


class SummaryTests(unittest.TestCase):
    def test_median_mean_p90(self):
        records = [rec("judge", t) for t in (100, 200, 300, 400, 1000)]
        overall = summarize(records)["overall"]
        self.assertEqual(overall["n"], 5)
        self.assertEqual(overall["total"], 2000)
        self.assertEqual(overall["median"], 300)
        self.assertEqual(overall["mean"], 400)
        self.assertEqual(overall["p90"], 1000)

    def test_even_count_median(self):
        overall = summarize([rec("judge", 100), rec("judge", 300)])["overall"]
        self.assertEqual(overall["median"], 200)

    def test_per_stage_and_estimated_split(self):
        records = [
            rec("judge-abstract-only", 1700),
            rec("judge-abstract-only", 1800, estimated=True),
            rec("judge-metadata-rung", 900),
        ]
        summary = summarize(records)
        self.assertEqual(summary["stages"]["judge-abstract-only"]["n"], 2)
        self.assertEqual(summary["stages"]["judge-metadata-rung"]["total"], 900)
        self.assertEqual(summary["overall"]["measured"]["n"], 2)
        self.assertEqual(summary["overall"]["estimated"]["total"], 1800)

    def test_empty_ledger(self):
        summary = summarize([])
        self.assertEqual(summary["overall"]["n"], 0)
        self.assertIn("no calls logged", format_summary(summary))

    def test_dollars_only_with_rate(self):
        records = [rec("judge", 500_000)]
        self.assertNotIn("total_dollars", summarize(records)["overall"])
        priced = summarize(records, rate_per_million=2.0)["overall"]
        self.assertAlmostEqual(priced["total_dollars"], 1.0)

    def test_read_ledger_round_trip_and_bad_lines(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "token-ledger.jsonl")
            with open(path, "w") as f:
                f.write(json.dumps(rec("judge", 10)) + "\n")
                f.write("not json\n\n")
                f.write(json.dumps(rec("judge", 20)) + "\n")
            self.assertEqual(len(read_ledger(path)), 2)
            self.assertEqual(read_ledger(os.path.join(d, "missing.jsonl")), [])


class BudgetGuardTests(unittest.TestCase):
    def test_no_ceilings_never_trips(self):
        guard = BudgetGuard()
        guard.check(10**9)
        guard.record(10**9)
        guard.check(10**9)

    def test_per_call_ceiling_names_limit(self):
        guard = BudgetGuard(per_call_ceiling=5000)
        guard.check(5000)
        with self.assertRaises(BudgetExceeded) as ctx:
            guard.check(5001, stage="judge-abstract-only", key="slice_01")
        self.assertEqual(ctx.exception.limit, "per-call")
        self.assertIn("slice_01", str(ctx.exception))

    def test_run_ceiling_accumulates_actuals(self):
        guard = BudgetGuard(run_ceiling=3000)
        guard.check(1700)
        guard.record(1650)  # measured spend, not the estimate
        guard.check(1300)
        with self.assertRaises(BudgetExceeded) as ctx:
            guard.check(1400)
        self.assertEqual(ctx.exception.limit, "run")
        self.assertEqual(ctx.exception.projected, 3050)


if __name__ == "__main__":
    unittest.main()
