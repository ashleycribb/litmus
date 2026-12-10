# GitHub repos → token-efficient literature-review pipeline inventory

Date: Dec 10, 2026. Account: `ashleycribb` (25 repos, public + private, via GitHub MCP).
Method: `search_repositories user:ashleycribb` for metadata; `get_file_contents`
for every repo's README (all 25 found or confirmed absent) and root listing;
`pyproject.toml` / `Makefile` / key docs read for the pipeline-relevant repos.
Read-only — nothing pushed, written, or changed on GitHub.
"Last updated" is GitHub's `updated_at` (proxy for last push).

Pipeline stages (from `token-efficient-pipeline-dec10.md`):
**1 ingest** · **2 store** · **3 judge** (Decisions API) · **4 agent-escalate** ·
**5 token-accounting**. Stages are the design's, not the repos'.

## Master table

| Repo | Lang | Branch | Updated | Stages | Role in one line |
|---|---|---|---|---|---|
| 3Pass | Python | main | 2026-11-25 | 1 ingest, 2 store | Paper → structured corpus record + wiki + S3A scholar pack |
| artifactIdentifier | Python | main | 2026-11-02 | 1 ingest, 2 store, 4 escalate | Artifact classifier + S3A ingest agent, OWL/xAPI human-gate governance |
| grobid-agent | Python | master | 2026-10-27 | 1 ingest, 5 accounting* | PDF → GROBID TEI → citation JSON + Crossref/OpenAlex enrich + verify + cache |
| paperlab | Python | main | 2026-10-30 | 4 escalate | Reproduction lab: existence checks, expected-results verification, run capture |
| s3a-storage | Rust | main | 2026-11-25 | 2 store, 4 escalate, 5 accounting* | S3A engine, CLI, MCP server, scholar pack, harness, ledger metering |
| s3a-wasm-dist | JavaScript | main | 2026-11-25 | 2 store | Prebuilt s3a-wasm-snapshot artifacts (browser store) |
| s3a-reader | Kotlin | main | 2026-10-28 | 2 store | Read-only .s3a verifier/viewer (Android first) |
| s3a-navigator-build | Rust | build/navigator | 2026-11-19 | 2 store | Test-first S3A browser/viewer ("s3a-kite", SPEC v24.4) |
| AI-Scholar | TypeScript | main | 2026-11-03 | 4 escalate | Scholar Explorer web app: search, semantic scoring, 3-pass recording, LRS sync |
| education-ai-dataset | Python | main | 2026-09-02 | — (other) | K-12 AITA teaching-assistant platform + xAPI profile for AI in education |
| s3a-events | Rust | main | 2026-10-30 | — (other) | S3A Events domain pack (ticketing/scheduling), not Scholar |
| harnessrack | TypeScript | main | 2026-11-10 | — (other) | HarnessRack business directory (small-business agent harnesses) |
| Doc-Data-Cleanup | TypeScript | main | 2026-08-18 | — (other) | AI Studio data-cleaning web app for academic data |
| gametime | TypeScript | main | 2026-11-15 | — (other) | Game Time safe-gaming platform (Turning Over a New Leaf) |
| GateHaven | TypeScript | main | 2026-11-20 | — (other) | Gate Haven game (no root README; AI Studio app) |
| portfolio | TypeScript | main | 2026-11-01 | — (other) | AI Studio student-portfolio template |
| portfolio-template | TypeScript | main | 2026-11-01 | — (other) | School student-folio site (no root README) |
| plat-gaming | HTML | main | 2026-11-10 | — (other) | Brakets.gg esports monorepo |
| brakets-tournament-contracts | Solidity | main | 2026-09-13 | — (other) | Brakets tournament smart contracts (Foundry) |
| 3d_designer | TypeScript | main | 2026-09-18 | — (other) | HVAC 3D floorplan engineering platform (UNCW facilities) |
| diabetic-coach | TypeScript | main | 2026-06-18 | — (other) | Single-file diabetic food matchmaker stub |
| HUB-Portal | — | master | 2016-02-11 | — (other) | 2016 university HUB info system (one README only) |
| BBTReportPlayground | — | master | 2017-03-07 | — (other) | 2017 Blackboard Transact SQL reporting playground |
| pics4maps | — | master | 2016-08-21 | — (other) | Pictures for maps (asset repo) |
| UNCW-ParkingMap | — | master | 2016-03-17 | — (other) | 2016 UNCW parking map attempt |

\* Stage 5 is partial: these repos have a metering/caching piece, not per-step
LLM token logging. See Gaps.

## Per-stage mapping summary

- **Stage 1 ingest — covered, 3 tools.** 3Pass (corpus intake + verified PDF),
  grobid-agent (PDF → citation JSON + enrichment), artifactIdentifier
  (workspace scan → suggested class → ingest). All three are callable from a
  script today.
- **Stage 2 store — covered, 1 engine + 3 access paths.** s3a-storage is the
  store (scholar pack Tiles 10–15, ontology Tiles 16–17, vault signing,
  MCP server). s3a-wasm-dist ships the browser snapshot build; s3a-reader
  verifies/views files read-only; s3a-navigator-build is the viewer under
  test-first construction.
- **Stage 3 judge — NO repo.** The Decisions API question map lives in the
  workspace (`~/workspace/user/files/decisions-api-test/run_decisions.py`,
  `run_decisions_v3.py`, probe scripts) behind the `custom.gemini`
  connector. Nothing on GitHub implements or wraps it.
- **Stage 4 agent-escalate — covered in parts.** s3a-harness (in s3a-storage)
  is the agent harness + MCP server; AI-Scholar is the workspace where the
  researcher and agent work (3-pass recording, LRS sync, consent-gated);
  paperlab verifies expected results vs the paper; artifactIdentifier and
  grobid-agent both ship OWL-ontology + xAPI-profile governance artefacts
  that are the template for the ontology-closed agent.
- **Stage 5 token-accounting — partial only.** s3a-ledger (in s3a-storage)
  meters agent actions with daily budget caps (USD estimates, not tokens);
  artifactIdentifier depends on `tiktoken` but does not log token use;
  grobid-agent's SHA-256 cache + manifest reports hit/miss ratio; 3Pass
  keeps disk caches for metadata/HTML/TEI. No repo logs per-step LLM token
  use. The orchestrator will have to count tokens itself.

## Pipeline-relevant repos in detail

### 3Pass — ingest + store (primary corpus builder)

- `github.com/ashleycribb/3Pass` · Python · main · public · updated 2026-11-25.
- What it is: bookkeeping-only literature workflow + research wiki. Philosophy:
  **"Bookkeeping Only, Humans Digest"** — automated judgments, automated
  quality ratings, and candidate gap guessing are *disabled by design*.
  Extracts structured facts into a unified record; the AI only checks
  whether a record exists.
- Source router (`scripts/source_router.py`), 5 paths: arXiv HTML, LaTeX
  source (LaTeXML), publisher JATS XML, verified PDF (Docling + per-block
  check against the PDF text layer, `pdf-verified` or held), GROBID PDF,
  Crossref/OpenAlex metadata-only (polite pool, disk cache).
- Unified record (`scripts/models.py`): metadata, URLs, abstract, sections,
  figures, tables, equations, references; provenance per part; completeness
  `full | pdf-verified | pdf-extracted | metadata-only`.
- S3A output: `scripts/compile_s3a.py` writes `ledger/research_corpus.s3a`
  (Tiles 10–15 via `s3a-pack-scholar`); `scripts/query_engine.py` is the
  tri-modal query engine (RAG / DAG / graph / hybrid). Tile IDs mirrored in
  `scripts/tile_ids.py`.
- CLI (all `python scripts/...`):
  - `run_pass2.py --id SRC-0002 | --doi <doi> | --limit 10` — intake.
  - `wiki_manager.py --lint` — wiki link/provenance lint.
  - `compile_s3a.py [--round-trip]` — S3A export + verification.
  - `query_engine.py --mode rag|dag|graph|hybrid --query ... | --id ... | --theory ...`
  - `verified_pdf/agent_tool.py ingest paper.pdf --out <dir> | blocks <dir> | check-quote <pdf> "<quote>" | rebuild <pdf> <dir> | mcp` (+ `--parallel`).
  - `pytest tests/ -v`.
- Config: `config/corpus_config.yaml` (copy from `.example.yaml`); ledger,
  wiki/papers, `*.s3a` are gitignored local data.
- Deps (`requirements.txt`): pyyaml, pymupdf, markitdown, pytest,
  beautifulsoup4, lxml, requests, pypdfium2, pillow; verified-PDF path needs
  `requirements-verified-pdf.txt` (torch CPU + Docling).
- Pipeline note: the judge stage is a *new* capability relative to 3Pass's
  philosophy. Decisions API outputs must enter as *suggestions* routed to
  the human gate (same pattern as artifactIdentifier), not as automated
  judgments written into the corpus.

### artifactIdentifier — ingest + store + escalate (classifier with human gate)

- `github.com/ashleycribb/artifactIdentifier` · Python · main · public ·
  updated 2026-11-02.
- What it is: autonomous research-artifact classifier + S3A ingestion agent.
  Classifies papers, drafts, notes, posters, decks, `.tar.gz` bundles into
  S3A Capsule/Compound Tiles. Extracts DOIs, arXiv IDs, Dublin Core,
  Highwire Press meta tags; binds child figures to parent manuscripts.
- Governance is the point: **the agent suggests, the human decides.**
  Classifier writes `classification.suggested_class` + `confidence`; final
  only after a human confirms/overrides. Dual-plane governance: OWL 2 DL
  "Job Duties" (`ontology/s3a_agent_governance.owl`) + xAPI "Job Manual"
  (`schemas/xapi_agent_profile.json`, verbs: scanned, extracted, suggested,
  confirmed, classified, flagged_needs_review, overrode, verified, ingested;
  agent may only record `suggested`). Audit log `.s3a/audit_log.jsonl`.
- Tiles 10–15 mirrored in `src/s3a/tile_ids.py`; agent pack
  `agents/scholar_classifier.toml` models on
  `s3a-storage/agents/scholar_reviewer.toml`.
- CLI (`s3a-agent`, console script `src.cli:main`, `pip install -e .`):
  - `s3a-agent scan /path/to/vault --author "<name>" [--allow-remote-llm]` —
    recursive scan, SHA-256 fingerprints, manifests
    `.s3a/metadata/<sha256>.json`. `--allow-remote-llm` enables the
    privacy-gated LLM fallback for ambiguous files.
  - `s3a-agent confirm <sha256> --user "<name>" --notes "..."` (human).
  - `s3a-agent status` — suggestions awaiting human, counts, integrity.
  - `s3a-agent override <sha256> <class> --user ... --notes ...` (human).
  - `s3a-agent verify` — schema + on-disk integrity.
  - `s3a-agent ingest --out research_vault.s3a --fresh` — Stage 1 NDJSON
    staging (`scholar_ingest_v1`) + Stage 2 native S3A ingest. Needs a
    local s3a-storage checkout (`S3A_REPO` env or `.s3a/config.json`
    `s3a_repo_path`); without it the commit is simulated.
  - `pytest tests/ -v --cov=src`.
- Deps: pypdf, python-docx, python-pptx, bs4, pydantic, pyyaml, rdflib,
  jsonschema, **`tiktoken`**, click, requests; optional `llm` extra
  (`openai>=1.12.0`).
- Pipeline note: the most complete governance template in the account, and
  the only ingest tool whose human gate is already implemented. Its
  `tiktoken` dependency is a ready-made token counter for stage 5 — but
  nothing in the repo logs token use today.

### grobid-agent — ingest (+ accounting pattern)

- `github.com/ashleycribb/grobid-agent` · Python · master · **private** ·
  updated 2026-10-27.
- What it is: PDF → GROBID TEI → normalized citation JSON (CSL-JSON-inspired
  + provenance), packaged for RunPod Flash. Every reference carries
  provenance (`tei_xpath`, `raw_tei_snippet`, parser version) so a
  downstream validator can re-derive any field.
- CLI (`nanobot-grobid`, console script `grobid_pipeline.service:cli`,
  `pip install -e .` / `make install`):
  - `nanobot-grobid ingest ./papers --out ./out [--enrich] [--verify] [--cache ./out/cache.db] [--confidence-threshold 0.5]` —
    writes `papers/<id>.json`, `papers_jsonld/<id>.jsonld`, `corpus.db` /
    `corpus.jsonl` / `summary.csv`, `statements.jsonl` (xAPI 1.0.3),
    `coverage_report.{md,json}`, `corpus_profile.json`, `manifest.json`.
  - `nanobot-grobid query ./out --table citations --where "title LIKE '%...%'"`
  - `nanobot-grobid profile ./out` — recompute CorpusProfile.
  - `nanobot-grobid mcp` — MCP server for nanobot.
  - `make test | run-tests | serve | docker-up` (`serve` = uvicorn
    `:8000`, needs GROBID at `$GROBID_URL`).
- FastAPI service (`src/grobid_pipeline/service.py`): `GET /health`,
  `POST /parse` (multipart PDF → ParsedPaper), `POST /parse/batch`,
  `POST /parse/tei` (offline).
- Enrichment (`enrich.py`): Crossref then OpenAlex lookup when confidence
  is low or DOI is missing; only empty fields filled; recorded as
  `EnrichmentRecord` + `xapi:enriched`. Verify (`verify.py`) re-derives
  title/year/DOI/venue/first-author from the TEI snippet.
- Cache: SHA-256 ParsedPaper cache (SQLite); identical PDF bytes never
  round-trip GROBID again; manifest reports hit/miss/ratio. This cache is
  the token-saving pattern in miniature — compute once, reuse.
- Skill artefacts (`skills/academic-parsing-assistant/`): OWL ontology
  (`ontology/apa.ttl`, reuses PROV-O/FaBiO/CiTO/BIBO/FOAF), xAPI profile
  (`xapi/profile.jsonld`, verbs parsed/extracted/verified/flagged/ingested),
  `SKILL.md` binding them. Profile IRI
  `https://ashecribb.dev/xapi/academic-parsing-assistant/v1`.
- Needs a GROBID server (separate container; `deploy/` has Docker +
  docker-compose + RunPod Flash guide). Not zero-dependency: GROBID is a
  Java service the pipeline must have running.
- Pipeline note: the single most script-ready ingest tool — one command
  parses a folder of PDFs with provenance, enrichment, verification, and a
  cache. Its per-citation Crossref/OpenAlex enrichment is the closest
  in-repo precedent for the pipeline's metadata-fetch step.

### paperlab — escalate (verification, not ingest)

- `github.com/ashleycribb/paperlab` · Python · main · public · updated
  2026-10-30.
- What it is: a virtual lab for *reproducing* research papers, built to feed
  the S3A Scholar pack. For a selected paper it works out the environment,
  a numbered run guide, every expected result (number/table/figure + page),
  and automated existence checks. Students learn by running the experiment;
  professors get records of what was run and how it compares.
- Hard rules enforced in code: the AI only checks whether things exist;
  people make judgments (`paperlab.rules.guard_output` blocks output
  claiming a paper "reproduces" / "is correct" / "is valid"); every item is
  stated-in-paper (quoted, page) or inferred (needs human confirmation);
  open-access papers only; the only verdict field requires a human signature.
- CLI (`paperlab`, console script `paperlab.cli:main`, `pip install -e .`):
  - `paperlab init cases/my-paper` — scaffold a case.
  - `paperlab fetch-pdf cases/<id> --extract`
  - `paperlab check cases/<id>` — existence checks → `existence_checks.json`.
  - `paperlab verify cases/<id>` — expected results vs paper (presence +
    pairing).
  - `paperlab diff cases/<id> my_run.json` — compare a student run →
    `run_record.json` (verdict UNSET).
  - `paperlab records cases/<id>` — versioned, signable record objects.
  - `paperlab capture cases/<id> --hash-dir <data> --results-file <f> -- <cmd>`
    — wraps commands, records exact commands/exit codes/times, full logs
    (SHA-256 hashed), real environment (OS/CPU/RAM/GPU/Python/pip freeze/git
    HEAD), dataset SHA-256 pins; redacts credential patterns; never judges.
- Records (`paperlab.records`): aligned with S3A Scholar primitives
  (`quote_sha256` + `passage_page`, dual-trace provenance, Ed25519 signing,
  Merkle-sealed history). **S3A pack integration is still a roadmap item**
  ("write records into a live S3A archive" unchecked); today PaperLab
  writes case files, not `.s3a` archives.
- Bundled case: `cases/arxiv-1703.05175` (Prototypical Networks), 79/79
  results presence- and pairing-verified, 27 existence checks.
- Pipeline note: escalation-stage verification, not ingest. When the agent
  escalates a band paper, PaperLab's `check`/`verify` are the tools that
  confirm whether a claimed result actually exists in the paper — the
  evidence behind a decision. Use it read-only from the pipeline until its
  S3A integration lands.

### s3a-storage — store (+ escalate harness, + accounting crate)

- `github.com/ashleycribb/s3a-storage` · Rust · main · public · updated
  2026-11-25 · 7 open issues.
- What it is: the S3A engine — Hyper-Tile columnar storage, dual-slot A/B
  atomic commits, SIMD Bloom pruning, Merkle provenance, crash resilience.
  Workspace crates include `s3a-core`, `s3a-engine`, `s3a-cli`, `s3a-harness`
  (research-agent harness + MCP server), `s3a-pack-scholar` (Tiles 10–15),
  `s3a-pack-ontology` (Tiles 16–17), `s3a-lrs-server` (xAPI 1.0.3),
  `s3a-wasm-snapshot`, `s3a-ledger` (**usage metering and daily budget caps
  for agent actions** — USD estimates, no payments), `s3a-vault`
  (Ed25519 identity, delegation grants, gate addressing), `s3a-vcs`,
  `s3a-trace`, `s3a-flat` (transport form), plus domain packs (wearable,
  robotics, GIS, spatial, DA, TO, CAN).
- CLI (`s3a`, via `cargo run -p s3a-cli -- <cmd>` or installed binary):
  - `serve-tcp 127.0.0.1:9333` — daemon; `shell` — interactive S3A-QL
    (`FETCH`/`SIFT`/`INSERT`/`DELETE`/`COMPACT`/`FUSE`); `remote-query
    "<S3A-QL>" <addr>`.
  - `mcp-server <archive.s3a>` — MCP server, **read-only by default**;
    `--allow-writes` exposes insert/delete/compact/export. Tools:
    `s3a_query`, `s3a_fetch_coordinate`, `s3a_inspect_archive`,
    `s3a_search_library`, `s3a_get_synthesis_matrix`, `s3a_intake_srs`
    (read); write tools only with the flag. `mcp-client <archive.s3a>`
    for protocol checks.
  - `benchmark`, `benchmark-lrs`, `stream-ingest`, `benchmark-wearable`,
    `benchmark-robotics`, `benchmark-gis`, `benchmark-da`, `benchmark-bvh`.
  - Ops (per `docs/ops.md`): `inspect`, `verify`, `status`, `doctor`,
    `recover`, `compact`, `fuse`, `addon`, `snapshot` (machine-readable
    `--json`). Pack/extract, keygen, seal, and verify verbs used by the
    weekly-backup prompts live in the CLI; confirm exact flags against
    `crates/s3a-cli` before scripting them.
- Key docs: `docs/scholar-ingest.md` (literature corpora → Scholar
  Hyper-Tiles), `docs/vocab/scholar-xapi-profile.jsonld` + `scholar.ttl`
  (PROV-O xAPI profile / OWL ontology), `docs/s3a-ql-v1.md`,
  `docs/pack-contract.md`, `docs/sync.md`.
- Pipeline note: the store everything lands in, and the harness the agent
  runs under. Two stage-5 hooks already exist: `s3a-ledger` metering
  (interface unclear from docs — no crate README found at
  `crates/s3a-ledger/README.md`; check `crates/s3a-ledger/src`) and the
  MCP server's read-only default (the escalation agent gets read access,
  writes only through the human gate). The vault-key signing
  (`seal --key`, `verify --json`) is the seal mechanism for decision
  records.

### s3a-wasm-dist — store (distribution)

- `github.com/ashleycribb/s3a-wasm-dist` · JavaScript · main · public ·
  updated 2026-11-25.
- Build output only: prebuilt `wasm-pack --target web --release` artifacts
  of `s3a-wasm-snapshot` from s3a-storage. Versioned folders `vX.Y.Z/` (pin
  to a tag) + `latest/`. Each build passed a Node smoke test (new_session,
  record_human, record_ai, export_bytes, from_bytes round-trip,
  export_delta). CDN via jsDelivr.
- Pipeline note: this is how the browser workspace gets the store. The
  pipeline script uses it by URL, not by code; no interface to verify
  beyond the pinned version.

### s3a-reader — store (verify/view)

- `github.com/ashleycribb/s3a-reader` · Kotlin (Rust core) · main ·
  **private** · updated 2026-10-28.
- Read-only, platform-neutral `.s3a` reader. Core opens files from bytes;
  lists tiles, reads tiles with CRC results; `verify(pinned_keys)` returns
  `Unverified | Verified | SelfSigned | Unsigned | Quarantined`; vault view
  (identities, gate addresses, grants, transfers). Android app shell
  (Kotlin/Compose, minSdk 26) with a deck-plan map UI. Engine pinned to
  s3a-storage commit `ff89564c`.
- Interface: Rust core (`crates/s3a-reader-core`, UniFFI bindings,
  `scripts/gen-kotlin.sh`, `scripts/build-android.sh`); Kotlin sketch:
  `S3aFile.fromBytes(bytes)`, `verify(pinnedKeys)`, `listTiles()`,
  `listVaultGrants()`. `cargo test --workspace`.
- Pipeline note: verification tooling for the store, not part of the ingest
  path. Useful for spot-checking sealed decision records (phone/field).

### s3a-navigator-build — store (viewer, in construction)

- `github.com/ashleycribb/s3a-navigator-build` · Rust · branch
  `build/navigator` · public · updated 2026-11-19.
- Test-first build of Navigator ("s3a-kite": S3A browser pack and viewer),
  SPEC v24.4 (542 KB spec file). No root README — interface unclear from
  README; files to check: `SPEC.md`, `BUILD-PLAN.md`, `Cargo.toml`,
  `crates/`. Known from workspace records: steps 8b–11 done, step 12
  (Markdown tables/images) pending; live-lab LRS verification blocked
  (local mock only).
- Pipeline note: the human-facing viewer for the stored corpus. Not a
  pipeline input; relevant when the researcher inspects escalated papers.

### AI-Scholar — escalate (workspace)

- `github.com/ashleycribb/AI-Scholar` · TypeScript · main · public ·
  updated 2026-11-03.
- Google Scholar AI Assistant (AI Studio app). Semantic search scoring
  (BM25+ keyword, then local `BAAI/bge-small-en-v1.5` embeddings + cosine;
  HyDE expansion off by default), Gemini via server-side proxy
  (`server.ts`, `POST /api/gemini/generate|embed|embed-batch`, rate limits
  + budgets), three-pass reading recording (consent-gated; selecting a paper
  marks pass 1), xAPI LRS sync (`/xapi/*`, service-token auth), email
  magic-link sign-in, researcher/committee/participant roles, MCP bridge
  (Local Nanobot / vault, researcher/admin only).
- Run: `npm install`, set `GEMINI_API_KEY` in `.env.local`, `npm run dev`.
  Tests: `npm test` (bun).
- Pipeline note: this is the workspace where the researcher works and where
  the escalation agent would operate — the three-pass recording and LRS sync
  are the human-side trace. It is a UI + search app, not a batch pipeline
  tool; the pipeline script would feed it records, not call it as a CLI.

## "Other" repos (grouped, one line each)

- **education-ai-dataset** (Python, 2026-09-02): K-12 AITA teaching-assistant
  platform (FastAPI + Streamlit + MCP SDKs + fine-tuning) plus a formal
  xAPI Profile for AI in education. Not lit-review, but its xAPI-profile
  work is the closest precedent for the ontology/xAPI construction the
  pipeline needs.
- **s3a-events** (Rust, 2026-10-30, private): S3A Events domain pack
  (ticketing/scheduling, signed event records, leases, exception book).
  S3A ecosystem, not Scholar.
- **harnessrack** (TypeScript, 2026-11-10, private): HarnessRack business
  directory (Next.js + Postgres + Resend). Business product, not pipeline.
- **Doc-Data-Cleanup** (TypeScript, 2026-08-18): AI Studio data-cleaning
  web app for academic data. Adjacent tooling; not part of the ingest path.
- **gametime** (TypeScript, 2026-11-15, private): Game Time safe-gaming
  platform for families. Business/game.
- **GateHaven** (TypeScript, 2026-11-20): Gate Haven game. No root README.
- **portfolio / portfolio-template** (TypeScript, 2026-11-01): AI Studio
  student-portfolio apps (comp-exam portfolio). `portfolio-template` has no
  root README.
- **plat-gaming** (HTML, 2026-11-10, private): Brakets.gg esports monorepo
  (Turborepo + pnpm + Cloudflare Workers).
- **brakets-tournament-contracts** (Solidity, 2026-09-13, private): Brakets
  tournament smart contracts (Foundry; `forge install`, `forge test`).
- **3d_designer** (TypeScript, 2026-09-18): HVAC 3D floorplan engineering
  platform (PyMuPDF + Pillow PDF pipeline, human-in-the-loop calibration).
- **diabetic-coach** (TypeScript, 2026-06-18): single-file diabetic food
  matchmaker stub (`.tsx` only).
- **HUB-Portal** (2016-02-11, master): university HUB info system, one
  README line. Old.
- **BBTReportPlayground** (2017-03-07, master): Blackboard Transact SQL
  reporting playground (GitHub Pages stub). Old.
- **pics4maps** (2016-08-21, master): pictures for maps. Asset repo.
- **UNCW-ParkingMap** (2016-03-17, master): UNCW parking map attempt.
  One README line. Old.

## Gaps (stages with no repo covering them)

1. **Stage 3 judge — nothing on GitHub.** The Decisions API question map
   (v4 gaps + probe questions + evaluation criteria) lives only in the
   workspace: `~/workspace/user/files/decisions-api-test/run_decisions.py`
   and siblings, behind the `custom.gemini` connector
   (`~/workspace/custom-connectors/custom.gemini/bin/decisions.py`). It
   needs a home — a new repo, or a scripts folder in 3Pass or s3a-storage —
   before the pipeline script can call it as a stable component.
2. **Stage 5 token-accounting — no per-step token logging anywhere.**
   Closest pieces: `s3a-ledger` (agent-action metering, USD estimates,
   daily caps — interface unverified, no crate README); artifactIdentifier's
   `tiktoken` dependency (counts tokens, never logs them); grobid-agent's
   cache manifest (hit/miss ratio, the reuse pattern). The orchestrator must
   count tokens itself (e.g. via `tiktoken`) and write counts into the Tile
   11 trace.
3. **The orchestrator script itself — does not exist.** No repo wires
   ingest → store → judge → escalate → account. That is the build this
   inventory enables.
4. **OpenAlex metadata fetch — workspace-only.** The pipeline's metadata
   step (abstract recovery + PDF route) lives in the `custom.openalex`
   connector + workspace fetch scripts. In-repo precedent: grobid-agent's
   `enrich.py` (Crossref then OpenAlex per citation).
5. **Full-text PDF route — scattered.** paperlab `fetch-pdf`, AI-Scholar's
   PDF handling, grobid-agent's GROBID service. No single "give me the PDF
   for this DOI" helper; grobid-agent additionally needs a GROBID server
   running (Java, separate container).

## Most directly usable by the pipeline script (top 5)

1. **grobid-agent** — `nanobot-grobid ingest ./papers --out ./out
   --enrich --verify --cache` is the single most script-ready call: one
   command parses a folder of PDFs into provenance-carrying citation JSON
   with enrichment, verification, xAPI statements, and a SHA-256 cache.
   Needs a GROBID server running.
2. **3Pass** — `run_pass2.py --doi <doi>` (intake) + `compile_s3a.py`
   (writes `research_corpus.s3a`, Tiles 10–15) + `query_engine.py`. The
   corpus builder; the only tool that already writes Scholar-pack S3A.
3. **artifactIdentifier** — `s3a-agent scan/confirm/override/verify/ingest`.
   The only ingest tool with the human gate already implemented, and the
   governance template (OWL + xAPI) the ontology-closed agent should copy.
4. **s3a-storage** — the store itself (`s3a` CLI, MCP server read-only by
   default, scholar pack, vault signing) plus `s3a-ledger` metering. Every
   stage writes here.
5. **paperlab** — `check` / `verify` / `diff` / `records` for
   escalation-stage evidence: confirms whether a claimed result actually
   exists in the paper. S3A integration is still roadmap, so use it
   read-only from the pipeline for now.

## Notes for the script author

- Respect 3Pass's "bookkeeping only" rule: Decisions API outputs enter the
  corpus as *suggestions* with confidence, sealed only after the human gate
  — the same pattern artifactIdentifier already implements.
- The escalation rule (band papers only reach the agent) is what makes the
  token math work; every tool above already emits the confidence/score the
  router needs (Decisions API confidence, artifactIdentifier `confidence`,
  grobid-agent per-citation `confidence`).
- Private repos in the list: gametime, s3a-events, brakets-tournament-contracts,
  s3a-reader, harnessrack, plat-gaming, grobid-agent. The pipeline's core
  (3Pass, artifactIdentifier, paperlab, s3a-storage) is all public.
- Repos with no root README: portfolio-template, GateHaven (root README
  fetch fails; both are AI Studio apps per their trees). s3a-navigator-build
  has no root README either (SPEC.md is the doc).
- Scratch files from this inventory (fetch scripts + raw READMEs/trees):
  `~/workspace/.scratch/gh/` — delete after the inventory is accepted.
