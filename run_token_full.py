"""Full-corpus token-use probe: the gap_token_use question from
run_token_probe.py over all 569 scored papers
(corpus-285 + corpus-149 + corpus-135).
Saves results-token-full.json. Resume-safe.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_token_probe import QUESTIONS

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)


def main():
    papers = {}
    for fname in ("corpus-285.json", "corpus-149.json", "corpus-135.json"):
        papers.update(json.load(open(fname)))
    out = {}
    if os.path.exists("results-token-full.json"):
        out = json.load(open("results-token-full.json"))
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
        if len(out) % 100 == 0:
            print(f"  ...{len(out)}/{len(papers)}")
    with open("results-token-full.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"saved {len(out)} results to results-token-full.json")


if __name__ == "__main__":
    main()
