"""Full-corpus missed-gaps probe: the 5 probe questions from
run_missed_gaps_probe.py over all 569 scored papers
(corpus-285 + corpus-149 + corpus-135).
Saves results-missed-gaps-full.json. Resume-safe.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_missed_gaps_probe import PROBE_QUESTIONS

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)
QUESTIONS = {
    q["key"]: {"type": q["type"], "instructions": q["instructions"]}
    for q in PROBE_QUESTIONS
}


def main():
    papers = {}
    for fname in ("corpus-285.json", "corpus-149.json", "corpus-135.json"):
        papers.update(json.load(open(fname)))
    out = {}
    if os.path.exists("results-missed-gaps-full.json"):
        out = json.load(open("results-missed-gaps-full.json"))
    print(f"papers: {len(papers)} | already done: {len(out)}")
    for key in sorted(papers):
        if key in out:
            continue
        p = papers[key]
        text = f"Title: {p['title']}\nAbstract: {p['abstract']}"
        body = json.dumps(
            {"model": "gemini-decision-1", "input": text, "questions": QUESTIONS}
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
        if len(out) % 50 == 0:
            print(f"  ...{len(out)}/{len(papers)}")
    with open("results-missed-gaps-full.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"saved {len(out)} results to results-missed-gaps-full.json")


if __name__ == "__main__":
    main()
