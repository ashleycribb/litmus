"""Tests for registry.py + orchestrator registry integration.

Stdlib unittest, no live API calls: the judge is always a stub that
counts its calls, so "registry hit spends zero judge calls" is proven,
not asserted. All abstracts here are synthetic, invented for the tests.

Run: python3 -m unittest test_registry -v
"""

import copy
import json
import os
import tempfile
import unittest

from registry import (
    Registry,
    RegistryConflict,
    abstract_sha256,
    extract_pmid,
    fingerprint,
    normalize_doi,
    normalize_title,
    question_hash,
    question_map_fingerprint,
    staleness,
)

QUESTIONS = {
    "about_topic": {
        "type": "noul",
        "instructions": "Is this paper about the topic?",
        "criteria": {"true_description": "About it.",
                     "false_description": "Not about it."},
    },
    "method": {
        "type": "choice",
        "instructions": "What method?",
        "criteria": {"survey": "Survey.", "other": "Other."},
    },
    "relevance": {
        "type": "score",
        "instructions": "How relevant?",
        "criteria": ["Not relevant.", "Somewhat.", "Directly."],
    },
}

PAPER = {
    "key": "synthetic_01",
    "title": "A Synthetic Study of Widgets in Classrooms",
    "doi": "10.1000/synthetic.001",
    "abstract": "We invented this abstract to test a registry. "
                "Widgets were observed. Nothing here is a real paper.",
}
ANSWERS = {
    "about_topic": {"type": "noul", "noul": 0.9, "confidence": 0.9},
    "method": {"type": "choice", "choice": "survey", "confidence": 0.8},
    "relevance": {"type": "score", "score": 2.5, "confidence": 0.7},
}


class StubJudge:
    """Counts calls; answers every question it is given, generically."""

    def __init__(self):
        self.calls = []
        self.subset_calls = []

    def __call__(self, subset):
        self.calls.append(sorted(subset))
        return {qid: {"type": q["type"], "stub": True, "confidence": 0.99,
                      "noul": 0.01, "choice": "other", "score": 1.0}
                for qid, q in subset.items()}

    def orchestrator_judge(self, text, questions):
        self.calls.append(sorted(questions))
        return {"answers": self._answers(questions),
                "usage": {"total_tokens": 100}}

    def orchestrator_subset(self, text, questions):
        self.subset_calls.append(sorted(questions))
        return {"answers": self._answers(questions),
                "usage": {"total_tokens": 50}}

    @staticmethod
    def _answers(questions):
        return {qid: {"type": q["type"], "confidence": 0.99, "noul": 0.01,
                      "choice": "other", "score": 1.0}
                for qid, q in questions.items()}


class TestFingerprints(unittest.TestCase):
    def test_doi_normalization(self):
        self.assertEqual(normalize_doi("https://doi.org/10.1000/ABC.Def"),
                         "10.1000/abc.def")
        self.assertEqual(normalize_doi("  DOI:10.1000/X.001 "), "10.1000/x.001")
        self.assertEqual(normalize_doi("http://dx.doi.org/10.1/Y"),
                         "10.1/y")
        self.assertIsNone(normalize_doi(""))
        self.assertIsNone(normalize_doi(None))

    def test_pmid_extraction(self):
        self.assertEqual(extract_pmid({"key": "pubmed:41610815"}), "41610815")
        self.assertEqual(extract_pmid({"doi": "pubmed:12345"}), "12345")
        self.assertEqual(extract_pmid({"pmid": 999}), "999")
        self.assertEqual(
            extract_pmid({"ids": {"pmid": "https://pubmed.ncbi.nlm.nih.gov/777/"}}),
            "777")
        self.assertEqual(
            extract_pmid({"identifiers": ["PMID: 4242"]}), "4242")
        self.assertIsNone(extract_pmid({"doi": "10.1000/x"}))

    def test_title_normalization(self):
        self.assertEqual(
            normalize_title("  The  Quick—Brown: Foxes! (Revisited) "),
            "the quick brown foxes revisited")
        self.assertEqual(normalize_title("Café Étude"), "cafe etude")
        self.assertIsNone(normalize_title(""))

    def test_abstract_fingerprint(self):
        self.assertEqual(abstract_sha256("  hello world "),
                         abstract_sha256("hello world"))
        self.assertNotEqual(abstract_sha256("hello"), abstract_sha256("bye"))
        self.assertIsNone(abstract_sha256("   "))

    def test_fingerprint_combines_signals(self):
        ident = fingerprint(PAPER)
        self.assertEqual(ident["doi"], "10.1000/synthetic.001")
        self.assertEqual(ident["normalized_title"],
                         "a synthetic study of widgets in classrooms")
        self.assertEqual(len(ident["abstract_sha256"]), 64)


class TestIdentityResolution(unittest.TestCase):
    def test_doi_vs_pubmed_duplicate_resolves_to_one_record(self):
        """The Ali-duplicate case: same paper, DOI vs pubmed:<id>."""
        reg = Registry(questions=QUESTIONS)
        judge = StubJudge()
        under_doi = {
            "key": "synthetic_ali_doi",
            "title": "Synthetic Ontology-Constrained Assistant Study",
            "doi": "10.1000/synthetic.ali",
            "abstract": "Invented abstract about a constrained assistant. "
                        "Synthetic, for identity testing only.",
        }
        under_pubmed = {
            "key": "pubmed:41610815",
            "title": "Synthetic Ontology-Constrained Assistant Study",
            "doi": "pubmed:41610815",
            "abstract": under_doi["abstract"],
        }
        # First arrival judged + registered under its DOI.
        reg.register(under_doi, answers=dict(ANSWERS))
        # Second arrival under pubmed:<id> must be a HIT, not a re-judge.
        look = reg.lookup(under_pubmed, questions=QUESTIONS)
        self.assertEqual(look["status"], "hit")
        self.assertIn(look["matched_by"], ("abstract_sha256",
                                           "normalized_title"))
        record, stale, judged = reg.rejudge_stale(
            under_pubmed, QUESTIONS, judge)
        self.assertEqual(judged, [])
        self.assertEqual(judge.calls, [])  # zero judge calls
        # Registering the pubmed arrival merges identifiers into the
        # same record instead of creating a duplicate.
        merged = reg.register(under_pubmed, answers=dict(ANSWERS))
        self.assertEqual(len(reg), 1)
        self.assertEqual(merged["identifiers"]["doi"],
                         "10.1000/synthetic.ali")
        self.assertEqual(merged["identifiers"]["pmid"], "41610815")
        self.assertTrue(any("pmid learned" in n for n in merged["notes"]))
        # Now either identifier alone finds it.
        self.assertEqual(reg.lookup({"doi": "10.1000/SYNTHETIC.ALI"})["status"],
                         "hit")
        self.assertEqual(reg.lookup({"key": "pubmed:41610815"})["status"],
                         "hit")
        self.assertEqual(
            reg.lookup({"key": "pubmed:41610815"})["matched_by"], "pmid")

    def test_match_order_doi_beats_title(self):
        reg = Registry(questions=QUESTIONS)
        reg.register(PAPER, answers=dict(ANSWERS))
        look = reg.lookup({"doi": "https://doi.org/10.1000/SYNTHETIC.001",
                           "title": PAPER["title"]})
        self.assertEqual(look["status"], "hit")
        self.assertEqual(look["matched_by"], "doi")

    def test_conflicting_identifiers_flagged_never_merged(self):
        reg = Registry(questions=QUESTIONS)
        reg.register(PAPER, answers=dict(ANSWERS))
        other = {"key": "synthetic_02", "title": "A Different Synthetic Paper",
                 "doi": "10.1000/synthetic.002",
                 "abstract": "Another invented abstract, entirely separate."}
        reg.register(other, answers=dict(ANSWERS))
        # Candidate carries PAPER's DOI but other's abstract hash:
        # two records match different identifiers -> conflict.
        candidate = {"title": "Ambiguous Candidate",
                     "doi": PAPER["doi"], "abstract": other["abstract"]}
        look = reg.lookup(candidate)
        self.assertEqual(look["status"], "conflict")
        self.assertEqual(len(look["conflicts"]), 2)
        self.assertFalse(look["authority"])
        with self.assertRaises(RegistryConflict):
            reg.register(candidate, answers=dict(ANSWERS))
        self.assertEqual(len(reg), 2)  # nothing merged, nothing added
        got = reg.query([candidate])
        self.assertEqual(len(got["conflicts"]), 1)
        self.assertEqual(got["misses"], [])

    def test_abstract_change_flagged(self):
        reg = Registry(questions=QUESTIONS)
        reg.register(PAPER, answers=dict(ANSWERS))
        changed = dict(PAPER, abstract="A rewritten invented abstract.")
        look = reg.lookup(changed, questions=QUESTIONS)
        self.assertEqual(look["status"], "hit")
        self.assertTrue(look["abstract_changed"])


class TestTrustRule(unittest.TestCase):
    def test_suggestion_flagged_not_authority(self):
        reg = Registry(questions=QUESTIONS)
        record = reg.register(PAPER, answers=dict(ANSWERS))
        self.assertFalse(record["authority"])
        self.assertFalse(record["sealed"])
        look = reg.lookup(PAPER)
        self.assertEqual(look["status"], "hit")
        self.assertFalse(look["authority"])
        got = reg.query([PAPER])
        self.assertFalse(got["results"][0]["authority"])
        self.assertEqual(got["results"][0]["scores"], ANSWERS)

    def test_sealing_promotes_to_authority(self):
        reg = Registry(questions=QUESTIONS)
        reg.register(PAPER, answers=dict(ANSWERS))
        sealed = reg.seal(PAPER, "Test Human",
                              expected_revision=reg.records[0]["review_revision"])
        self.assertTrue(sealed["authority"])
        self.assertTrue(sealed["sealed"])
        self.assertEqual(sealed["sealed_by"], "Test Human")
        self.assertTrue(reg.lookup(PAPER)["authority"])
        with self.assertRaises(ValueError):
            reg.seal(PAPER, "", expected_revision="")

    def test_rejudging_sealed_record_demotes_it(self):
        reg = Registry(questions=QUESTIONS)
        reg.register(PAPER, answers=dict(ANSWERS))
        reg.seal(PAPER, "Test Human",
                              expected_revision=reg.records[0]["review_revision"])
        changed_map = copy.deepcopy(QUESTIONS)
        changed_map["about_topic"]["instructions"] = "Reworded question?"
        judge = StubJudge()
        record, stale, judged = reg.rejudge_stale(PAPER, changed_map, judge)
        self.assertEqual(judged, ["about_topic"])
        self.assertFalse(record["authority"])  # new answers not gated
        self.assertTrue(any("demoted from sealed" in n
                            for n in record["notes"]))


class TestStaleness(unittest.TestCase):
    def test_question_hash_sensitive_to_wording_and_options(self):
        base = question_hash("about_topic", QUESTIONS["about_topic"])
        reworded = copy.deepcopy(QUESTIONS["about_topic"])
        reworded["instructions"] += " Really?"
        self.assertNotEqual(base, question_hash("about_topic", reworded))
        reoptioned = copy.deepcopy(QUESTIONS["method"])
        reoptioned["criteria"]["survey"] = "Questionnaire."
        self.assertNotEqual(question_hash("method", QUESTIONS["method"]),
                            question_hash("method", reoptioned))
        # Criteria dict order is not meaning; list order is.
        shuffled = {"type": "choice", "instructions": "What method?",
                    "criteria": {"other": "Other.", "survey": "Survey."}}
        self.assertEqual(question_hash("method", QUESTIONS["method"]),
                         question_hash("method", shuffled))
        legend = copy.deepcopy(QUESTIONS["relevance"])
        legend["criteria"] = list(reversed(legend["criteria"]))
        self.assertNotEqual(question_hash("relevance", QUESTIONS["relevance"]),
                            question_hash("relevance", legend))
        self.assertNotEqual(question_map_fingerprint(QUESTIONS),
                            question_map_fingerprint(
                                {**QUESTIONS, "extra": QUESTIONS["method"]}))

    def test_staleness_changed_added_removed(self):
        reg = Registry(questions=QUESTIONS)
        record = reg.register(PAPER, answers=dict(ANSWERS))
        new_map = copy.deepcopy(QUESTIONS)
        new_map["about_topic"]["instructions"] = "Changed wording?"
        del new_map["method"]
        new_map["new_gap"] = {"type": "noul", "instructions": "New?",
                              "criteria": {"true_description": "Yes.",
                                           "false_description": "No."}}
        stale = staleness(record, new_map)
        self.assertTrue(stale["stale"])
        self.assertEqual(stale["changed"], ["about_topic"])
        self.assertEqual(stale["added"], ["new_gap"])
        self.assertEqual(stale["removed"], ["method"])
        self.assertEqual(stale["unchanged"], ["relevance"])

    def test_partial_rejudge_keeps_unchanged_drops_removed(self):
        reg = Registry(questions=QUESTIONS)
        reg.register(PAPER, answers=dict(ANSWERS))
        new_map = copy.deepcopy(QUESTIONS)
        new_map["about_topic"]["instructions"] = "Changed wording?"
        del new_map["method"]
        new_map["new_gap"] = {"type": "noul", "instructions": "New?",
                              "criteria": {"true_description": "Yes.",
                                           "false_description": "No."}}
        judge = StubJudge()
        record, stale, judged = reg.rejudge_stale(PAPER, new_map, judge)
        # Only changed + added reached the judge, in one subset call.
        self.assertEqual(judge.calls, [["about_topic", "new_gap"]])
        self.assertEqual(judged, ["about_topic", "new_gap"])
        # Unchanged answer kept byte-for-byte; removed dropped with note.
        self.assertEqual(record["answers"]["relevance"], ANSWERS["relevance"])
        self.assertNotIn("method", record["answers"])
        self.assertIn("new_gap", record["answers"])
        self.assertTrue(any("removed question dropped: method" in n
                            for n in record["notes"]))
        # Fresh under the new map now: zero further judge calls.
        judge2 = StubJudge()
        _, stale2, judged2 = reg.rejudge_stale(PAPER, new_map, judge2)
        self.assertFalse(stale2["stale"])
        self.assertEqual(judged2, [])
        self.assertEqual(judge2.calls, [])


class TestQueryAndPersistence(unittest.TestCase):
    def test_miss_listed_then_registers_as_suggestion(self):
        reg = Registry(questions=QUESTIONS)
        got = reg.query([PAPER])
        self.assertEqual(got["misses"], [PAPER])
        self.assertIsNone(got["results"][0]["scores"])
        judge = StubJudge()
        answers = judge(QUESTIONS)
        record = reg.register(PAPER, answers=answers)
        self.assertFalse(record["authority"])  # suggestion, not sealed
        got = reg.query([PAPER])
        self.assertEqual(got["misses"], [])
        self.assertEqual(got["results"][0]["status"], "hit")

    def test_jsonl_round_trip_append_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "registry.jsonl")
            reg = Registry(path, questions=QUESTIONS)
            reg.register(PAPER, answers=dict(ANSWERS))
            reg.seal(PAPER, "Test Human",
                              expected_revision=reg.records[0]["review_revision"])
            # Append-only: two snapshots on disk, one record on load.
            with open(path) as f:
                self.assertEqual(len(f.readlines()), 2)
            reloaded = Registry(path, questions=QUESTIONS)
            self.assertEqual(len(reloaded), 1)
            look = reloaded.lookup(PAPER)
            self.assertEqual(look["status"], "hit")
            self.assertTrue(look["authority"])
            self.assertEqual(look["record"]["answers"], ANSWERS)

    def test_legacy_import_and_sealed_legacy(self):
        legacy = {"key": "slice_99", "title": PAPER["title"],
                  "doi": PAPER["doi"],
                  "abstract_sha256": abstract_sha256(PAPER["abstract"]),
                  "answers": dict(ANSWERS), "usage": {"total_tokens": 10},
                  "status": "suggested — NOT sealed (human gate required)"}
        reg = Registry(questions=QUESTIONS)
        got = reg.import_legacy([legacy])
        self.assertEqual(got["imported"], 1)
        look = reg.lookup(PAPER, questions=QUESTIONS)
        self.assertEqual(look["status"], "hit")
        self.assertFalse(look["authority"])
        self.assertFalse(look["stale"]["stale"])  # assumed-current baseline
        self.assertTrue(any("assumed current" in n
                            for n in look["record"]["notes"]))
        sealed_legacy = dict(legacy, sealed_by="Test Human",
                             status="sealed by human gate")
        reg2 = Registry(questions=QUESTIONS)
        reg2.import_legacy([sealed_legacy], sealed=True)
        self.assertTrue(reg2.lookup(PAPER)["authority"])


class TestOrchestratorIntegration(unittest.TestCase):
    def _papers_file(self, tmp):
        papers = {
            "synthetic_01": {k: PAPER[k] for k in ("title", "doi", "abstract")},
            "synthetic_02": {
                "title": "Another Invented Paper About Gadgets",
                "doi": "10.1000/synthetic.002",
                "abstract": "Gadgets were also invented for this test. "
                            "No real findings are reported here.",
            },
        }
        path = os.path.join(tmp, "papers.json")
        with open(path, "w") as f:
            json.dump(papers, f)
        return path

    def test_second_run_all_hits_zero_judge_calls(self):
        import orchestrate_token_efficient_pipeline as orch

        with tempfile.TemporaryDirectory() as tmp:
            papers = self._papers_file(tmp)
            out = os.path.join(tmp, "out")
            judge = StubJudge()
            first = orch.main(
                ["--papers-json", papers, "--out-dir", out, "--run"],
                judge=judge.orchestrator_judge,
                judge_subset=judge.orchestrator_subset,
                meta_fetcher=lambda doi, dry_run: None,
            )
            self.assertEqual(first["judged"], 2)
            self.assertEqual(len(judge.calls), 2)
            self.assertTrue(os.path.exists(os.path.join(out, "registry.jsonl")))

            judge2 = StubJudge()
            second = orch.main(
                ["--papers-json", papers, "--out-dir", out, "--run"],
                judge=judge2.orchestrator_judge,
                judge_subset=judge2.orchestrator_subset,
                meta_fetcher=lambda doi, dry_run: None,
            )
            # The proof: all registry hits, zero judge calls either kind.
            self.assertEqual(second["judged"], 0)
            self.assertEqual(second["registry_hits"], 2)
            self.assertEqual(judge2.calls, [])
            self.assertEqual(judge2.subset_calls, [])
            # Suggested output not duplicated by the hit run.
            with open(os.path.join(out, "decisions-suggested.jsonl")) as f:
                self.assertEqual(len(f.readlines()), 2)

            # Sealing through the orchestrator promotes to authority,
            # still with zero judge calls.
            approvals = [arg for r in Registry(os.path.join(out, "registry.jsonl")).records
                         for arg in ("--reviewed-revision", r["review_revision"])]
            judge3 = StubJudge()
            third = orch.main(
                ["--papers-json", papers, "--out-dir", out, "--run",
                 "--seal", "--human", "Test Human"] + approvals,
                judge=judge3.orchestrator_judge,
                judge_subset=judge3.orchestrator_subset,
                meta_fetcher=lambda doi, dry_run: None,
            )
            self.assertEqual(third["sealed"], 2)
            self.assertEqual(judge3.calls, [])
            with open(os.path.join(out, "decisions-sealed.jsonl")) as f:
                sealed = [json.loads(line) for line in f]
            self.assertEqual(len(sealed), 2)
            self.assertTrue(all(r["authority"] and r["sealed_by"] == "Test Human"
                                for r in sealed))
            # Record fields preserved from the pre-registry format.
            for field in ("key", "title", "doi", "abstract_sha256",
                          "answers", "status"):
                self.assertIn(field, sealed[0])


    def test_seal_requires_an_explicit_revision(self):
        import orchestrate_token_efficient_pipeline as orch

        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            with self.assertRaises(SystemExit):
                orch.main(["--papers-json", self._papers_file(tmp),
                           "--out-dir", out, "--run", "--seal",
                           "--human", "Test Human"])
            self.assertFalse(os.path.exists(out))

    def test_old_approval_cannot_seal_changed_abstract(self):
        from unittest.mock import patch
        import orchestrate_token_efficient_pipeline as orch

        for mode in ("budget", "failed judge", "same answers"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(orch, "repo_path", return_value=None), \
                    patch.object(orch, "count_tokens", return_value=(100, True)):
                path = os.path.join(tmp, "papers.json")
                out = os.path.join(tmp, "out")
                registry_path = os.path.join(out, "registry.jsonl")
                paper = dict(PAPER)
                judge = StubJudge()

                def run(extra, callback):
                    with open(path, "w") as f:
                        json.dump({"synthetic": paper}, f)
                    return orch.main(["--papers-json", path, "--out-dir", out,
                                      "--run"] + extra, judge=callback,
                                     judge_subset=judge.orchestrator_subset,
                                     meta_fetcher=lambda doi, dry_run: None)

                self.assertEqual(run([], judge.orchestrator_judge)["judged"], 1)
                before = Registry(registry_path).records[0]
                seal_args = ["--seal", "--human", "Test Human",
                             "--reviewed-revision", before["review_revision"]]
                paper["abstract"] = "Updated synthetic abstract, same DOI."
                calls = []

                def judge_after_change(text, questions):
                    calls.append(True)
                    if mode == "failed judge":
                        raise RuntimeError("synthetic judge failure")
                    return judge.orchestrator_judge(text, questions)

                if mode == "budget":
                    seal_args += ["--token-budget", "1"]
                result = run(seal_args, judge_after_change)
                self.assertEqual(len(calls), 0 if mode == "budget" else 1)
                self.assertEqual(result["sealed"], 0)
                with open(os.path.join(out, "decisions-sealed.jsonl")) as f:
                    self.assertEqual(f.read(), "")
                current = Registry(registry_path).records[0]
                self.assertFalse(current["authority"])
                self.assertEqual(current["answers"], before["answers"])
                if mode == "same answers":
                    self.assertNotEqual(current["review_revision"],
                                        before["review_revision"])
                    self.assertEqual(current["abstract_sha256"],
                                     abstract_sha256(paper["abstract"]))
                with open(registry_path) as f:
                    first = json.loads(f.readline())
                    self.assertEqual(first["abstract_sha256"],
                                     before["abstract_sha256"])
                    self.assertFalse(first["sealed"])

    def test_registry_does_not_transfer_a_seal_to_changed_evidence(self):
        reg = Registry(questions=QUESTIONS)
        suggestion = reg.register(PAPER, answers=ANSWERS)
        approved = suggestion["review_revision"]
        reg.seal(PAPER, "Test Human", expected_revision=approved)
        revised = {**PAPER, "abstract": "New synthetic evidence."}
        with self.assertRaisesRegex(ValueError, "current abstract"):
            reg.seal(revised, "Test Human", expected_revision=approved)
        next_record = reg.register(revised, answers=ANSWERS)
        self.assertFalse(next_record["authority"])
        self.assertNotEqual(next_record["review_revision"], approved)
        with self.assertRaisesRegex(ValueError, "revision"):
            reg.seal(revised, "Test Human", expected_revision=approved)


    def test_question_map_change_requires_new_review_even_if_answers_match(self):
        reg = Registry(questions=QUESTIONS)
        old = reg.register(PAPER, answers=ANSWERS)
        reg.seal(PAPER, "Test Human", expected_revision=old["review_revision"])
        new_questions = copy.deepcopy(QUESTIONS)
        new_questions["method"]["instructions"] = "Use the primary method."
        reg.questions = new_questions
        with self.assertRaisesRegex(ValueError, "stale question map"):
            reg.seal(PAPER, "Test Human", expected_revision=old["review_revision"])
        updated = reg.register(PAPER, answers=ANSWERS)
        self.assertFalse(updated["authority"])
        self.assertNotEqual(updated["review_revision"], old["review_revision"])


if __name__ == "__main__":
    unittest.main()
