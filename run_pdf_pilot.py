"""Full-PDF pilot: run the v2 question map over a downloaded paper PDF.

Usage: python3 run_pdf_pilot.py <slice_key> <pdf_path>
Saves answers to results-pdf-pilot.json (merged).
"""
import base64
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_decisions import QUESTIONS

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)


def main():
    key, pdf_path = sys.argv[1], sys.argv[2]
    papers = json.load(open("slice-100.json"))
    p = papers[key]
    with open(pdf_path, "rb") as f:
        pdf_b64 = base64.b64encode(f.read()).decode("utf-8")
    body = json.dumps(
        {
            "model": "gemini-decision-1",
            "input": [
                {"type": "text", "text": f"Title: {p['title']}"},
                {
                    "type": "document",
                    "data": pdf_b64,
                    "mime_type": "application/pdf",
                    "resolution": "low",
                },
            ],
            "questions": QUESTIONS,
        }
    ).encode()
    proc = subprocess.run(
        [sys.executable, HELPER], input=body, capture_output=True, timeout=300
    )
    if proc.returncode != 0:
        print("FAIL:", proc.stderr.decode("utf-8", "replace")[:500])
        sys.exit(1)
    resp = json.loads(proc.stdout.decode("utf-8"))
    out = {}
    if os.path.exists("results-pdf-pilot.json"):
        out = json.load(open("results-pdf-pilot.json"))
    out[key] = {
        "title": p["title"],
        "doi": p["doi"],
        "pdf": pdf_path,
        "answers": resp.get("answers", {}),
        "usage": resp.get("usage", {}),
    }
    with open("results-pdf-pilot.json", "w") as f:
        json.dump(out, f, indent=2)
    a = resp["answers"]
    print(f"--- {key} (full PDF) ---")
    print(f"  about_genai_learning P(yes)={a['about_genai_learning']['noul']:.2f} conf={a['about_genai_learning']['confidence']:.2f}")
    print(f"  empirical P(yes)={a['empirical']['noul']:.2f} conf={a['empirical']['confidence']:.2f}")
    print(f"  about_lit_review P(yes)={a['about_lit_review']['noul']:.2f} conf={a['about_lit_review']['confidence']:.2f}")
    print(f"  population={a['population']['choice']} conf={a['population']['confidence']:.2f}")
    print(f"  method={a['method']['choice']} conf={a['method']['confidence']:.2f}")
    print(f"  relevance score={a['relevance']['score']:.2f} conf={a['relevance']['confidence']:.2f}")
    for g in ("gap_trust_calibration", "gap_fading", "gap_attribution", "gap_hallucination_litreview", "gap_ontology_closed"):
        print(f"  {g} P(yes)={a[g]['noul']:.2f} conf={a[g]['confidence']:.2f}")
    print(f"  usage: {resp.get('usage', {}).get('total_tokens')} total tokens")


if __name__ == "__main__":
    main()
