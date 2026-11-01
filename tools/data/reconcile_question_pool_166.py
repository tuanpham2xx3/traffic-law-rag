"""Read-only reconciliation of current V72 decisions and the merged100 draft.

This report does not admit questions to TRAIN, alter any controller, or open
Gold/test question text. It checks file pins and records coverage/evaluation
blockers for the next dataset checkpoint.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from tools.eval.verify_question_pilot50 import canonical_hash, digest

ROOT = Path(__file__).resolve().parents[2]
V72 = ROOT / "reports/question-pool-label-token-split-v72"
COVERAGE = ROOT / "reports/question-pool-coverage-stage-v1"
MERGED = ROOT / "reports/unified37-merged100-v3"
VALIDATION = ROOT / "reports/question-pool-train-v1-independent-validation40-preflight-v2"
BASELINE = ROOT / "reports/question-pool-train-v1-independent-validation40-baseline-v2"
OUT = ROOT / "reports/unified37-question-reconciliation-166-v1"


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def verify_outputs(directory: Path, manifest_name: str, output_key: str = "outputs") -> dict:
    manifest = read_json(directory / manifest_name)
    verified = []
    for rel, expected in manifest.get(output_key, {}).items():
        path = directory / rel
        require(path.is_file() and digest(path) == expected, f"manifest_output_drift:{path}")
        verified.append({"path": path.relative_to(ROOT).as_posix(), "sha256": expected})
    return {"manifest": (directory / manifest_name).relative_to(ROOT).as_posix(),
            "manifest_sha256": digest(directory / manifest_name), "outputs_verified": len(verified),
            "outputs": verified}


def build_unit_index(units: list[dict]) -> tuple[dict, dict]:
    by_chunk_family: dict[tuple[str, str], dict[str, dict]] = defaultdict(dict)
    by_quote_family: dict[tuple[str, str], dict[str, dict]] = defaultdict(dict)
    for unit in units:
        by_quote_family[(unit["quote_sha256"], unit["canonical_family"])][unit["stable_unit_id"]] = unit
        for source in unit.get("source_records", []):
            chunk = source.get("chunk_id")
            if chunk:
                by_chunk_family[(chunk, unit["canonical_family"])][unit["stable_unit_id"]] = unit
    return by_chunk_family, by_quote_family


def candidate_crosswalk(question: dict, by_chunk: dict, by_quote: dict) -> dict:
    positives = [c for c in question["candidates"] if c["label"] == "positive"]
    require(len(positives) == 1 and len(question["required_facts"]) == 1,
            "crosswalk_expected_one_positive_one_fact:" + question["id"])
    positive = positives[0]
    fact = question["required_facts"][0]
    family = positive["canonical_family"]
    chunk_units = list(by_chunk.get((positive["chunk_id"], family), {}).values())
    quote_sha = hashlib.sha256(fact["source_quote"].encode("utf-8")).hexdigest()
    quote_units = list(by_quote.get((quote_sha, family), {}).values())
    if not chunk_units:
        disposition = "NO_BOUNDED_UNIT_FOR_SELECTED_CHUNK_GAP_PROPOSAL"
    elif len(quote_units) == 1:
        disposition = "EXACT_QUOTE_UNIT_CANDIDATE_REQUIRES_FACT_SCOPE_REVIEW"
    elif len(quote_units) > 1:
        disposition = "MULTIPLE_EXACT_QUOTE_UNITS_REQUIRES_DISAMBIGUATION"
    elif len(chunk_units) == 1:
        disposition = "CHUNK_UNIT_LINK_ONLY_QUOTE_MAPPING_REVIEW_REQUIRED"
    else:
        disposition = "MULTI_UNIT_CHUNK_REQUIRES_FACT_MAPPING_REVIEW"
    return {
        "question_id": question["id"],
        "question_sha256": canonical_hash(question),
        "positive_chunk_id": positive["chunk_id"],
        "canonical_family": family,
        "source_relative_candidate_eligible": question.get("source_relative_candidate_eligible") is True,
        "global_train_admitted": question.get("train_admitted") is True,
        "selected_chunk_unit_ids": sorted(u["stable_unit_id"] for u in chunk_units),
        "exact_quote_unit_ids": sorted(u["stable_unit_id"] for u in quote_units),
        "exact_quote_hash": quote_sha,
        "unit_crosswalk_disposition": disposition,
        "linked_unit_dispositions": sorted({u["semantic_disposition"] for u in chunk_units}),
        "coverage_mapping_certified": False,
        "provider_calls": 0,
    }


def build(output: Path = OUT) -> dict:
    require(not output.exists(), "immutable_output_exists")

    merged_manifest = read_json(MERGED / "manifest.json")
    for pin in merged_manifest["artifacts"]:
        path = MERGED / pin["path"]
        require(path.is_file() and digest(path) == pin["sha256"], "merged100_artifact_drift:" + pin["path"])
    for pin in merged_manifest["input_questions"]:
        path = ROOT / pin["path"]
        require(path.is_file() and digest(path) == pin["sha256"], "merged100_parent_drift:" + pin["path"])

    v72_manifest = read_json(V72 / "manifest-v72.json")
    v72_decisions_path = V72 / "combined-decisions-v72.jsonl"
    require(v72_manifest["outputs"].get(v72_decisions_path.name) == digest(v72_decisions_path), "v72_decision_manifest_drift")
    v72_summary = read_json(V72 / "summary-v72.json")
    v72_status = read_json(V72 / "status-v72.json")
    controller_rows = read_jsonl(v72_decisions_path)
    current = [r for r in controller_rows if r.get("decision") == "train"]
    current_ids = {r["id"] for r in current}
    require(len(current) == len(current_ids) == 66, "v72_current_membership_not_66")
    require(v72_summary["controller_train_ready"] is False and v72_status["train_ready"] is False,
            "unexpected_v72_readiness_change")

    coverage_manifest = read_json(COVERAGE / "manifest.json")
    for rel, expected in coverage_manifest["outputs"].items():
        path = COVERAGE / rel
        require(path.is_file() and digest(path) == expected, "coverage_stage_drift:" + rel)
    coverage_summary = read_json(COVERAGE / "summary.json")
    fact_mappings = read_jsonl(COVERAGE / "question-fact-unit-mapping.jsonl")
    noncovered = [r for r in fact_mappings if r["mapping_status"] != "covered"]
    noncovered_by_id = defaultdict(Counter)
    for row in noncovered:
        noncovered_by_id[row["question_id"]][row["mapping_status"]] += 1
    require({r["question_id"] for r in fact_mappings} == current_ids, "coverage_mapping_membership_drift")
    require(len(fact_mappings) == 96, "coverage_mapping_fact_count_drift")

    units = read_jsonl(COVERAGE / "coverage-by-unit.jsonl")
    by_chunk, by_quote = build_unit_index(units)
    merged_questions = read_jsonl(MERGED / "questions.jsonl")
    merged_ids = {q["id"] for q in merged_questions}
    require(len(merged_questions) == len(merged_ids) == 100, "merged100_membership_drift")
    require(not (current_ids & merged_ids), "v72_merged100_id_overlap")
    crosswalk = [candidate_crosswalk(q, by_chunk, by_quote) for q in merged_questions]
    crosswalk_counts = Counter(x["unit_crosswalk_disposition"] for x in crosswalk)

    validation_manifest = verify_outputs(VALIDATION, "manifest.json")
    validation_summary = read_json(VALIDATION / "summary.json")
    require(validation_summary["gate"] == "PASS_INDEPENDENT_VALIDATION40_PREFLIGHT", "validation40_preflight_not_pass")
    baseline_manifest = verify_outputs(BASELINE, "manifest.json")
    baseline_summary = read_json(BASELINE / "summary.json")
    selection = read_json(BASELINE / "selection-contract.json")
    require(selection["candidate_selection_allowed"] is False and
            selection["feasibility_gate"] == "STOP_NOT_MET_VALIDATION_HEADROOM", "validation_headroom_status_changed")

    # This checks path names only. No Gold/test question rows or text are opened.
    independent_test40_paths = sorted(
        p.relative_to(ROOT).as_posix() for p in (ROOT / "reports").rglob("*")
        if p.is_dir() and "independent-test40" in p.name.casefold()
    )

    status_rows = []
    for row in current:
        status_rows.append({
            "question_id": row["id"], "membership": "CURRENT_V72_TRAIN_DECISION",
            "controller_decision_sha256": row["row_sha256"],
            "proof_path": row.get("proof", {}).get("path"), "proof_sha256": row.get("proof", {}).get("sha256"),
            "coverage_mapping_issues": dict(noncovered_by_id.get(row["id"], {})),
            "global_train_controller_ready": False, "provider_calls": 0,
        })
    for q, x in zip(merged_questions, crosswalk):
        status_rows.append({
            "question_id": q["id"], "membership": "MERGED100_SOURCE_RELATIVE_CANDIDATE",
            "question_sha256": canonical_hash(q), "positive_chunk_id": x["positive_chunk_id"],
            "canonical_family": x["canonical_family"], "unit_crosswalk_disposition": x["unit_crosswalk_disposition"],
            "global_train_admitted": False, "provider_calls": 0,
        })
    require(len(status_rows) == 166 and len({r["question_id"] for r in status_rows}) == 166,
            "combined_question_membership_not_166_unique")

    output.mkdir(parents=True)
    write_jsonl(output / "question-status.jsonl", status_rows)
    write_jsonl(output / "merged100-bounded-unit-crosswalk.jsonl", crosswalk)
    inputs = [
        {"path": "reports/question-pool-label-token-split-v72/manifest-v72.json", "sha256": digest(V72 / "manifest-v72.json")},
        {"path": "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl", "sha256": digest(v72_decisions_path)},
        {"path": "reports/question-pool-label-token-split-v72/summary-v72.json", "sha256": digest(V72 / "summary-v72.json")},
        {"path": "reports/question-pool-coverage-stage-v1/manifest.json", "sha256": digest(COVERAGE / "manifest.json")},
        {"path": "reports/question-pool-coverage-stage-v1/summary.json", "sha256": digest(COVERAGE / "summary.json")},
        {"path": "reports/question-pool-coverage-stage-v1/question-fact-unit-mapping.jsonl", "sha256": digest(COVERAGE / "question-fact-unit-mapping.jsonl")},
        {"path": "reports/question-pool-coverage-stage-v1/coverage-by-unit.jsonl", "sha256": digest(COVERAGE / "coverage-by-unit.jsonl")},
        {"path": "reports/unified37-merged100-v3/manifest.json", "sha256": digest(MERGED / "manifest.json")},
        {"path": "reports/question-pool-train-v1-independent-validation40-preflight-v2/manifest.json", "sha256": digest(VALIDATION / "manifest.json")},
        {"path": "reports/question-pool-train-v1-independent-validation40-baseline-v2/manifest.json", "sha256": digest(BASELINE / "manifest.json")},
        {"path": "reports/question-pool-train-v1-independent-validation40-baseline-v2/selection-contract.json", "sha256": digest(BASELINE / "selection-contract.json")},
    ]
    summary = {
        "schema": "unified37-question-reconciliation-166-v1",
        "gate": "PENDING_NOT_TRAIN_READY",
        "current_v72_train_decisions": len(current),
        "merged100_source_relative_candidates": len(merged_questions),
        "merged100_ids_distinct_from_v72": len(merged_ids - current_ids),
        "combined_unique_question_ids": len(status_rows),
        "current_v72_controller_train_ready": False,
        "current_v72_required_fact_mapping": coverage_summary["question_coverage"]["mapping_status_counts"],
        "current_v72_affected_question_ids": sorted(noncovered_by_id),
        "merged100_bounded_unit_crosswalk_counts": dict(crosswalk_counts),
        "merged100_crosswalk_is_semantic_admission": False,
        "merged100_global_train_admitted": False,
        "validation40_preflight_gate": validation_summary["gate"],
        "validation40_candidate_model_selection_gate": selection["feasibility_gate"],
        "validation40_baseline_conditional_ndcg10": baseline_summary["conditional_reranking_top10"]["ndcg"],
        "validation40_candidate_selection_allowed": selection["candidate_selection_allowed"],
        "independent_test40_artifact_paths_found_by_name_only": independent_test40_paths,
        "gold_test_question_text_opened": False,
        "provider_calls": 0,
        "whole_corpus_denominator_verified": False,
        "blockers": [
            "V72 coverage ledger still has two fact-revision-pending mappings and two bounded-inventory gaps across affected questions.",
            "Merged100 bounded-ledger crosswalk requires semantic adjudication; chunk/quote hashes are only mapping signals, not admission proof.",
            "Validation40 is at a ceiling; the locked +0.02 nDCG target is mathematically above 1.0, so model selection is blocked without a new independent validation design.",
            "No dedicated independent-test40 artifact was found by directory name; sealed Gold/test content was not opened.",
        ],
        "next_locked_action": "Resolve fact/unit mappings with source-bound revisions and independent review; create a harder source-group-disjoint validation40 and independent test40 from allowed sources while preserving sealed Gold/test; only then revalidate/admit TRAIN and measure the 200-question capacity.",
        "inputs": inputs,
    }
    write_json(output / "summary.json", summary)
    report = (
        "# Reconciliation V72 + merged100\n\n"
        "Kết quả: `PENDING_NOT_TRAIN_READY`. Có 66 quyết định TRAIN hiện hành trong V72 và 100 câu source-relative candidate không trùng ID; đây là 166 ID trước tái xác nhận, không phải 166 câu đã được nhận TRAIN.\n\n"
        "V72 còn 2 mapping cần sửa fact và 2 gap trong bounded ledger. Với merged100, ledger 613-unit chỉ được dùng làm crosswalk: chunk/quote trùng là dấu nối để rà, không tự chứng minh fact mapping. Chi tiết từng ID nằm trong JSONL, không chép lại nội dung protected.\n\n"
        "Validation40 qua preflight nguồn, nhưng baseline conditional nDCG@10 là 0.9815465; ngưỡng đã khóa +0.02 đòi 1.0015465, cao hơn tối đa 1.0. Vì vậy chưa có headroom cho chọn model. Không tìm thấy artifact độc lập tên `independent-test40` trong thư mục reports; chỉ kiểm tên đường dẫn. Không mở câu hỏi Gold/test.\n\n"
        "Không nhận thêm câu nào vào TRAIN. Việc kế tiếp là lập revision mapping có nguồn cho các gap, thiết kế validation40 khó hơn và test40 độc lập theo source group, rồi mới tái xét quota TRAIN 200.\n"
    )
    (output / "report.md").write_text(report, encoding="utf-8", newline="\n")
    manifest = {
        "schema": "unified37-question-reconciliation-166-manifest-v1",
        "gate": summary["gate"], "provider_calls": 0,
        "artifacts": [{"path": p.relative_to(output).as_posix(), "sha256": digest(p)}
                      for p in sorted(output.iterdir()) if p.is_file()],
        "inputs": inputs,
    }
    write_json(output / "manifest.json", manifest)
    return verify(output)


def verify(output: Path = OUT) -> dict:
    manifest = read_json(output / "manifest.json")
    for pin in manifest["artifacts"]:
        path = output / pin["path"]
        require(path.is_file() and digest(path) == pin["sha256"], "artifact_drift:" + pin["path"])
    for pin in manifest["inputs"]:
        path = ROOT / pin["path"]
        require(path.is_file() and digest(path) == pin["sha256"], "input_drift:" + pin["path"])
    rows = read_jsonl(output / "question-status.jsonl")
    require(len(rows) == len({x["question_id"] for x in rows}) == 166, "question_status_count")
    summary = read_json(output / "summary.json")
    require(summary["merged100_global_train_admitted"] is False and summary["gold_test_question_text_opened"] is False,
            "unsafe_status_flag")
    return {"gate": summary["gate"], "question_ids": len(rows), "artifact_hashes_verified": len(manifest["artifacts"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(verify(args.output) if args.verify else build(args.output), ensure_ascii=True, indent=2))
