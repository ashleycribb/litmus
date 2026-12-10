"""Token-use probe: does any paper address token use — tokens consumed,
token cost, token efficiency, or context-window/token limits — as a
central topic or reported measure in AI-assisted research?
Run over the 100-paper slice first. Saves results-token-probe.json.
"""
import json
import os
import subprocess
import sys

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)

QUESTIONS = {
    "gap_token_use": {
        "type": "noul",
        "instructions": (
            "Does this paper address token use — the number of tokens "
            "consumed, token cost, token efficiency, or context-window and "
            "token limits — as a central topic of study or a reported measure "
            "in AI-assisted research or AI-assisted literature review? "
            "Answer yes only if token use, cost, efficiency, or limits are a "
            "central concern of the paper or a reported outcome (for example "
            "tokens per task, cost per synthesis, or efficiency as an "
            "evaluation criterion). A passing mention of tokens (for example "
            "tokenizer details or a token count in a methods footnote) does "
            "not count."
        ),
    },
}


def main():
    papers = json.load(open("slice-100.json"))
    out = {}
    if os.path.exists("results-token-probe.json"):
        out = json.load(open("results-token-probe.json"))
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
        print(f"{key} done ({resp.get('usage', {}).get('total_tokens')} tokens)")
    with open("results-token-probe.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"saved {len(out)} results to results-token-probe.json")


if __name__ == "__main__":
    main()
