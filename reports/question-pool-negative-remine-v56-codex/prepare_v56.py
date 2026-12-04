from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
LEDGER = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
BLOCKED = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl"
CHUNK_FILES = [
    ROOT / "reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl",
    ROOT / H / "train-chunk-revision-v2/chunks.jsonl",
]
ADMISSION = ROOT / H / "source-relative-wave24-train-admission-v2"
SPLIT_DECISIONS = ADMISSION / "split-decisions.json"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def words(value: str) -> list[str]:
    return re.findall(r"[^\W_]+", value.casefold(), flags=re.UNICODE)


def bm25_scores(query: str, chunks: list[dict]) -> list[tuple[float, dict]]:
    qterms = set(words(query))
    docs = [words(c["text"]) for c in chunks]
    n = len(docs)
    df = Counter(term for terms in docs for term in set(terms))
    avgdl = sum(map(len, docs)) / max(n, 1)
    scored = []
    for chunk, terms in zip(chunks, docs):
        tf = Counter(terms)
        score = 0.0
        for term in qterms:
            freq = tf[term]
            if not freq:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            score += idf * freq * 2.2 / (freq + 1.2 * (0.25 + 0.75 * len(terms) / max(avgdl, 1)))
        scored.append((score, chunk))
    return sorted(scored, key=lambda pair: (-pair[0], pair[1]["chunk_id"]))


def build():
    errors = _verify_manifest(ROOT, ADMISSION)
    if errors:
        raise ValueError({"wave24_manifest_errors": errors})
    gate = load_source_gate(ROOT)
    ledger = read_jsonl(LEDGER)
    eligible = {r["id"]: r for r in read_jsonl(ELIGIBLE)}
    blocked = read_jsonl(BLOCKED)
    blocked_families = {r["canonical_family"] for r in blocked}
    decisions = {r["chunk_id"]: r for r in json.loads(SPLIT_DECISIONS.read_text(encoding="utf-8"))}
    chunks_by_id = {}
    for path in CHUNK_FILES:
        if not path.is_file():
            raise FileNotFoundError(path)
        for row in read_jsonl(path):
            chunks_by_id[row["chunk_id"]] = row

    # Use only exact candidates present in the currently pinned 138-row source
    # gate, and whose exact wave24 split decision also says admitted TRAIN.
    candidates = []
    for chunk_id, decision in gate.chunks.items():
        if decision.get("train_admitted") is not True or decision.get("split") != "train":
            continue
        if chunk_id not in decisions or decisions[chunk_id].get("train_admitted") is not True or decisions[chunk_id].get("split") != "train":
            raise ValueError("candidate_admission_disagreement:" + chunk_id)
        chunk = chunks_by_id.get(chunk_id)
        if not chunk or not isinstance(chunk.get("text"), str) or not chunk["text"].strip():
            raise ValueError("candidate_body_missing:" + chunk_id)
        family = decision.get("canonical_family")
        article = (chunk.get("article_path") or {}).get("article")
        article_match = re.fullmatch(r"Điều\s+(\d+[a-zđ]?)", str(article or ""), flags=re.IGNORECASE)
        doc_base = re.sub(r"-(?:P[12]|PART[12])$", "", chunk.get("doc_id", ""))
        expected_family = f"{doc_base}::dieu_{article_match.group(1)}" if article_match else None
        if not family or family != expected_family or f"::{family.split('::')[-1]}::" not in chunk_id:
            raise ValueError("candidate_family_mismatch:" + chunk_id)
        if family in blocked_families:
            raise ValueError("blocked_family_in_candidate_pool:" + family)
        candidates.append({
            "chunk_id": chunk_id,
            "canonical_family": family,
            "source_group_id": decision.get("source_group_id") or decision.get("component_id"),
            "train_admitted": True,
            "split": "train",
            "text": chunk["text"],
            "body_sha256": sha_bytes(chunk["text"].encode("utf-8")),
            "source_revision_sha256": chunk.get("source_revision_sha256"),
            "source_md": chunk.get("source_md"),
            "page_start": chunk.get("page_start"),
            "page_end": chunk.get("page_end"),
            "decision_sha256": sha_bytes(json.dumps(decision, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")),
        })
    if len(candidates) != 543:
        raise ValueError(f"admitted_candidate_inventory_drift:{len(candidates)}")

    per_question = []
    for row in ledger:
        valid_current = []
        existing_chunks = set()
        for neg in row.get("negatives", []):
            ids = neg.get("chunk_ids", [])
            if ids:
                existing_chunks.update(ids)
            good = True
            for chunk_id in ids:
                try:
                    gate.require(eligible[row["id"]], "negative", [{"id": neg["id"], "canonical_family": neg["candidate_family"], "chunk_id": chunk_id}])
                except ValueError:
                    good = False
            if good and neg.get("label") == "negative":
                valid_current.append(neg)
        if len(valid_current) >= 2:
            continue
        positive_family = row["canonical_family"]
        pool = [c for c in candidates if c["canonical_family"] != positive_family and c["chunk_id"] not in existing_chunks]
        ranked = bm25_scores(row["query"] + " " + " ".join(row.get("required_facts", [])), pool)
        shortlist = []
        for score, chunk in ranked[:20]:
            shortlist.append({"score": round(score, 8), **chunk})
        per_question.append({
            "question_id": row["id"],
            "row_sha256": sha_bytes(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")),
            "canonical_family": positive_family,
            "query": row["query"],
            "required_facts": row["required_facts"],
            "current_admitted_negative_count": len(valid_current),
            "shortlist_method": "diagnostic_BM25_unigram_whitespace_v1; ranking only, no semantic verdict",
            "reviewer": "Codex pending",
            "candidates": shortlist,
        })

    if len(per_question) != 48 or sum(len(row["candidates"]) for row in per_question) != 960:
        raise ValueError("replacement_shortlist_inventory_drift")
    (HERE / "candidate-shortlist.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in per_question), encoding="utf-8")
    summary = {
        "schema": "question-pool-negative-remine-v56",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root (source candidate preparation; semantic decisions pending)",
        "provider_calls": 0,
        "train_admitted": False,
        "inputs": {
            "ledger": {"path": str(LEDGER.relative_to(ROOT)), "sha256": sha(LEDGER), "rows": len(ledger)},
            "eligible_inventory": {"path": str(ELIGIBLE.relative_to(ROOT)), "sha256": sha(ELIGIBLE), "rows": len(eligible)},
            "source_block_ledger": {"path": str(BLOCKED.relative_to(ROOT)), "sha256": sha(BLOCKED), "blocked_ids": 40, "blocked_families": 10},
            "wave24_manifest": {"path": str((ADMISSION / "manifest.json").relative_to(ROOT)), "sha256": sha(ADMISSION / "manifest.json")},
            "wave24_split_decisions": {"path": str(SPLIT_DECISIONS.relative_to(ROOT)), "sha256": sha(SPLIT_DECISIONS)},
            "candidate_v5_chunks": {"path": str(CHUNK_FILES[0].relative_to(ROOT)), "sha256": sha(CHUNK_FILES[0])},
            "train_chunk_revision": {"path": str(CHUNK_FILES[1].relative_to(ROOT)), "sha256": sha(CHUNK_FILES[1])},
            "source_gate_module": {"path": "tools/data/question_pool_admission_guard.py", "sha256": sha(ROOT / "tools/data/question_pool_admission_guard.py")},
            "preparation_script": {"path": str(Path(__file__).resolve().relative_to(ROOT)), "sha256": sha(Path(__file__).resolve())},
        },
        "candidate_pool": {"unique_exact_chunks": len(candidates), "all_currently_train_admitted": True, "blocked_family_overlap": 0},
        "replacement_queue": {"questions_below_two_current_negatives": len(per_question), "shortlist_candidates": 960, "candidates_per_question": 20, "semantic_verdicts": 0},
        "selection_limitations": ["Unigram BM25 is a deterministic shortlist aid, not semantic proof or production retrieval.", "Shortlisted candidates must be checked against every required fact, including partial support and exceptions.", "Only exact source-bound, train_admitted=true candidates enter the shortlist; no Gold/heldout or 40 quarantined families are included."],
        "next_action": "Codex must review candidate passages against the full question and required facts. Retain only zero-fact candidates without ambiguity, then rerun the exact pair384/token visibility and label/split gates in a new immutable revision.",
    }
    (HERE / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "question-pool-negative-remine-v56-manifest",
        "inputs": summary["inputs"],
        "outputs": {
            "candidate-shortlist.jsonl": sha(HERE / "candidate-shortlist.jsonl"),
            "summary.json": sha(HERE / "summary.json"),
        },
        "provider_calls": 0,
        "train_admitted": False,
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary["replacement_queue"] | summary["candidate_pool"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build()
