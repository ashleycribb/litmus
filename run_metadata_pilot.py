"""Metadata pilot: run the v4 question map over abstract + OpenAlex metadata
for the original slice-30, and compare against abstract-only v4 scores.

Metadata block adds: type, venue, year, primary topic, top topics,
keywords, cited_by count, open-access status, full-text availability.
Saves results-meta30-v4.json.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_decisions import QUESTIONS

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)


def reconstruct(inv):
    if not inv:
        return ""
    words = []
    for w, pos in inv.items():
        for p in pos:
            words.append((p, w))
    return " ".join(w for _, w in sorted(words))


def meta_block(m):
    venue = (m.get("primary_location") or {}).get("source", {}).get("display_name") or ""
    pt = (m.get("primary_topic") or {}).get("display_name") or ""
    topics = ", ".join(
        t.get("display_name", "")
        for t in sorted(m.get("topics", []), key=lambda t: -t.get("score", 0))[:4]
        if t.get("display_name")
    )
    kws = ", ".join(
        k.get("display_name", "")
        for k in sorted(m.get("keywords", []), key=lambda k: -k.get("score", 0))[:8]
        if k.get("display_name")
    )
    pdf = any(l.get("pdf_url") for l in (m.get("locations") or []))
    parts = [
        f"Type: {m.get('type') or ''}",
        f"Venue: {venue}",
        f"Year: {m.get('publication_year') or ''}",
        f"Primary topic: {pt}",
        f"Topics: {topics}",
        f"Keywords: {kws}",
        f"Cited by: {m.get('cited_by_count')}",
        f"Open access: {m.get('open_access', {}).get('is_oa')}",
        f"Full text available: {m.get('has_fulltext')} (PDF: {pdf})",
    ]
    return "\n".join(parts)


def main():
    papers = json.load(open("slice-100.json"))
    meta = json.load(open("openalex-meta-30.json"))
    out = {}
    if os.path.exists("results-meta30-v4.json"):
        out = json.load(open("results-meta30-v4.json"))
    for i in range(1, 31):
        key = f"slice_{i:02d}"
        p, m = papers[key], meta[key]
        text = (
            f"Title: {p['title']}\nAbstract: {p['abstract']}\n\n"
            f"OpenAlex metadata:\n{meta_block(m)}"
        )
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
    with open("results-meta30-v4.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"saved {len(out)} results to results-meta30-v4.json")


if __name__ == "__main__":
    main()
