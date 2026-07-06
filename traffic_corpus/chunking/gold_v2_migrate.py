"""Convert Gold v2 cases into retrieval hardening gold cases."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml

DEFAULT_GOLD_PATHS = [Path("evals/gold/dev.yaml"), Path("evals/gold/validation.yaml")]
DEFAULT_CHUNKS_PATH = Path("data/laws/preprocessed/_runs/ocr_auto_duel_vie_validity_chunks/corpus_v1_chunks.jsonl")
DEFAULT_OUT_PATH = Path("tests/fixtures/retrieval-bm25-hardening-gold-v2-dev-validation.yaml")
DEFAULT_REPORT_JSON = Path("data/laws/eval/retrieval_bm25_hardening/gold_v2_migration_report.json")
DEFAULT_REPORT_MD = Path("data/laws/eval/retrieval_bm25_hardening/gold_v2_migration_report.md")

DOC_QUERY_ALIASES = {
    "ND-168-2024": "168/2024",
    "ND-165-2024": "165/2024",
    "ND-238-2026": "238/2026",
    "ND-241-2026": "241/2026",
    "TT-47-2024-BGTVT": "47/2024",
    "TT-65-2024-BCA": "65/2024",
    "TT-79-2024-BCA": "79/2024",
    "TT-105-2026-BCA": "105/2026",
    "LAW-TTATGTDB-2024": "36/2024",
    "LAW-DUONGBO-2024": "35/2024",
}


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _load_cases(paths: list[Path]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for path in paths:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for case in raw.get("cases") or []:
            row = dict(case)
            row["_source_path"] = str(path)
            cases.append(row)
    return cases


def _num(value: Any) -> str | None:
    match = re.search(r"\d+", str(value or ""))
    return match.group(0) if match else None


def _norm_point(value: Any) -> str | None:
    if value is None:
        return None
    point = str(value).lower().replace("đ", "d")
    return "d" if point == "dd" else point


def location_from_chunk(chunk: dict[str, Any]) -> dict[str, str | None]:
    path = chunk.get("article_path") or {}
    return {
        "doc_id": chunk.get("doc_id"),
        "article": _num(path.get("article")),
        "clause": str(path.get("clause")) if path.get("clause") is not None else None,
        "point": _norm_point(path.get("point")),
    }


def location_from_chunk_id(chunk_id: str) -> dict[str, str | None]:
    return {
        "doc_id": chunk_id.split("::", 1)[0],
        "article": _group(r"::dieu_(\d+)", chunk_id),
        "clause": _group(r"::khoan_(\d+)", chunk_id),
        "point": _norm_point(_group(r"::diem_([a-z]+)", chunk_id)),
    }


def _group(pattern: str, value: str) -> str | None:
    match = re.search(pattern, value)
    return match.group(1) if match else None


def _location_key(location: dict[str, str | None]) -> tuple[str | None, str | None, str | None, str | None]:
    return (location.get("doc_id"), location.get("article"), location.get("clause"), location.get("point"))


def _location_for_output(location: dict[str, str | None]) -> dict[str, str]:
    return {key: value for key, value in location.items() if value is not None}


def build_chunk_lookup(chunks: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[tuple[str | None, str | None, str | None, str | None], list[dict[str, Any]]]]:
    by_id = {str(chunk["chunk_id"]): chunk for chunk in chunks}
    by_location: dict[tuple[str | None, str | None, str | None, str | None], list[dict[str, Any]]] = defaultdict(list)
    for chunk in chunks:
        by_location[_location_key(location_from_chunk(chunk))].append(chunk)
    return by_id, by_location


def map_chunk_id(
    chunk_id: str,
    chunks_by_id: dict[str, dict[str, Any]],
    chunks_by_location: dict[tuple[str | None, str | None, str | None, str | None], list[dict[str, Any]]],
) -> dict[str, Any]:
    if chunk_id in chunks_by_id:
        return {"old_chunk_id": chunk_id, "new_chunk_id": chunk_id, "method": "exact"}
    location = location_from_chunk_id(chunk_id)
    candidates = chunks_by_location.get(_location_key(location), [])
    if len(candidates) == 1:
        return {"old_chunk_id": chunk_id, "new_chunk_id": candidates[0]["chunk_id"], "method": "canonical_location", "location": _location_for_output(location)}
    return {
        "old_chunk_id": chunk_id,
        "new_chunk_id": None,
        "method": "unmapped",
        "location": _location_for_output(location),
        "candidate_count": len(candidates),
        "candidate_chunk_ids": [candidate.get("chunk_id") for candidate in candidates[:10]],
    }


def _case_type(case: dict[str, Any], mapped_chunks: list[dict[str, Any]]) -> str:
    reasoning = str(case.get("reasoning_type") or "")
    domain = str(case.get("domain") or "")
    if reasoning == "temporal" or domain.startswith("validity_") or "validity" in domain:
        return "validity_lookup"
    if any((chunk.get("validity") or {}).get("amends") for chunk in mapped_chunks):
        return "amendment_mapping_lookup"
    return "natural_scenario_lookup"


def _expected_validity(case_type: str, chunk: dict[str, Any]) -> dict[str, Any] | None:
    if case_type != "validity_lookup":
        return None
    validity = chunk.get("validity") or {}
    expected = {
        "status_hint": chunk.get("status_hint") or validity.get("status_hint"),
        "effective_date": chunk.get("effective_date"),
        "effective_date_verified": chunk.get("effective_date_verified"),
    }
    conditional = chunk.get("conditional_validity") or validity.get("conditional_validity") or {}
    if conditional.get("special_case") is not None:
        expected["conditional_special_case"] = bool(conditional.get("special_case"))
    return {key: value for key, value in expected.items() if value is not None}


def exact_query_for_location(location: dict[str, str | None]) -> str | None:
    if not location.get("doc_id") or not location.get("article"):
        return None
    parts = []
    if location.get("point"):
        parts.extend(["diem", str(location["point"])])
    if location.get("clause"):
        parts.extend(["khoan", str(location["clause"])])
    parts.extend(["Dieu", str(location["article"]), DOC_QUERY_ALIASES.get(str(location["doc_id"]), str(location["doc_id"]))])
    return " ".join(parts)


def convert_cases(
    cases: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    *,
    include_exact_citations: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    chunks_by_id, chunks_by_location = build_chunk_lookup(chunks)
    converted: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    remaps: list[dict[str, Any]] = []
    source_cases_converted = 0
    for case in cases:
        relevant = [str(chunk_id) for chunk_id in case.get("relevant_chunk_ids") or []]
        if not case.get("answerable") or not relevant:
            skipped.append({"id": case.get("id"), "reason": "not_retrieval_eligible", "answerable": case.get("answerable")})
            continue
        mapped_rows = [map_chunk_id(chunk_id, chunks_by_id, chunks_by_location) for chunk_id in relevant]
        unmapped = [row for row in mapped_rows if not row.get("new_chunk_id")]
        if unmapped:
            skipped.append({"id": case.get("id"), "reason": "unmapped_chunk_ids", "unmapped": unmapped})
            continue
        new_ids = list(dict.fromkeys(str(row["new_chunk_id"]) for row in mapped_rows))
        mapped_chunks = [chunks_by_id[chunk_id] for chunk_id in new_ids]
        case_type = _case_type(case, mapped_chunks)
        first_chunk = mapped_chunks[0]
        item: dict[str, Any] = {
            "id": f"gqv2_{case['split']}_{case['id']}",
            "type": case_type,
            "query": case.get("question"),
            "query_date": str(case.get("as_of_date") or "2026-07-06"),
            "expected_doc_ids": case.get("expected_doc_ids") or [],
            "accepted_chunk_ids": new_ids,
            "expected_location": _location_for_output(location_from_chunk(first_chunk)),
            "tags": [
                f"gold_v2_{case.get('split')}",
                str(case.get("domain") or "unknown_domain"),
                str(case.get("reasoning_type") or "unknown_reasoning"),
            ],
            "source_case_id": case.get("id"),
            "source_split": case.get("split"),
            "source_path": case.get("_source_path"),
            "domain": case.get("domain"),
            "reasoning_type": case.get("reasoning_type"),
            "difficulty": case.get("difficulty"),
            "migration_note": "Derived from Gold v2 for OCR validity retrieval hardening; source gold files are unchanged.",
        }
        if len(new_ids) == 1:
            item["expected_chunk_id"] = new_ids[0]
            item.pop("accepted_chunk_ids", None)
        if case_type == "amendment_mapping_lookup":
            item["expected_relation_type"] = "amends"
        expected_validity = _expected_validity(case_type, first_chunk)
        if expected_validity:
            item["expected_validity"] = expected_validity
        changed = [row for row in mapped_rows if row["method"] != "exact"]
        if changed:
            item["chunk_id_migration"] = changed
            remaps.extend(changed)
        converted.append(item)
        source_cases_converted += 1
        if include_exact_citations:
            for chunk in mapped_chunks:
                location = location_from_chunk(chunk)
                exact_query = exact_query_for_location(location)
                if not exact_query:
                    continue
                converted.append(
                    {
                        "id": f"gqv2_{case['split']}_{case['id']}__exact__{chunk['chunk_id']}",
                        "type": "exact_citation_lookup",
                        "query": exact_query,
                        "query_date": str(case.get("as_of_date") or "2026-07-06"),
                        "expected_chunk_id": chunk["chunk_id"],
                        "expected_location": _location_for_output(location),
                        "tags": [
                            f"gold_v2_{case.get('split')}",
                            "exact_citation",
                            str(case.get("domain") or "unknown_domain"),
                            str(case.get("reasoning_type") or "unknown_reasoning"),
                        ],
                        "source_case_id": case.get("id"),
                        "source_split": case.get("split"),
                        "source_path": case.get("_source_path"),
                        "domain": case.get("domain"),
                        "reasoning_type": case.get("reasoning_type"),
                        "difficulty": case.get("difficulty"),
                        "migration_note": "Exact citation case derived from Gold v2 relevant_chunk_ids; source gold files are unchanged.",
                    }
                )
    report = {
        "input_cases": len(cases),
        "source_cases_converted": source_cases_converted,
        "emitted_cases": len(converted),
        "converted_cases": len(converted),
        "skipped_cases": len(skipped),
        "skipped": skipped,
        "remapped_chunk_refs": len(remaps),
        "remaps": remaps,
        "include_exact_citations": include_exact_citations,
        "by_type": dict(Counter(case["type"] for case in converted)),
        "by_split": dict(Counter(case["source_split"] for case in converted)),
        "by_reasoning_type": dict(Counter(str(case.get("reasoning_type")) for case in converted)),
        "by_domain": dict(Counter(str(case.get("domain")) for case in converted)),
    }
    return converted, report


def write_outputs(cases: list[dict[str, Any]], report: dict[str, Any], out_path: Path, report_json: Path, report_md: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "description": "Derived Gold v2 retrieval hardening set for the OCR validity corpus.",
        "source": "evals/gold dev/validation by default; generated by traffic_corpus.chunking.gold_v2_migrate",
        "cases": cases,
    }
    out_path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    report_json.parent.mkdir(parents=True, exist_ok=True)
    report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    lines = [
        "# Gold v2 to retrieval hardening migration",
        "",
        f"- Input cases: `{report['input_cases']}`",
        f"- Source cases converted: `{report['source_cases_converted']}`",
        f"- Emitted cases: `{report['emitted_cases']}`",
        f"- Skipped cases: `{report['skipped_cases']}`",
        f"- Remapped chunk refs: `{report['remapped_chunk_refs']}`",
        "",
        "## By Type",
        "",
    ]
    lines.extend(f"- `{key}`: `{value}`" for key, value in sorted(report["by_type"].items()))
    lines.extend(["", "## Skipped", ""])
    if report["skipped"]:
        lines.extend(f"- `{row.get('id')}`: `{row.get('reason')}`" for row in report["skipped"][:50])
    else:
        lines.append("No skipped cases.")
    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Convert Gold v2 YAML cases into retrieval hardening YAML.")
    parser.add_argument("--gold", type=Path, nargs="+", default=DEFAULT_GOLD_PATHS)
    parser.add_argument("--chunks", type=Path, default=DEFAULT_CHUNKS_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--report-json", type=Path, default=DEFAULT_REPORT_JSON)
    parser.add_argument("--report-md", type=Path, default=DEFAULT_REPORT_MD)
    parser.add_argument("--no-exact-citations", action="store_true", help="Do not emit exact_citation_lookup cases derived from relevant chunks.")
    args = parser.parse_args(argv)
    cases = _load_cases(args.gold)
    chunks = _load_jsonl(args.chunks)
    converted, report = convert_cases(cases, chunks, include_exact_citations=not args.no_exact_citations)
    report["gold_paths"] = [str(path) for path in args.gold]
    report["chunks_path"] = str(args.chunks)
    report["out_path"] = str(args.out)
    write_outputs(converted, report, args.out, args.report_json, args.report_md)
    print(
        json.dumps(
            {key: report[key] for key in ("input_cases", "source_cases_converted", "emitted_cases", "skipped_cases", "remapped_chunk_refs", "by_type")},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
