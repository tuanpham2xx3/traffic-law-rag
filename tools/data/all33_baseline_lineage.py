"""Recover baseline training lineage from the original pinned Colab bundle.

Protected validation/test files are parsed only for chunk identifiers. Their
questions, facts and passage texts are never written into this audit report.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage

EXPECTED_MODEL = "6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052"
REMOTE = "getlink:TRAIN_COLAB/traffic-rag-reranker-v2"


def canonical_family(chunk_id: str) -> str:
    parts = chunk_id.split("::")
    doc_part = parts[1] if parts[0] == "table" and len(parts) > 1 else parts[0]
    doc = re.sub(r"-(?:PART|P)\d+$", "", doc_part, flags=re.I)
    locator = next((part for part in parts[1:] if re.fullmatch(r"dieu_\d+[a-zđ]?|phu_luc_[a-z0-9_]+", part, re.I)), None)
    if not locator:
        raise ValueError(f"baseline_chunk_legal_family_unresolved:{chunk_id}")
    return f"{doc}::{locator}"


def consumed_chunks(rows: list[dict], role: str, *, fallback_unlocated: bool = False) -> list[dict]:
    records = []
    for row in rows:
        if not isinstance(row.get("positive"), dict):
            raise ValueError(f"missing_baseline_positive:{row.get('id')}")
        positives = [row["positive"], *row.get("additional_positives", [])]
        negatives = row.get("hard_negatives", [])
        for label, values in (("positive", positives), ("negative", negatives)):
            for item in values:
                cid = item.get("chunk_id")
                if not isinstance(cid, str) or not cid:
                    raise ValueError(f"missing_baseline_chunk_id:{row.get('id')}")
                try:
                    family = canonical_family(cid)
                    location_status = "exact_chunk_family"
                except ValueError:
                    if not fallback_unlocated:
                        raise
                    parts = cid.split("::")
                    doc_part = parts[1] if parts[0] == "table" and len(parts) > 1 else parts[0]
                    doc = re.sub(r"-(?:PART|P)\d+$", "", doc_part, flags=re.I)
                    family = doc + "::unlocated_baseline_chunk"
                    location_status = "unlocated_chunk_requires_instrument_level_eval_protection"
                records.append({"case_id": row["id"], "role": role, "label": label,
                                "chunk_id": cid, "family": family, "location_status": location_status})
    return records


def remote_bytes(relpath: str) -> bytes:
    return subprocess.run(["rclone", "cat", f"{REMOTE}/{relpath}"], check=True, capture_output=True).stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "reports/all33-baseline-lineage-v1/raw")
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2-r4")
    parser.add_argument("--model", type=Path, default=Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/model-int8.onnx"))
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-baseline-lineage-v1/audit")
    args = parser.parse_args()
    manifest = json.loads((args.raw / "manifest.json").read_text(encoding="utf-8-sig"))
    raw_train, raw_chunks = (args.raw / "train.jsonl").read_bytes(), (args.raw / "chunks.jsonl").read_bytes()
    for name, raw in (("train.jsonl", raw_train), ("chunks.jsonl", raw_chunks)):
        if sha_bytes(raw) != manifest["sha256"][name]:
            raise ValueError(f"original_bundle_hash_mismatch:{name}")
    remote_stat = json.loads(subprocess.run(["rclone", "lsjson", f"{REMOTE}/output/onnx/model-int8.onnx", "--stat", "--hash"], check=True, capture_output=True).stdout)
    local_sha = sha_bytes(args.model.read_bytes())
    if local_sha != EXPECTED_MODEL or remote_stat.get("Hashes", {}).get("sha256") != EXPECTED_MODEL:
        raise ValueError("remote_and_local_baseline_model_hash_mismatch")
    notebook = json.loads((args.raw / "train_reranker.ipynb").read_text(encoding="utf-8-sig"))
    code = "\n".join("".join(cell.get("source", [])) for cell in notebook["cells"] if cell.get("cell_type") == "code")
    expected_contract = ['case["positive"]', 'case.get("additional_positives", [])', 'case["hard_negatives"]',
                         'train_dataset=train_ds', 'eval_dataset=validation_ds', 'load_best_model_at_end=True']
    if not all(fragment in code for fragment in expected_contract):
        raise ValueError("original_training_code_contract_requires_manual_review")
    train = [json.loads(line) for line in raw_train.decode("utf-8-sig").splitlines() if line.strip()]
    chunks = {row["chunk_id"]: row for row in (json.loads(line) for line in raw_chunks.decode("utf-8-sig").splitlines() if line.strip())}
    records = consumed_chunks(train, "train", fallback_unlocated=True)
    protected_metadata = []
    protected_hashes = {}
    for role in ("validation", "test"):
        raw = remote_bytes(f"bundle/{role}.jsonl")
        digest = sha_bytes(raw)
        if digest != manifest["sha256"][f"{role}.jsonl"]:
            raise ValueError(f"protected_bundle_hash_mismatch:{role}")
        rows = [json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
        protected_metadata.extend(consumed_chunks(rows, role, fallback_unlocated=True))
        protected_hashes[role] = {"sha256": digest, "case_count": len(rows), "questions_and_text_not_exported": True}
    unresolved = sorted({row["chunk_id"] for row in [*records, *protected_metadata] if row["chunk_id"] not in chunks})
    if unresolved:
        raise ValueError(f"baseline_chunk_lookup_missing:{unresolved[:5]}")
    train_families = {row["family"] for row in records}
    selection_families = {row["family"] for row in protected_metadata if row["role"] == "validation"}
    old_test_families = {row["family"] for row in protected_metadata if row["role"] == "test"}
    unlocated_train_docs = {row["family"].split("::")[0] for row in records if row["location_status"] != "exact_chunk_family"}
    unlocated_observed_docs = {row["family"].split("::")[0] for row in protected_metadata if row["location_status"] != "exact_chunk_family"}
    split = load_jsonl(args.base / "04-split/component-split.jsonl")
    overlaps = []
    for component in split:
        if component["split"] not in {"validation", "test"}:
            continue
        affected = (set(component["families"]) & (train_families | selection_families | old_test_families)) | {
            family for family in component["families"] if family.split("::")[0] in unlocated_train_docs | unlocated_observed_docs}
        for family in sorted(affected):
            overlaps.append({"component_id": component["component_id"], "proposed_split": component["split"], "family": family,
                             "baseline_training_seen": family in train_families or family.split("::")[0] in unlocated_train_docs,
                             "baseline_selection_seen": family in selection_families,
                             "baseline_old_test_observed": family in old_test_families,
                             "unlocated_chunk_instrument_protection": family.split("::")[0] in unlocated_train_docs | unlocated_observed_docs})
    summary = {"schema": "all33-baseline-colab-lineage-v1", "passed": True,
               "baseline_model_origin_hash_verified": True, "model_sha256": local_sha,
               "original_bundle_commit": manifest["git_commit"], "original_train_queries": len(train),
               "original_training_pairs": len(records), "training_pair_labels": dict(Counter(row["label"] for row in records)),
               "training_families": len(train_families), "selection_families": len(selection_families),
               "unlocated_baseline_train_instruments": sorted(unlocated_train_docs),
               "unlocated_baseline_observed_instruments": sorted(unlocated_observed_docs),
               "old_test_families": len(old_test_families), "protected_metadata_hashes": protected_hashes,
               "new_proposed_eval_family_overlap_rows": len(overlaps),
               "new_proposed_eval_training_family_overlaps": sum(row["baseline_training_seen"] for row in overlaps),
               "split_repair_required": bool(overlaps), "training_lineage_recovered": True,
               "authoring_authorized": False, "train_admitted": False,
               "limits": ["Verified original bundle and exact model bytes; this is artifact lineage, not signed execution attestation.",
                          "Validation selected the old model checkpoint; old test was previously observed.",
                          "The proposed new evaluation split must be repaired before it can be described as independent."]}
    write_stage(args.out, {"summary.json": summary, "remote-model-stat.json": remote_stat,
                          "baseline-train-chunks.jsonl": records, "baseline-protected-chunk-metadata.jsonl": protected_metadata,
                          "proposed-evaluation-overlaps.jsonl": overlaps},
                schema="all33-baseline-lineage-manifest-v1",
                inputs=[args.raw / name for name in ("manifest.json", "train.jsonl", "chunks.jsonl", "train_reranker.ipynb")] + [args.base / "04-split/component-split.jsonl", args.model, Path(__file__)], passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
