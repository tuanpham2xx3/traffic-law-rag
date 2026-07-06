"""Migrate validity metadata from an old chunk corpus to a rebuilt OCR corpus."""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from traffic_corpus.validity import load_validity_metadata, validate_validity_metadata, validate_validity_references


TRAILING_ORDINAL_RE = re.compile(r"::\d{4}(?:::source_[a-z0-9_-]+)?$")
SPACE_RE = re.compile(r"\s+")
TOKEN_RE = re.compile(r"[a-z0-9_]+", re.IGNORECASE)
CHUNK_ID_FIELDS = {"source_chunk_id", "chunk_id", "target_chunk_id"}
CHUNK_ID_LIST_FIELDS = {"source_chunk_ids", "related_chunk_ids"}
DEFAULT_MANUAL_MAP_PATH = Path("data/laws/metadata/validity_ocr_manual_map.yaml")


@dataclass(frozen=True)
class ChunkMatch:
    old_id: str
    new_id: str | None
    confidence: str
    score: float
    reason: str
    candidates: tuple[str, ...] = ()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def normalize_text(value: Any) -> str:
    text = str(value or "").lower()
    text = text.split("validity metadata:", 1)[0]
    text = re.sub(r"<!--\s*page:[^>]+-->", " ", text)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return SPACE_RE.sub(" ", text).strip()


def text_similarity(left: str, right: str) -> float:
    left_norm = normalize_text(left)
    right_norm = normalize_text(right)
    if not left_norm and not right_norm:
        return 1.0
    if not left_norm or not right_norm:
        return 0.0
    ratio = difflib.SequenceMatcher(None, left_norm[:2500], right_norm[:2500], autojunk=False).ratio()
    left_tokens = set(TOKEN_RE.findall(left_norm))
    right_tokens = set(TOKEN_RE.findall(right_norm))
    if not left_tokens or not right_tokens:
        return ratio
    jaccard = len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
    return max(ratio, jaccard)


def provision_prefix(chunk_id: str) -> str:
    return TRAILING_ORDINAL_RE.sub("", chunk_id)


def trailing_ordinal(chunk_id: str) -> int | None:
    match = re.search(r"::(\d{4})(?:::source_[a-z0-9_-]+)?$", chunk_id)
    return int(match.group(1)) if match else None


def article_key(row: dict[str, Any]) -> tuple[Any, ...]:
    article_path = row.get("article_path") or {}
    return (
        row.get("doc_id"),
        article_path.get("article"),
        article_path.get("clause"),
        article_path.get("point"),
        article_path.get("table"),
        article_path.get("appendix"),
        row.get("level"),
    )


def build_candidate_index(new_chunks: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by_prefix: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in new_chunks:
        by_prefix[provision_prefix(str(row.get("chunk_id") or ""))].append(row)
    return by_prefix


def choose_best_by_text(old_row: dict[str, Any], candidates: list[dict[str, Any]], reason: str) -> ChunkMatch:
    old_id = str(old_row.get("chunk_id") or "")
    if not candidates:
        return ChunkMatch(old_id, None, "unmatched", 0.0, reason)
    scored = sorted(
        (
            (
                text_similarity(old_row.get("text") or old_row.get("enriched_text"), row.get("text") or row.get("enriched_text")),
                str(row.get("chunk_id") or ""),
            )
            for row in candidates
        ),
        reverse=True,
    )
    best_score, best_id = scored[0]
    second_score = scored[1][0] if len(scored) > 1 else 0.0
    candidate_ids = tuple(item[1] for item in scored[:5])
    if best_score >= 0.92 and best_score - second_score >= 0.03:
        return ChunkMatch(old_id, best_id, "high", best_score, reason, candidate_ids)
    if best_score >= 0.78 and best_score - second_score >= 0.08:
        return ChunkMatch(old_id, best_id, "medium", best_score, reason, candidate_ids)
    return ChunkMatch(old_id, None, "ambiguous", best_score, reason, candidate_ids)


def build_chunk_mapping(old_chunks: list[dict[str, Any]], new_chunks: list[dict[str, Any]]) -> dict[str, ChunkMatch]:
    new_by_id = {str(row.get("chunk_id") or ""): row for row in new_chunks}
    new_by_prefix = build_candidate_index(new_chunks)
    new_by_article: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in new_chunks:
        new_by_article[article_key(row)].append(row)

    mapping: dict[str, ChunkMatch] = {}
    for old_row in old_chunks:
        old_id = str(old_row.get("chunk_id") or "")
        if old_id in new_by_id:
            mapping[old_id] = ChunkMatch(old_id, old_id, "exact", 1.0, "same chunk_id")
            continue
        prefix_candidates = new_by_prefix.get(provision_prefix(old_id), [])
        if prefix_candidates:
            mapping[old_id] = choose_best_by_text(old_row, prefix_candidates, "same provision prefix")
            continue
        article_candidates = new_by_article.get(article_key(old_row), [])
        if article_candidates:
            mapping[old_id] = choose_best_by_text(old_row, article_candidates, "same article_path")
            continue
        mapping[old_id] = ChunkMatch(old_id, None, "unmatched", 0.0, "no prefix/article_path candidates")
    return mapping


def collect_metadata_chunk_ids(value: Any) -> set[str]:
    chunk_ids: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key in CHUNK_ID_FIELDS and isinstance(item, str):
                chunk_ids.add(item)
            elif key in CHUNK_ID_LIST_FIELDS and isinstance(item, list):
                chunk_ids.update(str(chunk_id) for chunk_id in item if isinstance(chunk_id, str))
            else:
                chunk_ids.update(collect_metadata_chunk_ids(item))
    elif isinstance(value, list):
        for item in value:
            chunk_ids.update(collect_metadata_chunk_ids(item))
    return chunk_ids


def extend_mapping_for_metadata_ids(
    mapping: dict[str, ChunkMatch],
    metadata: dict[str, Any],
    new_chunks: list[dict[str, Any]],
    manual_map: dict[str, Any] | None = None,
) -> dict[str, ChunkMatch]:
    """Resolve metadata IDs that may already point at the rebuilt corpus, not the old one."""
    extended = dict(mapping)
    new_by_id = {str(row.get("chunk_id") or ""): row for row in new_chunks}
    new_by_prefix = build_candidate_index(new_chunks)
    for old_id, entry in (manual_map or {}).items():
        new_id = str((entry or {}).get("new_chunk_id") or "")
        if new_id not in new_by_id:
            raise ValueError(f"manual map for {old_id} points to missing OCR chunk: {new_id}")
        extended[str(old_id)] = ChunkMatch(
            str(old_id),
            new_id,
            "manual",
            1.0,
            str((entry or {}).get("reason") or "manual map"),
            (new_id,),
        )
    metadata_ids = set(str(key) for key in (metadata.get("chunks") or {}))
    metadata_ids.update(collect_metadata_chunk_ids(metadata))
    for chunk_id in sorted(metadata_ids):
        if chunk_id in extended and extended[chunk_id].new_id:
            continue
        if chunk_id in new_by_id:
            extended[chunk_id] = ChunkMatch(chunk_id, chunk_id, "exact", 1.0, "metadata id exists in new chunks")
            continue
        candidates = new_by_prefix.get(provision_prefix(chunk_id), [])
        if len(candidates) == 1:
            new_id = str(candidates[0].get("chunk_id") or "")
            extended[chunk_id] = ChunkMatch(chunk_id, new_id, "high", 1.0, "single new chunk with same provision prefix", (new_id,))
        elif candidates:
            old_ordinal = trailing_ordinal(chunk_id)
            scored = sorted(
                (
                    (
                        abs((trailing_ordinal(str(row.get("chunk_id") or "")) or 10**9) - (old_ordinal or -10**9)),
                        str(row.get("chunk_id") or ""),
                    )
                    for row in candidates
                )
            )
            if old_ordinal is not None and len(scored) > 1 and scored[0][0] + 2 < scored[1][0]:
                extended[chunk_id] = ChunkMatch(
                    chunk_id,
                    scored[0][1],
                    "high",
                    1.0,
                    "closest trailing ordinal within same provision prefix",
                    tuple(item[1] for item in scored[:5]),
                )
            else:
                extended[chunk_id] = ChunkMatch(
                    chunk_id,
                    None,
                    "ambiguous",
                    1.0,
                    "multiple new chunks with same provision prefix and no old text",
                    tuple(item[1] for item in scored[:5]),
                )
        else:
            extended[chunk_id] = ChunkMatch(chunk_id, None, "unmatched", 0.0, "metadata id not found in old or new chunks")
    return extended


def map_chunk_id(chunk_id: str, mapping: dict[str, ChunkMatch], *, allow_medium: bool = True) -> tuple[str | None, dict[str, Any] | None]:
    match = mapping.get(str(chunk_id))
    allowed = {"exact", "high", "manual"} | ({"medium"} if allow_medium else set())
    if match and match.new_id and match.confidence in allowed:
        return match.new_id, None
    return None, {
        "old_id": str(chunk_id),
        "confidence": match.confidence if match else "missing_old_chunk",
        "score": match.score if match else 0.0,
        "reason": match.reason if match else "old chunk_id not found in old chunks",
        "candidates": list(match.candidates) if match else [],
    }


def rewrite_chunk_references(value: Any, mapping: dict[str, ChunkMatch], issues: list[dict[str, Any]], path: str) -> Any:
    if isinstance(value, dict):
        rewritten: dict[str, Any] = {}
        for key, item in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            if key in CHUNK_ID_FIELDS and isinstance(item, str):
                mapped, issue = map_chunk_id(item, mapping)
                if issue:
                    issues.append({"path": child_path, **issue})
                    rewritten[key] = item
                else:
                    rewritten[key] = mapped
            elif key in CHUNK_ID_LIST_FIELDS and isinstance(item, list):
                rows = []
                for index, chunk_id in enumerate(item):
                    if isinstance(chunk_id, str):
                        mapped, issue = map_chunk_id(chunk_id, mapping)
                        if issue:
                            issues.append({"path": f"{child_path}[{index}]", **issue})
                            rows.append(chunk_id)
                        else:
                            rows.append(mapped)
                    else:
                        rows.append(rewrite_chunk_references(chunk_id, mapping, issues, f"{child_path}[{index}]"))
                rewritten[key] = rows
            else:
                rewritten[key] = rewrite_chunk_references(item, mapping, issues, child_path)
        return rewritten
    if isinstance(value, list):
        return [rewrite_chunk_references(item, mapping, issues, f"{path}[{index}]") for index, item in enumerate(value)]
    return copy.deepcopy(value)


def migrate_metadata(
    metadata: dict[str, Any],
    mapping: dict[str, ChunkMatch],
    new_chunks: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    new_chunk_ids = {str(row.get("chunk_id") or "") for row in new_chunks}
    new_doc_ids = {str(row.get("doc_id") or "") for row in new_chunks}
    reference_issues: list[dict[str, Any]] = []
    skipped_chunk_overrides: list[dict[str, Any]] = []
    migrated_chunks: dict[str, Any] = {}

    for old_id, entry in (metadata.get("chunks") or {}).items():
        mapped, issue = map_chunk_id(str(old_id), mapping, allow_medium=False)
        if issue or mapped is None:
            skipped_chunk_overrides.append({"metadata_key": str(old_id), **(issue or {})})
            continue
        migrated_chunks[mapped] = rewrite_chunk_references(entry, mapping, reference_issues, f"chunks.{mapped}")

    migrated = {
        "description": (
            "Migrated OCR candidate derived from data/laws/metadata/validity_overrides.yaml. "
            "Generated by traffic_corpus.validity_migration; review report before promoting."
        ),
        "documents": rewrite_chunk_references(metadata.get("documents") or {}, mapping, reference_issues, "documents"),
        "provisions": rewrite_chunk_references(metadata.get("provisions") or {}, mapping, reference_issues, "provisions"),
        "chunks": migrated_chunks,
    }
    validate_validity_metadata(migrated)
    provision_matches = {
        key: any(chunk_id == str(key).rstrip(":") or chunk_id.startswith(str(key).rstrip(":") + "::") for chunk_id in new_chunk_ids)
        for key in migrated["provisions"]
    }
    report = {
        "old_chunk_mapping": dict(Counter(match.confidence for match in mapping.values())),
        "manual_mappings_total": sum(1 for match in mapping.values() if match.confidence == "manual"),
        "documents_total": len(migrated["documents"]),
        "documents_missing_in_new_chunks": sorted(set(migrated["documents"]) - new_doc_ids),
        "provisions_total": len(migrated["provisions"]),
        "provisions_missing_in_new_chunks": sorted(key for key, ok in provision_matches.items() if not ok),
        "chunk_overrides_old_total": len(metadata.get("chunks") or {}),
        "chunk_overrides_migrated_total": len(migrated_chunks),
        "chunk_overrides_skipped": skipped_chunk_overrides,
        "reference_issues": reference_issues,
        "sample_mapping_issues": [
            match.__dict__
            for match in mapping.values()
            if match.confidence in {"ambiguous", "unmatched"}
        ][:100],
    }
    try:
        validate_validity_references(migrated, new_chunks)
        report["validate_validity_references"] = "pass"
    except ValueError as exc:
        report["validate_validity_references"] = f"fail: {exc}"
    return migrated, report


def write_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def write_markdown(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Validity Metadata Migration Report",
        "",
        "## Summary",
        "",
        f"- Old chunk mapping: `{report['old_chunk_mapping']}`",
        f"- Manual mappings: {report['manual_mappings_total']}",
        f"- Documents: {report['documents_total']}, missing: {len(report['documents_missing_in_new_chunks'])}",
        f"- Provisions: {report['provisions_total']}, missing: {len(report['provisions_missing_in_new_chunks'])}",
        f"- Chunk overrides migrated: {report['chunk_overrides_migrated_total']}/{report['chunk_overrides_old_total']}",
        f"- Reference issues: {len(report['reference_issues'])}",
        f"- Reference validation: {report['validate_validity_references']}",
        "",
    ]
    if report["chunk_overrides_skipped"]:
        lines += ["## Skipped Chunk Overrides", ""]
        for item in report["chunk_overrides_skipped"][:50]:
            lines.append(f"- `{item.get('metadata_key')}`: {item.get('confidence')} score={item.get('score')} reason={item.get('reason')}")
        lines.append("")
    if report["reference_issues"]:
        lines += ["## Reference Issues", ""]
        for item in report["reference_issues"][:100]:
            lines.append(f"- `{item.get('path')}` -> `{item.get('old_id')}`: {item.get('confidence')} score={item.get('score')}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Migrate validity metadata old chunk IDs to OCR rebuilt chunk IDs.")
    parser.add_argument("--old-chunks", type=Path, required=True)
    parser.add_argument("--new-chunks", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--out-metadata", type=Path, required=True)
    parser.add_argument("--out-report-json", type=Path, required=True)
    parser.add_argument("--out-report-md", type=Path, required=True)
    parser.add_argument(
        "--manual-map",
        type=Path,
        default=DEFAULT_MANUAL_MAP_PATH,
        help="Optional YAML map for reviewed old chunk IDs that OCR chunking changed too much for automatic matching.",
    )
    args = parser.parse_args(argv)

    old_chunks = load_jsonl(args.old_chunks)
    new_chunks = load_jsonl(args.new_chunks)
    metadata = load_validity_metadata(args.metadata)
    manual_map = {}
    if args.manual_map and args.manual_map.exists():
        raw_manual = yaml.safe_load(args.manual_map.read_text(encoding="utf-8")) or {}
        manual_map = raw_manual.get("chunk_id_map") or {}
    mapping = extend_mapping_for_metadata_ids(build_chunk_mapping(old_chunks, new_chunks), metadata, new_chunks, manual_map)
    migrated, report = migrate_metadata(metadata, mapping, new_chunks)
    write_yaml(args.out_metadata, migrated)
    write_json(args.out_report_json, report)
    write_markdown(args.out_report_md, report)
    print(
        json.dumps(
            {
                "out_metadata": str(args.out_metadata),
                "out_report_json": str(args.out_report_json),
                "chunk_overrides_migrated": report["chunk_overrides_migrated_total"],
                "chunk_overrides_old": report["chunk_overrides_old_total"],
                "reference_issues": len(report["reference_issues"]),
                "validate_validity_references": report["validate_validity_references"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
