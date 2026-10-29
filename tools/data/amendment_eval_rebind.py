"""Create-only rebind audit for human-approved evaluation cases.

The module is intentionally conservative: it consumes explicit labels and exact
quotes only.  It never mines negatives or fabricates evidence metadata.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable


LABELS = ("positive", "partial", "negative", "unlabeled")
REASON_ORDER = {
    name: index for index, name in enumerate((
        "expected_document_absent_from_target_edition",
        "relevant_chunks_absent_from_target_edition",
        "reranker_candidates_missing",
        "required_fact_exact_quote_missing",
        "positive_chunk_absent_from_target_edition",
        "positive_chunk_split_unresolved",
        "positive_chunk_family_unresolved",
        "candidate_family_is_train",
        "candidate_label_invalid",
        "candidate_not_verified",
        "verified_positive_missing",
        "verified_negative_minimum_not_met",
    ))
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _as_rows(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return value
    for key in ("cases", "rows", "decisions"):
        if isinstance(value, dict) and isinstance(value.get(key), list):
            return value[key]
    raise ValueError("expected a list or an object containing cases/rows/decisions")


def _legal_locator(chunk_id: str, doc_aliases: dict[str, str]) -> str:
    parts = chunk_id.split("::")
    parts[0] = doc_aliases.get(parts[0], parts[0])
    if parts and parts[-1].isdigit():
        parts = parts[:-1]
    return "::".join(parts)


def rebind_relevant_ids(
    case: dict[str, Any],
    chunks: Iterable[dict[str, Any]],
    doc_aliases: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Rebind stale IDs only through an explicit current citation and locator.

    A matching legal locator alone is insufficient when the target edition has
    duplicates.  The case's explicit ``expected_citations`` disambiguates it.
    """
    aliases = doc_aliases or {}
    chunk_ids = {row["chunk_id"] for row in chunks}
    locator_index: dict[str, list[str]] = {}
    for cid in chunk_ids:
        locator_index.setdefault(_legal_locator(cid, aliases), []).append(cid)
    explicit = {cid for cid in (case.get("expected_citations") or []) if cid in chunk_ids}
    mapping: dict[str, str] = {}
    unresolved: list[str] = []
    for old in case.get("relevant_chunk_ids") or []:
        if old in chunk_ids:
            mapping[old] = old
            continue
        locator = _legal_locator(old, aliases)
        choices = sorted(cid for cid in explicit if _legal_locator(cid, aliases) == locator)
        if len(choices) == 1:
            mapping[old] = choices[0]
        elif not choices and len(locator_index.get(locator, [])) == 1:
            mapping[old] = locator_index[locator][0]
        else:
            unresolved.append(old)
    return {"mapping": mapping, "unresolved_ids": unresolved}


def audit_eval_rebind(
    cases: Iterable[dict[str, Any]],
    chunks: Iterable[dict[str, Any]],
    split_decisions: Iterable[dict[str, Any]],
    expected_split: str,
) -> dict[str, Any]:
    """Audit explicit evaluation labels against one pinned target edition."""
    chunk_by_id = {row["chunk_id"]: row for row in chunks}
    docs = {row.get("doc_id") for row in chunk_by_id.values()}
    split_by_id = {row["chunk_id"]: row for row in split_decisions}
    resolved_rows: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []

    for case in cases:
        case_id = str(case.get("id"))
        reasons: list[str] = []
        expected_docs = set(case.get("expected_doc_ids") or [])
        relevant = list(dict.fromkeys(case.get("relevant_chunk_ids") or []))
        if expected_docs and not expected_docs.issubset(docs):
            reasons.append("expected_document_absent_from_target_edition")
        if relevant and any(cid not in chunk_by_id for cid in relevant):
            reasons.append("relevant_chunks_absent_from_target_edition")

        candidates = case.get("reranker_candidates")
        if not isinstance(candidates, list) or not candidates:
            reasons.append("reranker_candidates_missing")
            candidates = []
        facts = case.get("required_facts") or []
        if any(not isinstance(fact.get("quote"), str) or not fact["quote"].strip() for fact in facts):
            reasons.append("required_fact_exact_quote_missing")

        counts = {label: 0 for label in LABELS}
        positive_ids: list[str] = []
        families: set[str] = set()
        for candidate in candidates:
            label = candidate.get("label")
            if label not in LABELS:
                reasons.append("candidate_label_invalid")
                continue
            counts[label] += 1
            if label == "positive":
                cid = candidate.get("chunk_id")
                if cid not in chunk_by_id:
                    reasons.append("positive_chunk_absent_from_target_edition")
                    continue
                decision = split_by_id.get(cid)
                if not decision:
                    reasons.append("positive_chunk_split_unresolved")
                    continue
                family = decision.get("canonical_family")
                if not family:
                    reasons.append("positive_chunk_family_unresolved")
                    continue
                families.add(family)
                positive_ids.append(cid)
                if decision.get("split") == "train" or decision.get("train_admitted") is True:
                    reasons.append("candidate_family_is_train")
            if candidate.get("verified") is not True and label != "unlabeled":
                reasons.append("candidate_not_verified")

        if candidates and counts["positive"] == 0:
            reasons.append("verified_positive_missing")
        if candidates and counts["negative"] < 2:
            reasons.append("verified_negative_minimum_not_met")

        reasons = sorted(set(reasons), key=lambda reason: (REASON_ORDER.get(reason, 999), reason))
        if reasons:
            unresolved.append({"case_id": case_id, "expected_split": expected_split, "reasons": reasons})
            continue
        resolved_rows.append({
            "case_id": case_id,
            "expected_split": expected_split,
            "question": case.get("question"),
            "required_facts": facts,
            "positive_chunk_ids": positive_ids,
            "canonical_families": sorted(families),
            "label_counts": counts,
            "candidates": candidates,
            "provenance": {"case_status": case.get("status"), "method": "explicit_labels_only"},
        })

    return {
        "gate": "PASS_EVAL_REBIND" if not unresolved else "STOP_NOT_MET_EVAL_REBIND",
        "expected_split": expected_split,
        "total": len(resolved_rows) + len(unresolved),
        "resolved": len(resolved_rows),
        "unresolved_count": len(unresolved),
        "resolved_case_ids": [row["case_id"] for row in resolved_rows],
        "rows": resolved_rows,
        "unresolved": unresolved,
    }


def run_eval_rebind(
    cases_path: str | Path,
    chunks_path: str | Path,
    split_path: str | Path,
    output_dir: str | Path,
    expected_split: str,
) -> dict[str, Any]:
    """Run the audit and materialize a new immutable artifact directory."""
    cases_path, chunks_path, split_path = map(Path, (cases_path, chunks_path, split_path))
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=False)
    cases = _as_rows(_read_json(cases_path))
    chunks = _read_jsonl(chunks_path)
    split_rows = _as_rows(_read_json(split_path))
    result = audit_eval_rebind(cases, chunks, split_rows, expected_split)
    (output / "candidate-pairs.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in result["rows"]), encoding="utf-8")
    (output / "unresolved.json").write_text(
        json.dumps(result["unresolved"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {key: value for key, value in result.items() if key not in ("rows", "unresolved")}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "schema": "amendment-eval-rebind-v1",
        "inputs": {
            "cases": {"path": str(cases_path), "sha256": _sha256(cases_path)},
            "chunks": {"path": str(chunks_path), "sha256": _sha256(chunks_path)},
            "split": {"path": str(split_path), "sha256": _sha256(split_path)},
        },
        "gate": result["gate"],
        "train_admitted": False,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result
