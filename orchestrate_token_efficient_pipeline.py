"""Token-efficient literature-review pipeline orchestrator (DRAFT, Dec 10, 2026).

Wires the five stages from `token-efficient-pipeline-dec10.md` using only
interfaces verified in `github-repos-pipeline-inventory-dec10.md`:

  1. ingest   - grobid-agent `nanobot-grobid ingest ... --enrich --verify
                 --cache` (needs a GROBID server, $GROBID_URL), falling back
                 to 3Pass `run_pass2.py --doi <doi>` intake.
  2. store    - 3Pass `compile_s3a.py` writes research_corpus.s3a (Tiles
                 10-15). If 3Pass is absent, records are staged as JSONL and
                 the compile step is printed, not faked.
  3. judge    - Decisions API v4 question map, imported from run_decisions.py
                 in this same folder, via the custom.gemini connector helper.
                 Zero output tokens, ever.
  4. escalate - band papers only: P(yes) in [0.3, 0.6] or confidence < 0.6
                 get a metadata re-judge first (metadata pilot showed it
                 resolves band papers like slice_02 without full text);
                 still-band papers go on an escalation queue with the
                 full-text route (OpenAlex PDF URL, or the PMC article page
                 when OpenAlex has no PDF), for full-text / paperlab
                 verification.
  5. account  - every stage logs input/output tokens to token-ledger.jsonl.
                 Decisions API output is always 0. Ingest is deterministic
                 code (0 LLM tokens). A logged count is the API's reported
                 usage (measured) whenever the response carries it; the local
                 tiktoken/~4-chars count is only a fallback and is flagged
                 as estimated when it is the number actually logged.

Rules baked in (from the inventory + 3Pass philosophy):
  - Decisions API outputs enter the corpus as SUGGESTIONS with confidence,
    never as sealed judgments. Sealing needs an explicit human gate:
    `--seal --human "<name>"`, and the sealer's name is recorded.
  - Method/population are judged on the ABSTRACT ONLY. The metadata pilot
    showed metadata helps the gap questions but hurts classification
    (method `other` 11 -> 13, broke two v4 agreements).
  - Nothing is recomputed: a paper already in decisions-suggested.jsonl
    with the same abstract SHA-256 is skipped unless --force.
  - Default mode is --dry-run: it prints the exact commands it would run
    and writes nothing except the plan. Pass --run to actually execute.

Usage:
  python3 orchestrate_token_efficient_pipeline.py --papers-json slice-100.json \\
      --out-dir ./pipeline-out --dry-run
  python3 orchestrate_token_efficient_pipeline.py --papers-json slice-100.json \\
      --out-dir ./pipeline-out --run --limit 5
  python3 orchestrate_token_efficient_pipeline.py --papers-json slice-100.json \\
      --out-dir ./pipeline-out --run --seal --human "Ashley Cribb"

Repo locations are env vars (defaults under ~/github):
  GROBID_AGENT_REPO, THREEPASS_REPO, ARTIFACT_ID_REPO, S3A_REPO, PAPERLAB_REPO
Missing repos are skipped with a warning, not invented.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from run_decisions import HELPER, MODEL, QUESTIONS, call_decisions  # noqa: E402  (v4 map, same folder)


def call_decisions_subset(paper_text, questions):
    """Same Decisions API call as run_decisions.call_decisions, but over a
    subset of questions — so the metadata rung only re-judges the 5 gap
    questions instead of paying for all 11 again."""
    body = json.dumps(
        {"model": MODEL, "input": paper_text, "questions": questions}
    ).encode()
    proc = subprocess.run(
        [sys.executable, HELPER], input=body, capture_output=True, timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[:500])
    return json.loads(proc.stdout.decode("utf-8"))

OPENALEX_HELPER = os.environ.get("OPENALEX_HELPER") or os.path.expanduser(
    "~/workspace/custom-connectors/custom.openalex/bin/openalex.py"
)
GAP_QUESTIONS = (
    "gap_trust_calibration",
    "gap_fading",
    "gap_attribution",
    "gap_hallucination_litreview",
    "gap_ontology_closed",
)
BAND_LOW, BAND_HIGH = 0.3, 0.6
CONFIDENCE_FLOOR = 0.6


def repo_path(env_var, default_name):
    p = os.environ.get(env_var) or os.path.expanduser(f"~/github/{default_name}")
    return p if os.path.isdir(p) else None


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def count_tokens(text):
    """Measured with tiktoken when available, else a flagged estimate."""
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text)), False
    except Exception:
        return max(1, len(text) // 4), True


def run_cmd(cmd, cwd=None, dry_run=False):
    print("  $ " + " ".join(cmd) + (f"   (cwd={cwd})" if cwd else ""))
    if dry_run:
        return 0, "", ""
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=600)
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    if proc.returncode != 0:
        print(f"  !! exit {proc.returncode}: {err[:300]}")
    return proc.returncode, out, err


def log_tokens(ledger_path, stage, key, input_tokens, output_tokens, estimated):
    rec = {
        "stage": stage,
        "paper": key,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated": estimated,
    }
    with open(ledger_path, "a") as f:
        f.write(json.dumps(rec) + "\n")


def reconstruct_abstract(inv):
    if not inv:
        return ""
    words = []
    for w, pos in inv.items():
        for p in pos:
            words.append((p, w))
    return " ".join(w for _, w in sorted(words))


def fetch_openalex_meta(doi, dry_run):
    """DOI lookup via the stored custom.openalex key (free singleton call).
    Returns the raw work record, or None. Never prints the key."""
    if dry_run or not doi or doi.startswith("pubmed:"):
        return None
    proc = subprocess.run(
        [sys.executable, OPENALEX_HELPER, "work", f"doi:{doi}"],
        capture_output=True, timeout=60,
    )
    if proc.returncode != 0:
        return None
    try:
        return json.loads(proc.stdout.decode("utf-8"))
    except Exception:
        return None


def meta_block(m):
    if not m:
        return ""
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
    pdf = next(
        (loc.get("pdf_url") for loc in (m.get("locations") or []) if loc.get("pdf_url")),
        None,
    )
    pdf_source = "openalex-pdf"
    if pdf is None:
        # PMC fallback: OpenAlex often lists a PubMed Central location with
        # no pdf_url, but ids.pmcid gives the PMC article id. NOTE: PMC's
        # /articles/PMC<id>/pdf/ path serves an HTML viewer page, not PDF
        # bytes (verified Dec 10, 2026 — content-type text/html), so the
        # fallback is the article page itself; the escalation step reads
        # full text from it via the browser/HTML route, not a PDF download.
        # Europe PMC's pdf render endpoint returned 403 here, so it is not
        # used. Article page verified 200 for slice_02, PMC10400098.
        pmcid_url = (m.get("ids") or {}).get("pmcid") or ""
        pmc_id = pmcid_url.rstrip("/").rsplit("/", 1)[-1]
        if pmc_id.isdigit():
            pdf = f"https://pmc.ncbi.nlm.nih.gov/articles/PMC{pmc_id}/"
            pdf_source = "pmc-article-page"
    parts = [
        f"Type: {m.get('type') or ''}",
        f"Venue: {venue}",
        f"Year: {m.get('publication_year') or ''}",
        f"Primary topic: {pt}",
        f"Topics: {topics}",
        f"Keywords: {kws}",
        f"Cited by: {m.get('cited_by_count')}",
        f"Open access: {m.get('open_access', {}).get('is_oa')}",
        f"Full text: {pdf or 'none in metadata'}"
        + (f" ({pdf_source})" if pdf else ""),
    ]
    return "\n".join(parts), pdf, pdf_source


def needs_escalation(answers):
    """Band paper: any gap P(yes) in [0.3, 0.6], or any gap confidence < 0.6."""
    for g in GAP_QUESTIONS:
        a = answers.get(g) or {}
        p = a.get("noul")
        conf = a.get("confidence")
        if p is not None and BAND_LOW <= p <= BAND_HIGH:
            return True, g
        if conf is not None and conf < CONFIDENCE_FLOOR:
            return True, g
    return False, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--papers-json", required=True,
                    help="JSON {key: {title, doi, abstract}} e.g. slice-100.json")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--papers-dir", default=None,
                    help="folder of PDFs for grobid-agent ingest (stage 1)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--run", action="store_true",
                    help="execute (default is --dry-run plan only)")
    ap.add_argument("--dry-run", action="store_true",
                    help="plan only (the default); explicit form of not passing --run")
    ap.add_argument("--force", action="store_true",
                    help="re-judge papers already in decisions-suggested.jsonl")
    ap.add_argument("--seal", action="store_true",
                    help="seal suggestions (requires --human; the human gate)")
    ap.add_argument("--human", default=None, help="name of the human sealing")
    args = ap.parse_args()

    dry_run = not args.run
    if args.seal and not args.human:
        ap.error("--seal requires --human \"<name>\" — the human gate seals, never the script")

    os.makedirs(args.out_dir, exist_ok=True)
    suggested_path = os.path.join(args.out_dir, "decisions-suggested.jsonl")
    ledger_path = os.path.join(args.out_dir, "token-ledger.jsonl")
    queue_path = os.path.join(args.out_dir, "escalation-queue.json")

    papers = json.load(open(args.papers_json))
    keys = sorted(papers)[: args.limit] if args.limit else sorted(papers)

    done = {}
    if os.path.exists(suggested_path) and not args.force:
        for line in open(suggested_path):
            try:
                r = json.loads(line)
                done[r["key"]] = r.get("abstract_sha256")
            except Exception:
                continue

    repos = {
        "grobid-agent": repo_path("GROBID_AGENT_REPO", "grobid-agent"),
        "3Pass": repo_path("THREEPASS_REPO", "3Pass"),
        "artifactIdentifier": repo_path("ARTIFACT_ID_REPO", "artifactIdentifier"),
        "s3a-storage": repo_path("S3A_REPO", "s3a-storage"),
        "paperlab": repo_path("PAPERLAB_REPO", "paperlab"),
    }
    for name, path in repos.items():
        print(f"repo {name}: {path or 'NOT FOUND (stage using it will be skipped)'}")
    print(f"mode: {'DRY-RUN (plan only)' if dry_run else 'RUN'} | papers: {len(keys)}")

    # --- Stage 1: ingest (deterministic code, 0 LLM tokens) ---
    if args.papers_dir:
        grobid = repos["grobid-agent"]
        if grobid and os.environ.get("GROBID_URL"):
            out = os.path.join(args.out_dir, "grobid-out")
            run_cmd(
                ["nanobot-grobid", "ingest", args.papers_dir, "--out", out,
                 "--enrich", "--verify", "--cache", os.path.join(out, "cache.db")],
                cwd=grobid, dry_run=dry_run,
            )
        else:
            print("stage 1: grobid-agent skipped (repo missing or GROBID_URL unset); "
                  "3Pass per-DOI intake is the fallback — see per-paper stage below")

    # --- Stages 2-5: per paper ---
    queue, n_judged, n_skipped, n_band = [], 0, 0, 0
    for key in keys:
        p = papers[key]
        abstract = (p.get("abstract") or "").strip()
        if not abstract:
            print(f"{key}: no abstract — skipped (OpenAlex fetch is a separate step; "
                  "see fetch_remaining_abstracts.py)")
            continue
        digest = sha256_text(abstract)
        if done.get(key) == digest:
            print(f"{key}: already judged (same abstract SHA-256) — skipped")
            n_skipped += 1
            continue

        # Stage 2 (store): 3Pass intake by DOI, when the repo is present.
        doi = (p.get("doi") or "").strip()
        if repos["3Pass"] and doi and not dry_run:
            run_cmd([sys.executable, "scripts/run_pass2.py", "--doi", doi],
                    cwd=repos["3Pass"], dry_run=False)

        # Stage 3 (judge): abstract-only full v4 map. Output tokens = 0.
        # Token count includes the question map itself — the API bills the
        # questions as input too (~1,500 tokens for the 11-question map).
        text = f"Title: {p.get('title', '')}\nAbstract: {abstract}"
        n_in, est = count_tokens(text + json.dumps(QUESTIONS))
        if dry_run:
            print(f"{key}: WOULD judge abstract-only (~{n_in} input tokens, 0 output)")
            continue
        try:
            resp = call_decisions(text)
        except Exception as e:
            print(f"{key}: judge FAILED: {e}")
            continue
        usage = resp.get("usage", {}) or {}
        # The API reports total_tokens: that number is measured, so the
        # ledger flag is False even when tiktoken is absent locally. Only
        # the local fallback count is an estimate.
        measured = "total_tokens" in usage
        log_tokens(ledger_path, "judge-abstract-only", key,
                   usage.get("total_tokens", n_in), 0, est and not measured)
        answers = resp.get("answers", {})
        n_judged += 1

        # Stage 4 rung 1 (escalate, metadata only): band/low-confidence gaps.
        escalate, why = needs_escalation(answers)
        fulltext_url = None
        fulltext_source = None
        if escalate:
            n_band += 1
            meta = fetch_openalex_meta(doi, dry_run=False)
            block, fulltext_url, fulltext_source = (
                meta_block(meta) if meta else ("", None, None)
            )
            if block:
                gap_only = {g: QUESTIONS[g] for g in GAP_QUESTIONS}
                body_text = text + "\n\nOpenAlex metadata:\n" + block
                n2, est2 = count_tokens(body_text + json.dumps(gap_only))
                try:
                    resp2 = call_decisions_subset(body_text, gap_only)
                    usage2 = resp2.get("usage", {}) or {}
                    measured2 = "total_tokens" in usage2
                    log_tokens(ledger_path, "judge-metadata-rung", key,
                               usage2.get("total_tokens", n2), 0, est2 and not measured2)
                    # Metadata re-judge replaces ONLY the gap answers (pilot finding:
                    # metadata helps gaps, hurts method/population — those stay abstract-only).
                    for g in GAP_QUESTIONS:
                        if g in (resp2.get("answers") or {}):
                            answers[g] = resp2["answers"][g]
                except Exception as e:
                    print(f"{key}: metadata re-judge FAILED ({e}) — keeping abstract-only gaps")
            escalate, why = needs_escalation(answers)

        # Stage 4 rung 2 (escalate, full text): still band -> queue, do not auto-read.
        record = {
            "key": key, "title": p.get("title"), "doi": doi,
            "abstract_sha256": digest, "answers": answers,
            "usage": usage, "escalated": escalate,
            "escalation_reason": why, "fulltext_url": fulltext_url,
            "fulltext_source": fulltext_source,
            "status": "suggested — NOT sealed (human gate required)",
        }
        with open(suggested_path, "a") as f:
            f.write(json.dumps(record) + "\n")
        if escalate:
            queue.append({"key": key, "title": p.get("title"), "doi": doi,
                          "reason": why, "fulltext_url": fulltext_url,
                          "fulltext_source": fulltext_source,
                          "next": "paperlab check cases/<id> once a case exists, "
                                  "or full-text PDF pilot (run_pdf_pilot.py)"})
            print(f"{key}: BAND ({why}) -> escalation queue"
                  + (f" | full text: {fulltext_url} ({fulltext_source})" if fulltext_url
                     else " | no full-text route in metadata"))

    if queue and not dry_run:
        json.dump(queue, open(queue_path, "w"), indent=2)
        print(f"escalation queue: {len(queue)} papers -> {queue_path}")

    # Stage 2 (store): compile the corpus into S3A once, at the end.
    if repos["3Pass"] and not dry_run:
        run_cmd([sys.executable, "scripts/compile_s3a.py", "--round-trip"],
                cwd=repos["3Pass"], dry_run=False)
    elif repos["3Pass"]:
        print("stage 2 (store, dry-run): WOULD run "
              "`python scripts/compile_s3a.py --round-trip` in 3Pass")

    # Sealing: human gate only, explicit, recorded.
    if args.seal and not dry_run:
        sealed_path = os.path.join(args.out_dir, "decisions-sealed.jsonl")
        n_sealed = 0
        for line in open(suggested_path):
            r = json.loads(line)
            r["sealed_by"] = args.human
            r["status"] = "sealed by human gate"
            with open(sealed_path, "a") as f:
                f.write(json.dumps(r) + "\n")
            n_sealed += 1
        print(f"sealed {n_sealed} suggestion records as {args.human} -> {sealed_path}")

    print(f"done: judged={n_judged} skipped={n_skipped} band={n_band} "
          f"queue={len(queue)} | suggestions -> {suggested_path} | "
          f"token ledger -> {ledger_path}")
    if dry_run:
        print("dry-run only: nothing was judged, fetched, or sealed. Re-run with --run.")


if __name__ == "__main__":
    main()
