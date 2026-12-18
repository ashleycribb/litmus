"""Judged-paper registry: the ledger that makes judging pay once.

Once a paper has been judged, its decision record lives here. When the
same paper comes up again — in another Scholar Explorer query, another
pipeline run — the stored record attaches to the result and no new
tokens are spent. Only new papers, and only changed questions, cost
anything.

Three rules do the work:

  Identity first. A lookup resolves who the paper is before it trusts
  any stored scores: normalized DOI, then PMID, then abstract SHA-256,
  then normalized title. The motivating case is a paper that arrived
  once under a DOI and once under ``pubmed:<id>`` — it must resolve to
  one record, not be judged twice. If different identifiers point at
  different records, that is a conflict: flagged, never silently merged.

  Sealed is authority. Only records sealed through the human gate are
  reused as authority. Suggestions come back visible but flagged
  ``authority=False``. A record earns its place by passing the gate;
  nothing secondhand becomes authority without that check. Re-judging
  a sealed record demotes it back to a suggestion — the new answers
  have not passed the gate.

  Staleness is per question. Each question is hashed over its id, type,
  instructions, and criteria. When the question map changes, only the
  changed or added questions are re-judged; unchanged answers are kept,
  removed questions are dropped with a note. No manual version string
  to forget to bump.

Storage is a small interface (``load`` / ``append``) with a JSONL
implementation: one snapshot per line, append-only, last snapshot per
record wins on load. That keeps the history auditable and lets an S3A
Tile 12 store replace the file later without touching callers. The
registry is per-vault by construction — one file, one researcher's
corpus.

Scores are exposed as stored. There is no ranking policy here: how a
query orders results by relevance or filters by gap flags is the
caller's decision, not the ledger's.

Stdlib only. No corpus data lives in this module; records arrive from
callers.
"""

import copy
import hashlib
import json
import os
import re
import unicodedata

# Identity resolution order: strongest identifier first.
IDENTITY_ORDER = ("doi", "pmid", "abstract_sha256", "normalized_title")

SUGGESTED_STATUS = "suggested — NOT sealed (human gate required)"
SEALED_STATUS = "sealed by human gate"


class RegistryConflict(Exception):
    """Different identifiers resolve to different registry records.

    Raised instead of silently merging. A human (or a caller with a
    policy) decides which record is the paper.
    """

    def __init__(self, message, records=None, matched_by=None):
        super().__init__(message)
        self.records = records or []
        self.matched_by = matched_by or {}


# ---------------------------------------------------------------------------
# Fingerprints and normalization
# ---------------------------------------------------------------------------

def normalize_doi(value):
    """Canonical DOI: lowercase, no resolver prefix, no trailing clutter."""
    if not value:
        return None
    doi = str(value).strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/",
                   "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
            break
    doi = doi.strip().strip("<>").rstrip(".,;")
    return doi or None


def _pmid_from_string(value):
    """Extract a PMID from 'pubmed:123', 'PMID: 123', or a PubMed URL."""
    if not value:
        return None
    text = str(value).strip()
    m = re.search(r"pubmed[:/]\s*(\d+)", text, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", text, re.IGNORECASE)
    if m:
        return m.group(1)
    m = re.search(r"\bpmid[:\s]+(\d+)", text, re.IGNORECASE)
    if m:
        return m.group(1)
    return None


def extract_pmid(paper):
    """PMID from any of the places records keep it, or None."""
    if not paper:
        return None
    for field in ("pmid", "pubmed_id", "pubmed"):
        value = paper.get(field)
        if value is not None and str(value).strip().isdigit():
            return str(value).strip()
        found = _pmid_from_string(value)
        if found:
            return found
    # OpenAlex-style ids dict, and generic identifiers dict/list.
    for container in (paper.get("ids"), paper.get("identifiers")):
        if isinstance(container, dict):
            for key in ("pmid", "pubmed", "pubmed_id"):
                value = container.get(key)
                if value is not None and str(value).strip().isdigit():
                    return str(value).strip()
                found = _pmid_from_string(value)
                if found:
                    return found
            for value in container.values():
                found = _pmid_from_string(value)
                if found:
                    return found
        elif isinstance(container, (list, tuple)):
            for item in container:
                if isinstance(item, dict):
                    found = extract_pmid(item)
                else:
                    found = _pmid_from_string(item)
                if found:
                    return found
    # The key/doi/id fields themselves sometimes carry 'pubmed:<id>'.
    for field in ("key", "doi", "id"):
        found = _pmid_from_string(paper.get(field))
        if found:
            return found
    return None


def _extract_doi(paper):
    doi = normalize_doi(paper.get("doi"))
    if doi and not doi.startswith("pubmed:"):
        return doi
    for container in (paper.get("ids"), paper.get("identifiers")):
        if isinstance(container, dict):
            doi = normalize_doi(container.get("doi"))
            if doi:
                return doi
        elif isinstance(container, (list, tuple)):
            for item in container:
                if isinstance(item, dict):
                    doi = normalize_doi(item.get("doi"))
                    if doi:
                        return doi
                elif isinstance(item, str) and item.strip().lower().startswith("10."):
                    return normalize_doi(item)
    return None


def normalize_title(title):
    """Lowercase, accent-folded, punctuation collapsed to single spaces."""
    if not title:
        return None
    text = unicodedata.normalize("NFKD", str(title))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def abstract_sha256(abstract):
    """SHA-256 of the stripped abstract — the pipeline's fingerprint."""
    if abstract is None:
        return None
    text = str(abstract).strip()
    if not text:
        return None
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fingerprint(paper):
    """All identity signals a paper/record carries, normalized.

    Works on candidate papers (title/doi/abstract) and on stored
    records (which may carry abstract_sha256 instead of the abstract,
    and a nested identifiers dict from a previous register).
    """
    paper = paper or {}
    stored = paper.get("identifiers") or {}
    digest = abstract_sha256(paper.get("abstract"))
    if digest is None:
        digest = paper.get("abstract_sha256") or stored.get("abstract_sha256")
    return {
        "doi": _extract_doi(paper) or stored.get("doi"),
        "pmid": extract_pmid(paper) or stored.get("pmid"),
        "abstract_sha256": digest,
        "normalized_title": normalize_title(paper.get("title"))
        or stored.get("normalized_title"),
    }


# ---------------------------------------------------------------------------
# Question-map versioning: per-question content hash
# ---------------------------------------------------------------------------

def question_hash(question_id, question):
    """Hash over (id, type, instructions, criteria).

    Criteria dicts are key-sorted (option order in a dict is not
    meaning); criteria lists keep their order (a score legend's order
    IS meaning).
    """
    canonical = {
        "id": question_id,
        "type": (question or {}).get("type"),
        "instructions": (question or {}).get("instructions"),
        "criteria": (question or {}).get("criteria"),
    }
    blob = json.dumps(canonical, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def question_hashes(questions):
    return {qid: question_hash(qid, q) for qid, q in (questions or {}).items()}


def question_map_fingerprint(questions):
    """One hash for the whole map, derived from the per-question hashes."""
    hashes = question_hashes(questions)
    blob = json.dumps(hashes, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def staleness(record, questions):
    """Which questions need re-judging for this record under this map.

    Returns changed / added / removed / unchanged question id lists.
    A record with no stored question map (legacy import without one)
    is stale on every question: unknown provenance is not freshness.
    """
    current = question_hashes(questions)
    stored = ((record or {}).get("question_map") or {}).get("questions")
    if stored is None:
        return {
            "stale": bool(current),
            "changed": [],
            "added": sorted(current),
            "removed": [],
            "unchanged": [],
            "unknown_map": True,
        }
    changed = sorted(q for q in current
                     if q in stored and stored[q] != current[q])
    added = sorted(q for q in current if q not in stored)
    removed = sorted(q for q in stored if q not in current)
    unchanged = sorted(q for q in current
                       if q in stored and stored[q] == current[q])
    return {
        "stale": bool(changed or added or removed),
        "changed": changed,
        "added": added,
        "removed": removed,
        "unchanged": unchanged,
        "unknown_map": False,
    }


# ---------------------------------------------------------------------------
# Storage interface + JSONL implementation
# ---------------------------------------------------------------------------

class JsonlStore:
    """Append-only JSONL snapshots; last snapshot per record wins.

    The interface is two methods — load() and append(record) — so an
    S3A Tile 12 store can stand in later. Append-only means sealing,
    re-judging, and demotion are all visible in the file's history,
    never edits in place.
    """

    def __init__(self, path="registry.jsonl"):
        self.path = path

    def load(self):
        records, order = {}, []
        if not self.path or not os.path.exists(self.path):
            return []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                rid = record.get("registry_id")
                if rid is None:
                    continue
                if rid not in records:
                    order.append(rid)
                records[rid] = record
        return [records[rid] for rid in order]

    def append(self, record):
        if not self.path:
            return
        directory = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(directory, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


class MemoryStore:
    """Same interface, no file. For tests and dry runs."""

    def __init__(self, records=None):
        self._snapshots = [copy.deepcopy(r) for r in (records or [])]

    def load(self):
        records, order = {}, []
        for record in self._snapshots:
            rid = record.get("registry_id")
            if rid is None:
                continue
            if rid not in records:
                order.append(rid)
            records[rid] = copy.deepcopy(record)
        return [records[rid] for rid in order]

    def append(self, record):
        self._snapshots.append(copy.deepcopy(record))


def _is_sealed(record):
    if record.get("sealed") is True:
        return True
    # Legacy sealed records predate the boolean: sealed_by + status say it.
    return bool(record.get("sealed_by")) and "sealed" in str(
        record.get("status", "")).lower()


def review_revision(record):
    """Content ID for the evidence and answers a human actually reviews."""
    payload = {key: record.get(key) for key in (
        "registry_id", "title", "abstract_sha256", "question_map", "answers",
        "fulltext_url", "fulltext_source",
    )}
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _with_authority(record):
    """A copy of the record with the computed authority flag attached."""
    if record is None:
        return None
    out = copy.deepcopy(record)
    out["sealed"] = _is_sealed(record)
    out["authority"] = out["sealed"]
    out["review_revision"] = review_revision(out)
    return out


# ---------------------------------------------------------------------------
# The registry
# ---------------------------------------------------------------------------

class Registry:
    """Judged-paper ledger over a storage interface.

    ``store`` is a path (JSONL file), a store object with load/append,
    or None for in-memory. ``questions`` is the current question map,
    used for staleness checks; per-call maps override it.
    ``persist=False`` reads but never writes (dry runs).
    """

    def __init__(self, store=None, questions=None, persist=True):
        if store is None:
            store = MemoryStore()
        elif isinstance(store, (str, os.PathLike)):
            store = JsonlStore(str(store))
        self.store = store
        self.questions = questions
        self.persist = persist
        self._records = self.store.load()

    # -- basics ---------------------------------------------------------

    def __len__(self):
        return len(self._records)

    @property
    def records(self):
        return [_with_authority(r) for r in self._records]

    def _save(self, record):
        for i, existing in enumerate(self._records):
            if existing.get("registry_id") == record.get("registry_id"):
                self._records[i] = copy.deepcopy(record)
                break
        else:
            self._records.append(copy.deepcopy(record))
        if self.persist:
            self.store.append(record)
        return _with_authority(record)

    # -- identity + lookup ----------------------------------------------

    def _matches(self, ident):
        """{identifier_type: [records]} for every signal that matches."""
        found = {}
        for kind in IDENTITY_ORDER:
            value = ident.get(kind)
            if not value:
                continue
            hits = [r for r in self._records
                    if fingerprint(r).get(kind) == value]
            if hits:
                found[kind] = hits
        return found

    def lookup(self, paper, questions=None):
        """Resolve identity, then report hit / miss / conflict.

        Returns a dict: status, record (with authority flag) or None,
        authority, matched_by (strongest identifier that matched),
        matched_identifiers, conflicts (records, when status is
        'conflict'), and staleness when a question map is known.
        """
        ident = fingerprint(paper)
        found = self._matches(ident)
        distinct = {}
        for hits in found.values():
            for record in hits:
                distinct[record["registry_id"]] = record
        result = {
            "status": "miss",
            "record": None,
            "authority": False,
            "matched_by": None,
            "matched_identifiers": sorted(found),
            "conflicts": [],
            "identifiers": ident,
            "stale": None,
            "abstract_changed": False,
        }
        if len(distinct) > 1:
            result["status"] = "conflict"
            result["conflicts"] = [_with_authority(r)
                                    for r in distinct.values()]
            return result
        if len(distinct) == 1:
            record = next(iter(distinct.values()))
            result["status"] = "hit"
            result["record"] = _with_authority(record)
            result["authority"] = result["record"]["authority"]
            result["matched_by"] = next(
                kind for kind in IDENTITY_ORDER if kind in found)
            qmap = questions if questions is not None else self.questions
            if qmap is not None:
                result["stale"] = staleness(record, qmap)
            # Same paper, different abstract text: stored answers were
            # judged on other words. Identity holds, freshness does not.
            stored_digest = fingerprint(record).get("abstract_sha256")
            result["abstract_changed"] = bool(
                ident.get("abstract_sha256") and stored_digest
                and ident["abstract_sha256"] != stored_digest)
        return result

    def query(self, candidates, questions=None):
        """Attach stored scores to candidate papers; list the misses.

        Each result carries the candidate, lookup status, authority,
        the stored answers as ``scores`` (None on a miss), and
        staleness. No ranking: order and filtering are the caller's.
        """
        results, misses, conflicts = [], [], []
        for candidate in candidates:
            look = self.lookup(candidate, questions=questions)
            entry = {
                "candidate": candidate,
                "status": look["status"],
                "authority": look["authority"],
                "matched_by": look["matched_by"],
                "record": look["record"],
                "scores": (look["record"] or {}).get("answers")
                if look["record"] else None,
                "stale": look["stale"],
                "conflicts": look["conflicts"],
            }
            results.append(entry)
            if look["status"] == "miss":
                misses.append(candidate)
            elif look["status"] == "conflict":
                conflicts.append(entry)
        return {"results": results, "misses": misses, "conflicts": conflicts}

    # -- register / update ----------------------------------------------

    @staticmethod
    def _new_id(ident):
        strongest = next((ident[k] for k in IDENTITY_ORDER if ident.get(k)),
                         "unknown")
        digest = hashlib.sha256(str(strongest).encode("utf-8")).hexdigest()
        return f"reg-{digest[:16]}"

    def register(self, paper, answers=None, questions=None, sealed=False,
                 sealed_by=None, extra=None):
        """Insert or update a judged paper's record.

        Identity is resolved first: a paper already registered under a
        different identifier updates that record (identifiers merge,
        filling gaps) instead of creating a duplicate. Conflicting
        identity raises RegistryConflict. Updating a sealed record
        with new answers demotes it to a suggestion unless ``sealed``
        is passed explicitly — new answers have not passed the gate.
        """
        paper = dict(paper or {})
        if answers is None:
            answers = paper.get("answers") or {}
        qmap = questions if questions is not None else self.questions
        look = self.lookup(paper)
        if look["status"] == "conflict":
            raise RegistryConflict(
                "identity conflict: identifiers resolve to "
                f"{len(look['conflicts'])} different records",
                records=look["conflicts"],
                matched_by=look["matched_identifiers"],
            )
        ident = fingerprint(paper)
        notes = []
        if look["status"] == "hit":
            record = copy.deepcopy(look["record"])
            record.pop("authority", None)
            record.pop("review_revision", None)
            old_ident = fingerprint(record)
            for kind in IDENTITY_ORDER:
                if ident.get(kind) and old_ident.get(kind) \
                        and ident[kind] != old_ident[kind]:
                    notes.append(
                        f"{kind} changed: {old_ident[kind]} -> {ident[kind]}")
                if ident.get(kind) and not old_ident.get(kind):
                    notes.append(f"{kind} learned: {ident[kind]}")
            merged_ident = {k: ident.get(k) or old_ident.get(k)
                            for k in IDENTITY_ORDER}
        else:
            record = {"registry_id": self._new_id(ident), "notes": []}
            merged_ident = ident

        was_sealed = _is_sealed(record)
        previous_revision = review_revision(record) if was_sealed else None
        record.update({
            "key": paper.get("key") or record.get("key"),
            "title": paper.get("title") or record.get("title"),
            # Keep the caller's doi string; identity uses normalized form.
            "doi": paper.get("doi") or record.get("doi"),
            "abstract_sha256": merged_ident.get("abstract_sha256"),
            "identifiers": merged_ident,
            "answers": copy.deepcopy(answers),
        })
        if extra:
            record.update(copy.deepcopy(extra))
        # Extra may carry pipeline fields; identity/status stay ours.
        record["identifiers"] = merged_ident
        record["abstract_sha256"] = merged_ident.get("abstract_sha256")

        if qmap is not None:
            stale = staleness(record, qmap) if look["status"] == "hit" \
                else {"removed": []}
            for qid in stale["removed"]:
                if qid in record["answers"]:
                    del record["answers"][qid]
                    notes.append(f"removed question dropped: {qid}")
            record["question_map"] = {
                "fingerprint": question_map_fingerprint(qmap),
                "questions": question_hashes(qmap),
            }

        if sealed:
            record["sealed"] = True
            record["sealed_by"] = sealed_by or record.get("sealed_by")
            record["status"] = SEALED_STATUS
        elif was_sealed and previous_revision != review_revision(record):
            record["sealed"] = False
            if record.get("sealed_by"):
                notes.append(
                    f"demoted from sealed (was sealed by "
                    f"{record['sealed_by']}): judgment revision changed, "
                    "human gate required again")
            record["sealed_by"] = None
            record["status"] = SUGGESTED_STATUS
        elif was_sealed:
            record["sealed"] = True
            record["status"] = SEALED_STATUS
        else:
            record["sealed"] = False
            record.setdefault("sealed_by", None)
            if record.get("status") == SEALED_STATUS:
                record["status"] = SUGGESTED_STATUS
            record.setdefault("status", SUGGESTED_STATUS)

        existing_notes = record.get("notes") or []
        for note in notes:
            if note not in existing_notes:
                existing_notes.append(note)
        record["notes"] = existing_notes
        return self._save(record)

    def seal(self, paper_or_id, human, *, expected_revision):
        """Seal only the exact revision explicitly reviewed by a human."""
        if not human:
            raise ValueError("sealing requires a named human — the gate")
        if isinstance(paper_or_id, str):
            record = next((r for r in self._records
                           if r.get("registry_id") == paper_or_id), None)
            if record is None:
                raise KeyError(f"no registry record {paper_or_id!r}")
        else:
            look = self.lookup(paper_or_id)
            if look["status"] == "conflict":
                raise RegistryConflict(
                    "identity conflict: cannot seal an ambiguous paper",
                    records=look["conflicts"],
                    matched_by=look["matched_identifiers"],
                )
            if look["status"] == "miss":
                raise KeyError("paper is not in the registry; judge it first")
            record = look["record"]
            current_digest = abstract_sha256(paper_or_id.get("abstract"))
            if not current_digest or current_digest != record.get("abstract_sha256"):
                raise ValueError("current abstract does not match the judgment")
            if (paper_or_id.get("title") or "") != (record.get("title") or ""):
                raise ValueError("current title does not match the judgment")
        if self.questions is not None and staleness(record, self.questions)["stale"]:
            raise ValueError("judgment uses a stale question map")
        if expected_revision != review_revision(record):
            raise ValueError("judgment revision does not match human approval")
        record = copy.deepcopy(record)
        record.pop("authority", None)
        record.pop("review_revision", None)
        record["sealed"] = True
        record["sealed_by"] = human
        record["status"] = SEALED_STATUS
        return self._save(record)

    # -- staleness + partial re-judge ------------------------------------

    def rejudge_stale(self, paper, questions, judge):
        """Re-judge only changed/added questions; keep the rest.

        ``judge(subset_questions)`` returns an answers dict for exactly
        the subset it was given. A fresh record spends zero judge
        calls. Removed questions are dropped with a note. Returns
        (record, stale_report, judged_question_ids).
        """
        look = self.lookup(paper, questions=questions)
        if look["status"] == "conflict":
            raise RegistryConflict(
                "identity conflict: cannot re-judge an ambiguous paper",
                records=look["conflicts"],
                matched_by=look["matched_identifiers"],
            )
        if look["status"] == "miss":
            raise KeyError("paper is not in the registry; judge it first")
        record = look["record"]
        stale = look["stale"]
        to_judge = sorted(set(stale["changed"]) | set(stale["added"]))
        if not to_judge and not stale["removed"]:
            return record, stale, []
        answers = dict(record.get("answers") or {})
        if to_judge:
            subset = {qid: questions[qid] for qid in to_judge}
            fresh = judge(subset) or {}
            for qid in to_judge:
                if qid in fresh:
                    answers[qid] = fresh[qid]
        # register() drops removed questions, restamps the map, and
        # demotes a sealed record whose answers changed.
        updated = self.register(
            {**paper, "key": record.get("key"),
             "title": record.get("title"), "doi": record.get("doi")},
            answers=answers, questions=questions,
        )
        return updated, stale, to_judge

    # -- legacy import ----------------------------------------------------

    def import_legacy(self, records, sealed=False, questions=None):
        """Fold pre-registry decisions-*.jsonl records into the ledger.

        Legacy records carry no question map; when a map is supplied it
        is stamped as assumed-current-at-import and noted as such, so
        the old skip rule keeps working while future map changes are
        still detected against that baseline. Conflicts are skipped
        and counted, never merged.
        """
        qmap = questions if questions is not None else self.questions
        imported = skipped = 0
        for legacy in records:
            extra = {k: legacy[k] for k in
                     ("usage", "escalated", "escalation_reason",
                      "fulltext_url", "fulltext_source") if k in legacy}
            try:
                record = self.register(
                    legacy, answers=legacy.get("answers") or {},
                    questions=qmap,
                    sealed=sealed or _is_sealed(legacy),
                    sealed_by=legacy.get("sealed_by"),
                    extra=extra,
                )
            except RegistryConflict:
                skipped += 1
                continue
            if qmap is not None:
                note = ("question_map assumed current at legacy import "
                        "(record predates registry)")
                if note not in (record.get("notes") or []):
                    stored = next(r for r in self._records
                                  if r["registry_id"] == record["registry_id"])
                    stored.setdefault("notes", []).append(note)
                    self._save(stored)
            imported += 1
        return {"imported": imported, "skipped_conflicts": skipped}
