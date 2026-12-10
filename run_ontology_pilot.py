"""Ontology pilot v1: 10 decisions on the hallucination taxonomy (Contribution 4).

The 4 type names come from Ashley's Contribution 4 framing. The one-line
definitions below are PROPOSED drafts for Ashley to correct — they are
scaffolding, not his settled text. Evidence passages are real quotes/paraphrases
from papers already read in full (slice_02, slice_52, Puppart & Aru 2025).

One Decisions API call, 10 questions over shared input. Low-confidence
answers go to Ashley's gate; nothing here enters tiles 16-17.
"""
import json
import os
import subprocess
import sys

HELPER = os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)
MODEL = "gemini-decision-1"

SHARED_INPUT = """Proposed hallucination taxonomy for AI-assisted literature review
(Contribution 4). Definitions are drafts for the author to correct.

TYPE 1 — Fabricated Evidence: the AI invents sources, citations, data, or
quotations that do not exist, and presents them as real.
TYPE 2 — Logical Hallucination: the AI's reasoning is invalid — its
conclusions do not follow from the premises or evidence it cites, even when
the individual facts cited are real.
TYPE 3 — Confabulated Fact: the AI states a plausible-sounding but false
factual claim as if it were true, with no invented source attached.
TYPE 4 — Methodological Misalignment: the AI describes, applies, or
recommends a research method that does not fit the question, or misrepresents
what a method can show.

Evidence from papers read in full:
- Jin, Leaman & Lu 2023 (slice_02): GPT-3.5 produced fabricated titles and
  irrelevant PubMed IDs; it "does not consult any source of truth" and
  "cannot faithfully cite sources to allow their evidence to be verified."
  Hallucination is named "a significant issue."
- Alkaissi & McFarlane 2023 (slice_52, Cureus): ChatGPT in scientific writing
  produces fabricated references and false claims; authors warn that
  fabricated citations undermine academic writing.
- Puppart & Aru 2025: Estonian 12th graders accepted incorrect ChatGPT
  recommendations 52.1% of the time.
- Ali, Taha & Morsey 2026: ontology-grounded generation cut hallucination
  from ~63% to 1.7% across 60 clinical questions — evidence that constraining
  generation against an ontology reduces hallucination.
"""

QUESTIONS = {
    "belong_fabricated": {
        "type": "noul",
        "instructions": "Does Fabricated Evidence belong in the hallucination taxonomy as its own type?",
        "criteria": {
            "true_description": "Invented sources, citations, data, or quotations are a distinct, observed failure mode, supported by the evidence.",
            "false_description": "It is not distinct, or not supported by the evidence.",
        },
    },
    "belong_logical": {
        "type": "noul",
        "instructions": "Does Logical Hallucination belong in the hallucination taxonomy as its own type?",
        "criteria": {
            "true_description": "Invalid reasoning with real facts is a distinct, observed failure mode, supported by the evidence.",
            "false_description": "It is not distinct, or not supported by the evidence.",
        },
    },
    "belong_confabulated": {
        "type": "noul",
        "instructions": "Does Confabulated Fact belong in the hallucination taxonomy as its own type?",
        "criteria": {
            "true_description": "Plausible-sounding false factual claims with no invented source are a distinct, observed failure mode, supported by the evidence.",
            "false_description": "It is not distinct, or not supported by the evidence.",
        },
    },
    "belong_methodological": {
        "type": "noul",
        "instructions": "Does Methodological Misalignment belong in the hallucination taxonomy as its own type?",
        "criteria": {
            "true_description": "Wrong or misrepresented research methods are a distinct, observed failure mode, supported by the evidence.",
            "false_description": "It is not distinct, or not supported by the evidence.",
        },
    },
    "distinct_fab_conf": {
        "type": "noul",
        "instructions": "Are Fabricated Evidence and Confabulated Fact distinct types, or does one collapse into the other?",
        "criteria": {
            "true_description": "They are distinct: one invents a source, the other asserts a false fact with no source attached.",
            "false_description": "They overlap so much that one collapses into the other.",
        },
    },
    "distinct_fab_log": {
        "type": "noul",
        "instructions": "Are Fabricated Evidence and Logical Hallucination distinct types, or does one collapse into the other?",
        "criteria": {
            "true_description": "They are distinct: one invents evidence, the other reasons invalidly from evidence.",
            "false_description": "They overlap so much that one collapses into the other.",
        },
    },
    "distinct_fab_meth": {
        "type": "noul",
        "instructions": "Are Fabricated Evidence and Methodological Misalignment distinct types, or does one collapse into the other?",
        "criteria": {
            "true_description": "They are distinct: one invents evidence, the other misapplies method.",
            "false_description": "They overlap so much that one collapses into the other.",
        },
    },
    "distinct_conf_log": {
        "type": "noul",
        "instructions": "Are Confabulated Fact and Logical Hallucination distinct types, or does one collapse into the other?",
        "criteria": {
            "true_description": "They are distinct: one asserts a false fact, the other reasons invalidly.",
            "false_description": "They overlap so much that one collapses into the other.",
        },
    },
    "distinct_conf_meth": {
        "type": "noul",
        "instructions": "Are Confabulated Fact and Methodological Misalignment distinct types, or does one collapse into the other?",
        "criteria": {
            "true_description": "They are distinct: one asserts a false fact, the other misapplies method.",
            "false_description": "They overlap so much that one collapses into the other.",
        },
    },
    "distinct_log_meth": {
        "type": "noul",
        "instructions": "Are Logical Hallucination and Methodological Misalignment distinct types, or does one collapse into the other?",
        "criteria": {
            "true_description": "They are distinct: one is invalid reasoning, the other is a wrong or misrepresented method.",
            "false_description": "They overlap so much that one collapses into the other.",
        },
    },
}


def main():
    body = json.dumps(
        {"model": MODEL, "input": SHARED_INPUT, "questions": QUESTIONS}
    ).encode()
    proc = subprocess.run(
        [sys.executable, HELPER], input=body, capture_output=True, timeout=180
    )
    if proc.returncode != 0:
        print("FAIL:", proc.stderr.decode("utf-8", "replace")[:500])
        sys.exit(1)
    resp = json.loads(proc.stdout.decode("utf-8"))
    out = {
        "input": SHARED_INPUT,
        "answers": resp.get("answers", {}),
        "usage": resp.get("usage", {}),
    }
    with open("ontology-pilot-v1.json", "w") as f:
        json.dump(out, f, indent=2)
    for k, a in resp["answers"].items():
        print(f"  {k}: P(yes)={a['noul']:.2f} conf={a['confidence']:.2f}")
    print(f"  usage: {resp.get('usage', {}).get('total_tokens')} total tokens")
    print("saved ontology-pilot-v1.json")


if __name__ == "__main__":
    main()
