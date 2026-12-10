"""Decisions API test: screening + gap question map over 8 known papers.

v4 (Dec 10, 2026): two refinements from the v3 agreement scoring
(Dec 10). (1) Method: the API defaulted to "other" on 12 of 30 slice
papers where Ashley named a real method from the same abstract — the
question now says to choose the best-fitting option when the abstract
implies a method, and "other" means another method not listed, not
"cannot be determined". (2) Trust: the API under-called trust on 3
known papers (bastani 0.19, hou 0.11, rafi 0.39 vs Ashley yes) — the
true case now includes reliance on, acceptance of, or learning harm
from trusting AI guidance, even where the paper does not use the word
"trust". Check on the run: the 3 known papers should flip to yes
while slice trust coverage stays low; if slice trust balloons, the
widening was too much. (3) No question change for
attribution/hallucination: the slice_02 under-call (0.47 / 0.27 on
abstracts, yes on full text) is handled as a borderline band in
reporting — P(yes) in [0.3, 0.6] flags "needs full text" — not by
rewording. Relevance unchanged (calibration gap noted, rubric kept).

v3 map preserved in run_decisions_v3.py; v3 results in results-v3.json
and results-slice-v3.json.

Reads test-papers.json (title/doi/abstract), sends one Decisions API call per
paper through the custom.gemini connector helper, saves raw answers to
results.json.

The credential lives in the registered custom.gemini connection and is never
read, printed, or written to disk here. The helper swaps it in.
"""
import json
import os
import subprocess
import sys

HELPER = os.environ.get("DECISIONS_HELPER") or os.path.expanduser(
    "~/workspace/custom-connectors/custom.gemini/bin/decisions.py"
)
MODEL = "gemini-decision-1"

QUESTIONS = {
    # --- screening (yes/no) ---
    "about_genai_learning": {
        "type": "noul",
        "instructions": "Does this paper study generative AI use in learning, teaching, or academic work?",
        "criteria": {
            "true_description": "The paper's focus is how learners, teachers, or researchers use generative AI.",
            "false_description": "AI is incidental, or the paper is about AI technology itself rather than its use by people.",
        },
    },
    "empirical": {
        "type": "noul",
        "instructions": "Does this paper report empirical data collected from human participants or a controlled experiment?",
        "criteria": {
            "true_description": "Reports data from participants, an experiment, a trial, or systematic observation.",
            "false_description": "Theory, review, position, or design-only paper with no new empirical data.",
        },
    },
    "about_lit_review": {
        "type": "noul",
        "instructions": "Does this paper address literature review, academic writing, or research synthesis as a process?",
        "criteria": {
            "true_description": "Literature review, academic writing, or synthesis is a central topic of the paper.",
            "false_description": "Mentioned only in passing, or not at all.",
        },
    },
    # --- classification (choice) ---
    "population": {
        "type": "choice",
        "instructions": "Which population does this paper study?",
        "criteria": {
            "doctoral": "Doctoral students, PhD candidates, or dissertation writers.",
            "undergraduate": "Undergraduate university students.",
            "k12": "School students, high school or younger.",
            "adult_learners": "Adult learners outside formal degree programs.",
            "mixed_or_other": "More than one population, or a population outside these categories.",
            "no_population": "Review, theory, or design paper with no human participants studied.",
            "unclear": "A human population was studied but cannot be determined from the abstract.",
        },
    },
    "method": {
        "type": "choice",
        "instructions": "What is the paper's primary research method? If the abstract implies a method without naming it, choose the best-fitting option.",
        "criteria": {
            "experiment_rct": "Controlled experiment, randomized trial, or A/B comparison.",
            "survey": "Survey or questionnaire as the primary method.",
            "qualitative_interviews": "Interviews, focus groups, or qualitative case study as the primary method.",
            "mixed_methods": "Combines quantitative and qualitative methods.",
            "review_theory": "Literature review, theory paper, or position paper with no new data.",
            "other": "Another method not listed above.",
        },
    },
    # --- relevance (score 0-4, v2: context x mechanism, mutually exclusive) ---
    "relevance": {
        "type": "score",
        "instructions": "How directly does this paper address traceable, hallucination-aware AI-assisted literature review?",
        "criteria": [
            "Not about AI in learning or academic work.",
            "About AI in learning generally, with no connection to academic writing or literature review.",
            "About AI in academic or doctoral writing, but its topic is not trust, fading, attribution, traceability, or hallucination.",
            "About trust, fading, or attribution in AI-assisted work, but not in the context of literature review or academic writing.",
            "Directly about traceability, hallucination, or attribution in AI-assisted literature review or academic writing.",
        ],
    },
    # --- gap candidates (yes/no) ---
    "gap_trust_calibration": {
        "type": "noul",
        "instructions": "Does this paper address trust calibration — whether users trust AI appropriately, over-trust, or under-trust — including reliance on AI guidance?",
        "criteria": {
            "true_description": "Trust calibration, over-trust, under-trust, or appropriate reliance is a central topic — including where the paper studies learners' reliance on, acceptance of, or learning harm from trusting AI guidance, hints, or generated text, even if the paper does not use the word 'trust'.",
            "false_description": "Trust or reliance is mentioned only in passing, or not at all.",
        },
    },
    "gap_fading": {
        "type": "noul",
        "instructions": "Does this paper address fading or scaffolding — support that is withdrawn as the learner becomes independent?",
        "criteria": {
            "true_description": "Fading, scaffolding withdrawal, or transfer after support is removed is a central topic.",
            "false_description": "Scaffolding or support is mentioned only in passing, or not at all.",
        },
    },
    "gap_attribution": {
        "type": "noul",
        "instructions": "Does this paper address attribution accuracy or provenance — tracing a claim back to its source?",
        "criteria": {
            "true_description": "Attribution, citation accuracy, or provenance of claims is a central topic.",
            "false_description": "Attribution or provenance is mentioned only in passing, or not at all.",
        },
    },
    "gap_hallucination_litreview": {
        "type": "noul",
        "instructions": "Does this paper address hallucination in literature review or academic writing?",
        "criteria": {
            "true_description": "AI hallucination, fabricated citations, or false claims in academic writing or literature review is a central topic.",
            "false_description": "Hallucination is mentioned only in passing, or not at all.",
        },
    },
    "gap_ontology_closed": {
        "type": "noul",
        "instructions": "Does this paper test or describe an AI assistant whose behaviour is constrained by an explicit ontology or a formally defined set of permitted tasks?",
        "criteria": {
            "true_description": "The paper tests or describes an assistant whose allowed or forbidden actions, tasks, or outputs are defined and restricted by an explicit ontology, taxonomy, or formal task specification — the ontology constrains what the assistant may do.",
            "false_description": "The ontology only organizes domain knowledge or content (for example folk traditions, concepts, or cultural material) without restricting what the assistant may do, or the assistant is constrained only by prompts, guardrails, hints, or general instructions, or no constrained assistant is described.",
        },
    },
}


def call_decisions(paper_text):
    body = json.dumps(
        {"model": MODEL, "input": paper_text, "questions": QUESTIONS}
    ).encode()
    proc = subprocess.run(
        [sys.executable, HELPER],
        input=body,
        capture_output=True,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[:500])
    return json.loads(proc.stdout.decode("utf-8"))


def main():
    papers_file = os.environ.get("PAPERS_FILE", "test-papers.json")
    results_file = os.environ.get("RESULTS_FILE", "results.json")
    with open(papers_file) as f:
        papers = json.load(f)
    only = sys.argv[1:] or list(papers)
    results = {}
    if os.path.exists(results_file):
        with open(results_file) as f:
            results = json.load(f)
    for key in only:
        p = papers[key]
        text = f"Title: {p['title']}\nAbstract: {p['abstract']}"
        print(f"--- {key} ({len(text)} chars input) ---")
        try:
            resp = call_decisions(text)
        except Exception as e:
            print(f"FAIL {key}: {e}")
            continue
        results[key] = {
            "title": p["title"],
            "doi": p["doi"],
            "answers": resp.get("answers", {}),
            "usage": resp.get("usage", {}),
        }
        a = resp["answers"]
        print(f"  about_genai_learning P(yes)={a['about_genai_learning']['noul']:.2f} conf={a['about_genai_learning']['confidence']:.2f}")
        print(f"  empirical P(yes)={a['empirical']['noul']:.2f} conf={a['empirical']['confidence']:.2f}")
        print(f"  about_lit_review P(yes)={a['about_lit_review']['noul']:.2f} conf={a['about_lit_review']['confidence']:.2f}")
        print(f"  population={a['population']['choice']} conf={a['population']['confidence']:.2f}")
        print(f"  method={a['method']['choice']} conf={a['method']['confidence']:.2f}")
        print(f"  relevance score={a['relevance']['score']:.2f} conf={a['relevance']['confidence']:.2f}")
        for g in ("gap_trust_calibration", "gap_fading", "gap_attribution", "gap_hallucination_litreview", "gap_ontology_closed"):
            print(f"  {g} P(yes)={a[g]['noul']:.2f} conf={a[g]['confidence']:.2f}")
        print(f"  usage: {resp.get('usage', {}).get('total_tokens')} total tokens")
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2)
    print(f"saved {len(results)} results to {results_file}")


if __name__ == "__main__":
    main()
