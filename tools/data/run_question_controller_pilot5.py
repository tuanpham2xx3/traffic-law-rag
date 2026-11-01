"""Create deterministic artifacts for the question-controller five-row pilot."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_contract import summarize_terminal_rows, verify_question_row
from tools.data.question_controller_v2_registry import build_registry, verify_registry
from tools.data.question_controller_v2_pilot5 import (
    PILOT_PINS, SOURCE_MD, PDF_EVIDENCE, TOKENIZER_SHA256,
    build_pilot_rows, build_unit_derivative, sha256_bytes,
)
from tools.data.question_controller_v2_pilot5_admission import (
    BLOCK_PATH, COMPONENT_PATH, GOLD_PATH, PROTECTED_PATH, SPLIT_PATH,
    build_admission_derivative,
)


TOKENIZER_PATH = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
OUTPUT_ROOT = Path("reports/question-pool-controller-v2")
UNIT_DIR = OUTPUT_ROOT / "bounded-ledger-r1"
PILOT_DIR = OUTPUT_ROOT / "pilot5-v1"


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
                   for row in rows).encode("utf-8")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _input_manifest(root: Path) -> dict[str, str]:
    paths = [
        "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl",
        "reports/unified37-merged100-v3/questions.jsonl",
        "reports/unified37-question-source-unit-proposals-v3/unit-proposals.jsonl",
        "reports/unified37-nd156-appendix-family-v1/candidate-corpus.jsonl",
        SPLIT_PATH, PROTECTED_PATH, COMPONENT_PATH, GOLD_PATH, BLOCK_PATH,
        *[path for path, _ in SOURCE_MD.values()],
    ]
    result = {Path(path).as_posix(): _sha(root / path) for path in paths}
    for pdf_path, _ in PDF_EVIDENCE.values():
        result[Path(pdf_path).as_posix()] = _sha(Path(pdf_path))
    result[TOKENIZER_PATH.as_posix()] = _sha(TOKENIZER_PATH)
    return dict(sorted(result.items()))


def generate(root: Path) -> dict[str, Any]:
    if sha256_bytes(TOKENIZER_PATH.read_bytes()) != TOKENIZER_SHA256:
        raise ValueError("tokenizer_hash_mismatch")
    units = build_unit_derivative(root)
    pilot_rows, migration_report = build_pilot_rows(root, units, tokenizer_path=TOKENIZER_PATH)
    final_rows, admission = build_admission_derivative(root, pilot_rows)
    contract_issues = {row["id"]: verify_question_row(row) for row in final_rows}
    if any(contract_issues.values()):
        raise ValueError(f"lifecycle_contract_failed:{contract_issues}")
    if len(final_rows) != 5 or [row["id"] for row in final_rows] != [qid for qid, _ in PILOT_PINS]:
        raise ValueError("pilot_question_set_mismatch")

    UNIT_DIR.mkdir(parents=True, exist_ok=True)
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    unit_file = UNIT_DIR / "units.derivative.jsonl"
    question_file = PILOT_DIR / "questions.gate-valid-not-admitted.jsonl"
    pre_admission_file = PILOT_DIR / "questions.migrated-pre-admission.jsonl"
    split_file = PILOT_DIR / "split-witnesses.jsonl"
    relation_file = PILOT_DIR / "relation-registry.json"
    protected_file = PILOT_DIR / "protected-scope-evidence.json"
    pair_file = PILOT_DIR / "pair384-audit.json"
    migration_report_file = PILOT_DIR / "migration-report.json"
    unit_file.write_bytes(_jsonl_bytes(units["new_units"]))
    question_file.write_bytes(_jsonl_bytes(final_rows))
    pre_admission_file.write_bytes(_jsonl_bytes(pilot_rows))
    migration_report_file.write_bytes(_json_bytes(migration_report))
    split_file.write_bytes(_jsonl_bytes(sorted(admission["split_index"].values(),
                                              key=lambda row: (row["question_id"], row["chunk_id"]))))
    relation_file.write_bytes(_json_bytes(admission["relation_registry"]))
    protected_file.write_bytes(_json_bytes(admission["protected_registry"]))
    pair_file.write_bytes(_json_bytes({"schema": "question-controller-pilot5-pair384-v1",
                                       "tokenizer_sha256": TOKENIZER_SHA256,
                                       "max_length": 384, "pair_mode": "query_passage",
                                       "rows": [{"id": row["id"], **row["pair384_audit"]}
                                                for row in final_rows]}))

    lifecycle = summarize_terminal_rows(final_rows)
    summary = {
        "schema": "question-controller-pilot5-summary-v1",
        "question_count": len(final_rows),
        "required_fact_count": sum(len(row["required_facts"]) for row in final_rows),
        "candidate_count": sum(len(row["candidates"]) for row in final_rows),
        "positive_count": sum(c["label"] == "positive" for row in final_rows for c in row["candidates"]),
        "negative_count": sum(c["label"] == "negative" for row in final_rows for c in row["candidates"]),
        "partial_count": sum(c["label"] == "partial" for row in final_rows for c in row["candidates"]),
        "source_valid": lifecycle["source_valid"], "gate_valid": lifecycle["gate_valid"],
        "train_admitted": lifecycle["train_admitted"], "blocked": lifecycle["blocked"],
        "blocker_counts": lifecycle["blocker_counts"],
        "pair384_max_tokens": max(row["pair384_audit"]["query_passage_tokens"] for row in final_rows),
        "pair384_all_quotes_visible": all(row["pair384_audit"]["passed"] for row in final_rows),
        "exact_split_candidate_witnesses": len(admission["split_index"]),
        "derived_appendix_split_witnesses": len(admission["report"]["derived_appendix_witnesses"]),
        "protected_source_groups": admission["report"]["protected_group_count"],
        "protected_groups_clear": admission["report"]["protected_clear_group_count"],
        "provider_calls": 0, "gold_test_text_opened": False,
        "current_controller_published": False,
        "source_edition_promoted": False,
        "status": "PILOT_5_OF_5_PRECONTROLLER_GATES_VALID",
        "limitations": [
            "These five rows satisfy source/unit/label/pair384/exact-split/protected gates but are not admitted to the active TRAIN set because the 100-row authoritative controller has not been published.",
            "The source Markdown editions remain unapproved; only the cited PDF page spans were visually checked.",
            "This is source fidelity for the cited provisions, not certification of current legal validity.",
        ],
    }
    summary_file = PILOT_DIR / "summary.json"
    summary_file.write_bytes(_json_bytes(summary))
    unit_manifest = {
        "schema": "question-controller-bounded-ledger-derivative-manifest-v1",
        "revision": "bounded-ledger-r1", "parent_ledger_sha256": units["parent_ledger_sha256"],
        "parent_unit_count": units["parent_unit_count"], "new_unit_count": len(units["new_units"]),
        "proposal_count": units["proposal_count"], "provider_calls": 0,
        "inputs": _input_manifest(root),
        "outputs": {"units.derivative.jsonl": _sha(unit_file)},
        "source_image_reviews": units["source_image_reviews"],
        "source_review_scope": units["source_review_scope"],
    }
    (UNIT_DIR / "manifest.json").write_bytes(_json_bytes(unit_manifest))
    pilot_manifest = {
        "schema": "question-controller-pilot5-manifest-v1",
        "revision": "pilot5-v1", "question_ids": [row["id"] for row in final_rows],
        "parent_question_hashes": {qid: sha for qid, sha in PILOT_PINS},
        "bounded_unit_manifest_sha256": _sha(UNIT_DIR / "manifest.json"),
        "inputs": _input_manifest(root),
        "outputs": {path.name: _sha(path) for path in [question_file, pre_admission_file, migration_report_file, split_file, relation_file,
                                                       protected_file, pair_file, summary_file]},
        "reviewer": "Codex /root", "provider_calls": 0, "gold_test_text_opened": False,
    }
    (PILOT_DIR / "manifest.json").write_bytes(_json_bytes(pilot_manifest))
    receipt = [
        "# Question Controller Pilot: five training-quality examples",
        "",
        "## Result",
        "",
        f"{summary['gate_valid']}/5 rows pass the pre-controller source, unit, label, pair-384, exact split and protected-scope gates. Actual active TRAIN admission: {summary['train_admitted']}/5 because the authoritative 100-row controller has not yet been published.",
        "",
        f"Required facts: {summary['required_fact_count']}; candidate labels: {summary['positive_count']} positive and {summary['negative_count']} negative; max encoded query-passage length: {summary['pair384_max_tokens']}/384 tokens.",
        "",
        "## Corrections and evidence",
        "",
        "- ND-156 question `unified37-pilot-b01-003`: PDF physical page 3 shows `kể từ`; the source Markdown OCR says `kế từ`. The parent is unchanged; only this derivative passage and unit quote are corrected and page-image evidence is pinned.",
        "- ND-156 question `unified37-b02-a-030`: positive re-bound from the parser's false Điều 29 family to Phụ lục I, Ghi chú 1, PDF physical page 17 (printed page 4). The former negative is re-bound from Điều 29 to Phụ lục IV, physical page 34.",
        "- Appendix I/IV have no matching exact chunk rows in the parent split file. New exact witness rows are derived in this pilot revision from the document's uniform `source-doc-group::ND-156-2024` TRAIN assignment; source group split parent and both Gold/source-block registries are pinned. The split parent remains unchanged.",
        "- Other reviewed PDF pages: ND-156 physical page 3; ND-184 physical page 46; ND-67 physical pages 5–6. Only those question source spans were visually verified; no source edition was promoted.",
        "",
        "## Training use boundary",
        "",
        "These rows are gate-valid pilot examples, not active TRAIN rows. Do not feed them into the training loader until Task 6 migrates the full 100-row set and Task 7 publishes the single authoritative controller. No current-law validity claim is made.",
        "",
        "Provider calls: 0. Gold/test question text opened: no.",
        "",
        "See `summary.json` and `manifest.json` for counts and SHA-256 pins.",
    ]
    (PILOT_DIR / "receipt.md").write_text("\n".join(receipt) + "\n", encoding="utf-8")
    pilot_manifest["outputs"]["receipt.md"] = _sha(PILOT_DIR / "receipt.md")
    (PILOT_DIR / "manifest.json").write_bytes(_json_bytes(pilot_manifest))

    base_registry_path = OUTPUT_ROOT / "artifact-registry-v1/registry.json"
    base_registry = json.loads(base_registry_path.read_text(encoding="utf-8"))
    registry_entries = list(base_registry["entries"])
    registry_entries.append({"artifact_path": base_registry_path.as_posix(),
                             "role": "registry_parent", "status": "IMMUTABLE_PARENT",
                             "reason": "Artifact registry v1 is retained unchanged."})
    for path, role in [
        (UNIT_DIR / "units.derivative.jsonl", "bounded_unit_derivative"),
        (UNIT_DIR / "manifest.json", "bounded_unit_derivative_manifest"),
        (PILOT_DIR / "questions.gate-valid-not-admitted.jsonl", "pilot_question_rows"),
        (PILOT_DIR / "questions.migrated-pre-admission.jsonl", "pilot_migrated_question_rows"),
        (PILOT_DIR / "migration-report.json", "pilot_migration_report"),
        (PILOT_DIR / "split-witnesses.jsonl", "pilot_exact_split_witnesses"),
        (PILOT_DIR / "relation-registry.json", "pilot_relation_registry"),
        (PILOT_DIR / "protected-scope-evidence.json", "pilot_protected_scope_evidence"),
        (PILOT_DIR / "pair384-audit.json", "pilot_pair384_audit"),
        (PILOT_DIR / "summary.json", "pilot_summary"),
        (PILOT_DIR / "receipt.md", "pilot_receipt"),
        (PILOT_DIR / "manifest.json", "pilot_manifest"),
    ]:
        registry_entries.append({"artifact_path": path.as_posix(), "role": role,
                                 "status": "DERIVATIVE",
                                 "reason": "Five-row pilot only; not current TRAIN controller admission."})
    registry = build_registry(registry_entries, root=root)
    registry_dir = OUTPUT_ROOT / "artifact-registry-pilot5-v1"
    registry_dir.mkdir(parents=True, exist_ok=True)
    registry_path = registry_dir / "registry.json"
    registry_path.write_bytes(_json_bytes(registry))
    registry_manifest = {
        "schema": "question-controller-artifact-registry-manifest-v1",
        "revision": "artifact-registry-pilot5-v1", "current_controller_count": 0,
        "parent_registry_sha256": _sha(base_registry_path),
        "registry_sha256": _sha(registry_path),
        "pilot_manifest_sha256": _sha(PILOT_DIR / "manifest.json"),
        "provider_calls": 0,
    }
    (registry_dir / "manifest.json").write_bytes(_json_bytes(registry_manifest))
    verification = verify_registry(registry_path, root=root)
    if not verification["verified"] or verification["current_controller_count"] != 0:
        raise ValueError(f"pilot_registry_verification_failed:{verification}")
    return summary


def main() -> None:
    summary = generate(Path.cwd())
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
