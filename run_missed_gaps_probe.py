"""Missed-gaps probe: 5 candidate gap questions the v1-v4 map never asked,
run over the 100-paper slice. Each is a noul with a centrality test:
the topic must be central to the paper, not mentioned in passing.

Questions:
- gap_evaluation: evaluation method / benchmark / metric for
  AI-assisted literature review quality (not general LLM benchmarks).
- gap_learning_outcomes: measures the student's own lit-review skill
  improving (learning/transfer), not just the quality of the tool's output.
- gap_longitudinal: studies effects over weeks/months, not one session.
- gap_equity_access: cost, access, equity, or who can use the tools.
- gap_interaction: how users actually work with the tool (prompting,
  verification behaviour, workflow), not just outcomes.
Saves results-missed-gaps-probe.json.
"""
import json
import os
import subprocess
import sys

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)

PROBE_QUESTIONS = [
    {
        "key": "gap_evaluation",
        "type": "noul",
        "instructions": (
            "Does this paper develop or use an evaluation method, benchmark, "
            "or metric specifically for the quality of AI-assisted literature "
            "review (for example synthesis quality, source selection, or "
            "attribution accuracy)? A general LLM benchmark (for example MMLU, "
            "GPQA, or a coding benchmark) does not count. The evaluation must "
            "be central to the paper, not mentioned in passing. Answer yes "
            "only if the paper's main contribution or main study is such an "
            "evaluation."
        ),
    },
    {
        "key": "gap_learning_outcomes",
        "type": "noul",
        "instructions": (
            "Does this paper measure whether the student or researcher's own "
            "literature-review skill improves through using the AI tool "
            "(learning, transfer, or skill growth), rather than only measuring "
            "the quality of the tool's output? Answer yes only if improved "
            "human skill is a measured outcome of the study, not a hope or "
            "claim in the discussion."
        ),
    },
    {
        "key": "gap_longitudinal",
        "type": "noul",
        "instructions": (
            "Does this paper study effects over an extended period (weeks or "
            "months, with repeated measures or follow-up), rather than a single "
            "session or one-off task? Answer yes only if the study design "
            "itself is longitudinal."
        ),
    },
    {
        "key": "gap_equity_access",
        "type": "noul",
        "instructions": (
            "Does this paper address cost, access, equity, or who can and "
            "cannot use AI literature-review tools (for example affordability, "
            "institutional access, language, or disability)? Answer yes only "
            "if equity or access is a central concern of the paper, not a "
            "single sentence in the limitations."
        ),
    },
    {
        "key": "gap_interaction",
        "type": "noul",
        "instructions": (
            "Does this paper study how users actually work with the AI tool "
            "while using it — prompting behaviour, verification behaviour, "
            "checking sources, or workflow — rather than only measuring "
            "outcomes after use? Answer yes only if interaction behaviour is "
            "a main object of study."
        ),
    },
]


def main():
    papers = json.load(open("slice-100.json"))
    out = {}
    if os.path.exists("results-missed-gaps-probe.json"):
        out = json.load(open("results-missed-gaps-probe.json"))
    for key in sorted(papers):
        if key in out:
            continue
        p = papers[key]
        text = f"Title: {p['title']}\nAbstract: {p['abstract']}"
        body = json.dumps(
            {"model": "gemini-decision-1", "input": text,
             "questions": {q["key"]: {"type": q["type"], "instructions": q["instructions"]} for q in PROBE_QUESTIONS}}
        ).encode()
        proc = subprocess.run(
            [sys.executable, HELPER], input=body, capture_output=True, timeout=180
        )
        if proc.returncode != 0:
            print(f"{key} FAIL:", proc.stderr.decode("utf-8", "replace")[:200])
            continue
        resp = json.loads(proc.stdout.decode("utf-8"))
        out[key] = {"title": p["title"], "answers": resp.get("answers", {}),
                    "usage": resp.get("usage", {})}
        print(f"{key} done ({resp.get('usage', {}).get('total_tokens')} tokens)")
    with open("results-missed-gaps-probe.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"saved {len(out)} results to results-missed-gaps-probe.json")


if __name__ == "__main__":
    main()
