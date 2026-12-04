"""Fail-closed verifier for reviews of all final/historical TRAIN negatives."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
PACKET_STAGE = V3 / "07-train-negative-exposure-screen-v1"
PACKETS_PATH = PACKET_STAGE / "candidate-packets.jsonl"
NEG_DIR = V3 / "07-train-negative-exposure-reviews"
POS_DIR = V3 / "07-train-exposure-reviews"
VERDICTS = {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE",
            "RELATED_DISTINCT_SCOPE", "NO_MATERIAL_OVERLAP", "UNCERTAIN"}


def has_encoding_damage(text: str) -> bool:
    return "\ufffd" in text or bool(re.search(r"\w\?\w|\?\?[A-Za-zÀ-ỹ]", text))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_or_write_stage(out: Path, result: dict, inputs: list[Path]) -> None:
    """Verify an existing immutable result; only create a stage when absent."""
    summary = {k: v for k, v in result.items() if k != "query_dispositions"}
    rows = result["query_dispositions"]
    if out.exists():
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        errors = []
        if manifest.get("passed") is not True:
            errors.append("existing_stage_not_passed")
        for item in manifest.get("files", []):
            path = out / item["path"]
            if not path.is_file() or sha(path) != item.get("sha256"):
                errors.append("existing_stage_file_hash:" + item["path"])
        try:
            saved_summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            saved_rows = load_jsonl(out / "query-dispositions.jsonl")
        except (OSError, json.JSONDecodeError):
            errors.append("existing_stage_payload_unreadable")
        else:
            if saved_summary != summary:
                errors.append("existing_stage_summary_differs_from_recomputed_result")
            if saved_rows != rows:
                errors.append("existing_stage_dispositions_differs_from_recomputed_result")
        if errors:
            raise ValueError("existing_immutable_stage_mismatch:" + ",".join(errors))
        print("existing immutable verification stage: hash and recomputed payload match")
        return
    write_stage(out, {"summary.json": summary, "query-dispositions.jsonl": rows},
                schema=result["schema"], inputs=inputs, passed=True)


def selected_review_paths(directory: Path, prefix: str, *, prefer_finals: bool) -> list[Path]:
    all_paths = sorted(p for p in directory.glob(prefix + "*.jsonl") if "-adjudication-" not in p.stem)
    if prefer_finals:
        finals = [p for p in all_paths if p.stem.startswith("reviewer-") and "-part" not in p.stem]
        if finals:
            corrected = {p.stem.split("-corrected", 1)[0]: p for p in finals if "-corrected" in p.stem}
            bases = [p for p in finals if "-corrected" not in p.stem]
            selected_finals = set(corrected.get(p.stem, p) for p in bases)
            selected_finals |= {p for base, p in corrected.items() if not any(x.stem == base for x in bases)}
            # A finished reviewer shard supersedes only that reviewer's batch
            # files. Other reviewers may still be completing their ranges.
            finished = set()
            for path in selected_finals:
                stem = path.stem.split("-corrected", 1)[0]
                if stem.startswith("reviewer-negative-"):
                    finished.add(stem.removeprefix("reviewer-negative-").split("-", 1)[0])
            batches = sorted(directory.glob("neg-*.jsonl"))
            batch_corrected = {p.stem.split("-corrected-", 1)[0]: p for p in batches if "-corrected-" in p.stem}
            batch_bases = [p for p in batches if "-corrected-" not in p.stem]
            selected_batches = set(batch_corrected.get(p.stem, p) for p in batch_bases)
            selected_batches |= {p for base, p in batch_corrected.items() if not any(x.stem == base for x in batch_bases)}
            selected_batches = {p for p in selected_batches
                                if p.stem.removeprefix("neg-").split("-", 1)[0] not in finished}
            return sorted(selected_finals | selected_batches)
    corrected = {}
    for p in all_paths:
        if "-corrected-" in p.stem:
            corrected[p.stem.split("-corrected-", 1)[0]] = p
    bases = [p for p in all_paths if "-corrected-" not in p.stem]
    chosen = [corrected.get(p.stem, p) for p in bases]
    chosen.extend(p for base, p in corrected.items() if not any(x.stem == base for x in bases))
    return sorted(set(chosen))


def _read_path(path_text: str) -> Path:
    rel = Path(path_text)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("unsafe_content_review_ref_path")
    path = ROOT / rel
    if not path.is_file():
        raise FileNotFoundError(f"content_review_ref_missing:{path_text}")
    return path


def verify(packets: list[dict], review_groups: list[list[dict]],
           reference_rows: dict[tuple[str, str, str], dict]) -> dict:
    expected = {(p["query_id"], c["candidate_id"]): c
                for p in packets for c in p["candidates"]}
    packet_by_query = {p["query_id"]: p for p in packets}
    receipts: dict[tuple[str, str], dict] = {}
    errors: list[str] = []
    for group in review_groups:
        for r in group:
            key = (r.get("query_id"), r.get("candidate_id"))
            if key not in expected:
                errors.append(f"unexpected_pair:{key}")
                continue
            if key in receipts:
                errors.append(f"duplicate_review:{key}")
                continue
            candidate = expected[key]
            query = packet_by_query[key[0]]
            if r.get("passage_sha256") != candidate.get("passage_sha256"):
                errors.append(f"passage_hash_mismatch:{key}")
            verdict = r.get("verdict")
            if verdict not in VERDICTS:
                errors.append(f"invalid_verdict:{key}")
            idxs = r.get("supported_eval_fact_indices")
            n = len(query["required_facts"])
            if (not isinstance(idxs, list) or any(type(i) is not int or i < 0 or i >= n for i in idxs)
                    or len(set(idxs)) != len(idxs)):
                errors.append(f"invalid_eval_fact_indices:{key}")
                idxs = []
            if verdict in {"NO_MATERIAL_OVERLAP", "RELATED_DISTINCT_SCOPE"} and idxs:
                errors.append(f"distinct_or_no_overlap_with_fact_support:{key}")
            if verdict == "POTENTIAL_FULL_EXPOSURE" and set(idxs) != set(range(n)):
                errors.append(f"full_exposure_missing_eval_fact:{key}")
            if verdict == "POTENTIAL_PARTIAL_EXPOSURE" and not idxs:
                errors.append(f"partial_exposure_without_fact_index:{key}")
            if not r.get("reason") or not r.get("reviewer"):
                errors.append(f"missing_review_provenance:{key}")
            if has_encoding_damage(str(r.get("reason") or "")):
                errors.append(f"review_reason_encoding_damage:{key}")
            if r.get("actual_content_read") is not True:
                errors.append(f"candidate_content_not_actually_read:{key}")

            ref = r.get("content_review_ref")
            if ref:
                if ref.get("query_id") != key[0] or ref.get("passage_sha256") != candidate.get("passage_sha256"):
                    errors.append(f"invalid_content_review_ref_identity:{key}")
                try:
                    ref_path = _read_path(str(ref.get("path") or ""))
                    ref_key = (str(ref_path), str(ref.get("query_id")), str(ref.get("candidate_id")))
                    source = reference_rows.get(ref_key)
                    if source is None:
                        errors.append(f"content_review_ref_receipt_not_found:{key}")
                    else:
                        if source.get("actual_content_read") is not True:
                            errors.append(f"content_review_ref_not_actually_read:{key}")
                        if source.get("passage_sha256") != candidate.get("passage_sha256"):
                            errors.append(f"content_review_ref_hash_mismatch:{key}")
                        if source.get("query_id") != key[0]:
                            errors.append(f"content_review_ref_query_mismatch:{key}")
                        if (source.get("verdict") != verdict or
                                source.get("supported_eval_fact_indices") != idxs):
                            errors.append(f"content_review_ref_decision_mismatch:{key}")
                except (ValueError, FileNotFoundError) as exc:
                    errors.append(f"content_review_ref_invalid:{key}:{exc}")
            receipts[key] = r

    missing = sorted(set(expected) - set(receipts))
    if missing:
        errors.append(f"missing_candidate_reviews:{len(missing)}")
    identical_content_decisions: dict[tuple[str, str], set[tuple[str, tuple[int, ...]]]] = {}
    for (qid, _candidate_id), receipt in receipts.items():
        packet = packet_by_query[qid]
        candidate = next(c for c in packet["candidates"] if c["candidate_id"] == _candidate_id)
        key = (qid, str(candidate.get("passage_sha256")))
        indices = tuple(receipt.get("supported_eval_fact_indices") or [])
        identical_content_decisions.setdefault(key, set()).add((str(receipt.get("verdict")), indices))
    for key, decisions in identical_content_decisions.items():
        if len(decisions) > 1:
            errors.append(f"identical_content_decision_conflict:{key}")
    by_query = {}
    for qid, packet in packet_by_query.items():
        qr = [receipts[(qid, c["candidate_id"])] for c in packet["candidates"]
              if (qid, c["candidate_id"]) in receipts]
        verdicts = {r["verdict"] for r in qr}
        if "UNCERTAIN" in verdicts:
            disposition = "HOLD_UNCERTAIN"
        elif verdicts & {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"}:
            disposition = "HOLD_POTENTIAL_TRAIN_NEGATIVE_FACT_EXPOSURE"
        else:
            disposition = "CLEAR_AFTER_BOUNDED_NEGATIVE_SCREEN"
        by_query[qid] = {
            "query_id": qid, "split": packet["split"], "disposition": disposition,
            "reviewed_candidates": len(qr), "candidate_total": len(packet["candidates"]),
            "potential_receipts": sum(r["verdict"] in {"POTENTIAL_FULL_EXPOSURE", "POTENTIAL_PARTIAL_EXPOSURE"} for r in qr),
            "uncertain_receipts": sum(r["verdict"] == "UNCERTAIN" for r in qr),
        }
    counts = Counter(r.get("verdict") for r in receipts.values())
    return {
        "schema": "train432-negative-exposure-human-review-verification-v1",
        "gate": "PASS_COMPLETE_NEGATIVE_EXPOSURE_REVIEW" if not errors and len(receipts) == len(expected) and not counts["UNCERTAIN"] else "HOLD_REVIEW_INCOMPLETE_OR_INVALID",
        "expected_pairs": len(expected), "reviewed_pairs": len(receipts),
        "counts": {v: counts.get(v, 0) for v in sorted(VERDICTS)},
        "queries_clear_after_bounded_screen": sum(x["disposition"] == "CLEAR_AFTER_BOUNDED_NEGATIVE_SCREEN" for x in by_query.values()),
        "queries_with_potential_exposure": sum(x["disposition"] == "HOLD_POTENTIAL_TRAIN_NEGATIVE_FACT_EXPOSURE" for x in by_query.values()),
        "queries_uncertain": sum(x["disposition"] == "HOLD_UNCERTAIN" for x in by_query.values()),
        "query_dispositions": list(by_query.values()), "errors": errors,
        "evaluation_authorized": False, "train_admitted": False,
        "limitations": [
            "Negative labels are query-relative; their passage may still answer another evaluation query.",
            "This is manual review of full-catalog BM25 and bounded baseline-reranker shortlists, not proof over every possible paraphrase.",
            "Potential or uncertain overlap keeps the affected evaluation query held; no flag is auto-opened.",
        ],
    }


def main() -> None:
    packets = load_jsonl(PACKETS_PATH)
    negative_paths = selected_review_paths(NEG_DIR, "reviewer-negative-", prefer_finals=True)
    if not negative_paths:
        negative_paths = selected_review_paths(NEG_DIR, "neg-", prefer_finals=False)
    if not negative_paths:
        raise FileNotFoundError("no_negative_exposure_review_receipts")
    negative_groups = [load_jsonl(path) for path in negative_paths]

    # Exact-content/query receipts from the positive screen can satisfy a repeated
    # negative-pair passage, but only if the referenced review is actually read and
    # belongs to the exact same query and passage hash.
    pos_all = sorted(POS_DIR.glob("reviewer-*.jsonl"))
    pos_corrected = {p.stem.split("-corrected", 1)[0]: p for p in pos_all if "-corrected" in p.stem}
    pos_base = [p for p in pos_all if "-corrected" not in p.stem]
    pos_selected = [pos_corrected.get(p.stem, p) for p in pos_base]
    pos_selected.extend(p for base, p in pos_corrected.items() if not any(q.stem == base for q in pos_base))
    negative_reference_paths = sorted(NEG_DIR.glob("*.jsonl"))
    positive_reference_paths = sorted(POS_DIR.glob("*.jsonl"))
    reference_paths = sorted(set(negative_reference_paths + positive_reference_paths + negative_paths + pos_selected))
    reference_rows: dict[tuple[str, str, str], dict] = {}
    for path in reference_paths:
        try:
            for row in load_jsonl(path):
                if row.get("candidate_id") and row.get("actual_content_read") is True and row.get("verdict") in VERDICTS:
                    reference_rows[(str(path), row.get("query_id"), row["candidate_id"])] = row
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    result = verify(packets, negative_groups, reference_rows)
    print(json.dumps({k: v for k, v in result.items() if k != "query_dispositions"}, ensure_ascii=False, indent=2))
    if result["errors"] or result["reviewed_pairs"] != result["expected_pairs"] or result["queries_uncertain"]:
        raise SystemExit(2)
    input_paths = [PACKET_STAGE / "manifest.json", PACKETS_PATH, *negative_paths,
                   *pos_selected, *[p for p in reference_paths if p not in negative_paths and p not in pos_selected], Path(__file__)]
    for path in negative_paths + pos_selected:
        if "-corrected-" in path.stem:
            sidecar = path.with_name(path.stem + ".manifest.json")
            if sidecar.is_file():
                input_paths.append(sidecar)
    input_paths = sorted(set(input_paths))
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in input_paths)).hexdigest()[:12]
    out = V3 / f"07-train-negative-exposure-review-verification-{digest}"
    verify_or_write_stage(out, result, input_paths)


if __name__ == "__main__":
    main()
