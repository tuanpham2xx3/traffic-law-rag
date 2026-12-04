from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_pool_admission_guard import load_source_gate

LABELS = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
REBIND = ROOT / "reports/question-pool-source-rebind-v4/source-rebind.jsonl"
V58 = ROOT / "reports/question-pool-negative-remine-v56-codex/negative-ledger-v58-codex.jsonl"
DECISIONS = ROOT / "reports/question-pool-negative-remine-v56-codex/codex-decisions-v2.jsonl"

MANUAL_REASONS = {
    "amendment-question-011::historical-rejudge::0": "Đoạn ứng viên chỉ quy định thủ tục cấp giấy phép lưu hành xe; không nêu tỷ lệ nộp lệ phí, tiền lãi trên số dư hay nguồn kinh phí thu lệ phí.",
    "amendment-question-012::historical-rejudge::0": "Đoạn ứng viên nói về thời điểm hết hiệu lực Điều 2 Nghị định này; không liệt kê ba nghị định bị bãi bỏ theo câu hỏi.",
    "amendment-wave-008::historical-rejudge::1": "Đoạn ứng viên quy định tải trọng cụm trục kép khi khoảng cách d dưới 1 mét; không nêu khối lượng tối đa của tổ hợp xe kéo rơ moóc theo điều kiện 3,7 mét.",
    "amendment-wave-009::historical-rejudge::0": "Đoạn ứng viên là quy định chuyển tiếp về hồ sơ đã tiếp nhận trước ngày nghị định có hiệu lực; không quy định nơi chụp ảnh hoặc thời điểm nộp lệ phí.",
    "amendment-wave-024::historical-rejudge::0": "Đoạn ứng viên quy định điều chỉnh phí bảo hiểm theo lịch sử bồi thường/tai nạn và mức tối đa 15%; không nêu các trường thông tin lệ phí trước bạ được hỏi.",
    "authoring-v3-03::historical-rejudge::0": "Đoạn ứng viên liệt kê nhiệm vụ điều tra, xử lý tai nạn và ùn tắc; không nói về hoàn tiền đấu giá sai, thời hạn hay giấy tờ hoàn tiền.",
    "authoring-v3-04::historical-rejudge::1": "Đoạn ứng viên quy định hợp đồng dịch vụ đấu giá biển số xe; không nói về đối tượng được thăm hỏi/hỗ trợ sau tai nạn.",
    "authoring-wave-07::historical-rejudge::1": "Đoạn ứng viên chỉ nêu ngày Nghị định có hiệu lực; không có thời hạn, số tiền thanh toán hay lệ phí đăng ký xe.",
    "authoring-wave-08::historical-rejudge::1": "Đoạn ứng viên nêu các đối tượng được hỗ trợ sau tai nạn; không nói về hóa đơn/quyết định điện tử hoặc cách gửi cho người trúng đấu giá.",
    "wave-b-11::historical-rejudge::1": "Đoạn ứng viên nói về hoàn tiền cho người thanh toán đấu giá sai; không quy định căn cứ dự toán 30% tiền đấu giá hoặc phương án kinh phí xử phạt.",
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_text(value: str) -> str:
    return sha_bytes(value.encode("utf-8"))


def inputs_from_prompt(prompt: str) -> list[dict[str, Any]]:
    start = max(prompt.rfind("\n{"), prompt.rfind("\n["))
    if start < 0:
        raise ValueError("review packet JSON not found in prompt")
    packet = json.loads(prompt[start + 1 :])
    if isinstance(packet, list):
        return packet
    if isinstance(packet, dict):
        for key in ("candidates", "items"):
            if isinstance(packet.get(key), list):
                return packet[key]
    raise ValueError("unsupported review packet schema")


def verified_historical_negative(
    *, root: Path, label: dict[str, Any], negative: dict[str, Any], request_index: dict[str, Path]
) -> dict[str, Any] | None:
    receipt = negative.get("route_receipt") or {}
    pinned = receipt.get("receipt_hashes") or {}
    request = None
    expected_request_hash = None
    if pinned:
        request_entries = [(path, digest) for path, digest in pinned.items() if path.endswith(".request.json")]
        if len(request_entries) != 1:
            raise ValueError(f"request_receipt_count:{negative['id']}")
        rel, expected_request_hash = request_entries[0]
        request = root / rel.replace("\\", "/")
    elif receipt.get("request_id"):
        request = request_index.get(str(receipt["request_id"]))
        expected_request_hash = receipt.get("request_sha256")
    if request is None or not request.is_file():
        return None
    request_bytes = request.read_bytes()
    request_hash = sha_bytes(request_bytes)
    if expected_request_hash and request_hash != expected_request_hash:
        raise ValueError(f"request_hash_mismatch:{negative['id']}")
    request_obj = json.loads(request_bytes.decode("utf-8-sig"))
    candidates = inputs_from_prompt(request_obj.get("prompt", ""))
    matches = [item for item in candidates if item.get("id") == negative["id"]]
    if len(matches) != 1:
        raise ValueError(f"request_candidate_count:{negative['id']}")
    item = matches[0]
    if item.get("query") != label.get("query"):
        raise ValueError(f"request_query_mismatch:{negative['id']}")
    if item.get("required_facts") != label.get("required_facts"):
        raise ValueError(f"request_facts_mismatch:{negative['id']}")
    if item.get("candidate_passage_visible") != negative.get("passage"):
        raise ValueError(f"request_passage_mismatch:{negative['id']}")

    request_id = str(receipt.get("request_id") or request.name[: -len(".request.json")])
    response = request.with_name(request_id + ".json")
    wire = request.with_name(request_id + ".wire.json")
    if not response.is_file() or not wire.is_file():
        raise ValueError(f"raw_response_or_wire_missing:{negative['id']}")
    response_bytes, wire_bytes = response.read_bytes(), wire.read_bytes()
    response_hash, wire_hash = sha_bytes(response_bytes), sha_bytes(wire_bytes)
    if pinned:
        response_rel = next((p for p in pinned if p.endswith(".json") and not p.endswith((".request.json", ".wire.json"))), None)
        wire_rel = next((p for p in pinned if p.endswith(".wire.json")), None)
        if not response_rel or not wire_rel:
            raise ValueError(f"raw_receipt_files_missing:{negative['id']}")
        if response_hash != pinned[response_rel] or wire_hash != pinned[wire_rel]:
            raise ValueError(f"raw_receipt_hash_mismatch:{negative['id']}")
    else:
        if receipt.get("raw_sha256") != response_hash or receipt.get("wire_sha256") != wire_hash:
            raise ValueError(f"raw_receipt_hash_mismatch:{negative['id']}")

    result = json.loads(response_bytes.decode("utf-8-sig"))
    if result.get("finish_reason") != "stop":
        raise ValueError(f"review_not_complete:{negative['id']}")
    actual = result.get("actual_model") or receipt.get("actual_model")
    if not actual or actual != receipt.get("actual_model"):
        raise ValueError(f"actual_model_mismatch:{negative['id']}")
    verdicts = (result.get("response") or {}).get("verdicts") or result.get("verdicts") or []
    verdict_matches = [entry for entry in verdicts if entry.get("id") == negative["id"]]
    if len(verdict_matches) != 1:
        raise ValueError(f"response_candidate_count:{negative['id']}")
    verdict = verdict_matches[0]
    if verdict.get("support") != "none" or verdict.get("uncertain") is not False:
        raise ValueError(f"negative_verdict_not_confirmed:{negative['id']}")
    if verdict.get("supported_fact_indices") not in ([], None) or verdict.get("evidence_quotes") not in ([], None):
        raise ValueError(f"negative_has_support_evidence:{negative['id']}")
    return {
        "candidate_id": negative["id"],
        "reviewer": receipt.get("reviewer") or negative.get("reviewer"),
        "actual_model": actual,
        "request_path": request.relative_to(root).as_posix(),
        "request_sha256": request_hash,
        "response_sha256": response_hash,
        "wire_sha256": wire_hash,
        "packet_query_sha256": sha_text(item["query"]),
        "packet_required_facts_sha256": fact_revision(item["required_facts"]),
        "packet_passage_sha256": sha_text(item["candidate_passage_visible"]),
        "verdict": "negative",
        "support": "none",
        "uncertain": False,
    }


def main() -> None:
    paths = [LABELS, ELIGIBLE, REBIND, V58, DECISIONS]
    labels = {row["id"]: row for row in read_jsonl(LABELS)}
    eligible = {row["id"]: row for row in read_jsonl(ELIGIBLE)}
    rebind = {row.get("question_id") or row.get("id"): row for row in read_jsonl(REBIND)}
    v58_rows = {row["question_id"]: row for row in read_jsonl(V58)}
    decisions = read_jsonl(DECISIONS)
    if set(labels) != set(eligible) or len(labels) != 138 or set(v58_rows) != set(labels):
        raise ValueError("138-row registry identity mismatch")
    if len(decisions) != 96:
        raise ValueError("expected the pinned 96 Codex decisions")

    request_index = {p.name[: -len(".request.json")]: p for p in (ROOT / "reports").rglob("*.request.json")}
    gate = load_source_gate(ROOT)
    verified_by_id: dict[str, list[dict[str, Any]]] = {qid: [] for qid in labels}
    historical_negative_map: dict[str, dict[str, Any]] = {}
    for qid, label in labels.items():
        facts = label.get("required_facts")
        if not isinstance(facts, list) or not facts:
            raise ValueError(f"required_facts_missing:{qid}")
        canonical_hash = fact_revision(facts)
        if label.get("required_facts_sha256") != canonical_hash:
            raise ValueError(f"required_facts_hash_mismatch:{qid}")
        eligible_fact_hash = eligible[qid].get("required_facts_sha256")
        if eligible_fact_hash is not None and eligible_fact_hash != canonical_hash:
            raise ValueError(f"eligible_required_facts_hash_mismatch:{qid}")
        if label.get("query_sha256") != sha_text(label.get("query", "")):
            raise ValueError(f"query_hash_mismatch:{qid}")
        rebound = rebind.get(qid)
        if not rebound:
            raise ValueError(f"source_rebind_missing:{qid}")
        rebound_facts = [x.get("fact") if isinstance(x, dict) else x for x in rebound.get("required_facts", [])]
        if rebound_facts != facts:
            raise ValueError(f"source_rebind_fact_mismatch:{qid}")
        if v58_rows[qid].get("row_sha256") != eligible[qid].get("row_sha256"):
            raise ValueError(f"v58_source_row_mismatch:{qid}")
        if label.get("fact_revision_sha256") == canonical_hash:
            raise ValueError(f"expected_legacy_fact_hash_mismatch_not_present:{qid}")

        negatives = {n["id"]: n for n in label.get("negatives", []) if n.get("label") == "negative"}
        for candidate_id in v58_rows[qid].get("historical_negative_ids", []):
            negative = negatives[candidate_id]
            source_candidates = [
                {"id": candidate_id, "canonical_family": negative["candidate_family"], "chunk_id": chunk_id}
                for chunk_id in negative.get("chunk_ids", [])
            ]
            gate.require(eligible[qid], "negative", source_candidates)
            proof = verified_historical_negative(root=ROOT, label=label, negative=negative, request_index=request_index)
            if proof is None:
                # Ten legacy Claude reviews have no preserved raw request/response.
                if candidate_id not in MANUAL_REASONS:
                    raise ValueError(f"unreviewed_missing_raw_packet:{candidate_id}")
                proof = {
                    "candidate_id": candidate_id,
                    "reviewer": "Codex /root",
                    "reviewer_note": MANUAL_REASONS[candidate_id],
                    "manual_rejudgment": True,
                    "query_sha256": sha_text(label["query"]),
                    "required_facts_sha256": canonical_hash,
                    "candidate_passage_sha256": sha_text(negative["passage"]),
                    "verdict": "negative",
                    "support": "none",
                    "uncertain": False,
                    "supported_fact_indices": [],
                    "evidence_quotes": [],
                }
            verified_by_id[qid].append(proof)
            historical_negative_map[candidate_id] = negative

    if set(historical_negative_map) != {x for row in v58_rows.values() for x in row["historical_negative_ids"]}:
        raise ValueError("historical_negative_identity_mismatch")
    # The ten legacy reviews without raw evidence are replaced by explicit Codex
    # rejudgments of the exact current query/facts and stored visible passage.
    if len(MANUAL_REASONS) != 10:
        raise ValueError("manual_rejudgment_count_mismatch")

    codex_decisions_by_question: dict[str, list[dict[str, Any]]] = {}
    for decision in decisions:
        qid = decision["question_id"]
        if qid not in labels:
            raise ValueError(f"decision_question_missing:{qid}")
        label, source = labels[qid], eligible[qid]
        canonical_hash = fact_revision(label["required_facts"])
        if decision.get("query") != label.get("query") or decision.get("required_facts") != label.get("required_facts"):
            raise ValueError(f"codex_decision_content_mismatch:{decision['candidate_id']}")
        if decision.get("query_sha256") != sha_text(label["query"]):
            raise ValueError(f"codex_decision_query_hash_mismatch:{decision['candidate_id']}")
        if decision.get("source_eligible_row_sha256") != source.get("row_sha256"):
            raise ValueError(f"codex_decision_source_row_mismatch:{decision['candidate_id']}")
        passage = decision.get("candidate_passage_visible", "")
        if not passage or decision.get("candidate_visible_sha256") != sha_text(passage):
            raise ValueError(f"codex_decision_passage_hash_mismatch:{decision['candidate_id']}")
        if decision.get("label") != "negative" or decision.get("support") != "none" or decision.get("uncertain") is not False:
            raise ValueError(f"codex_decision_not_negative:{decision['candidate_id']}")
        if decision.get("supported_fact_indices") != [] or decision.get("evidence_quotes") != []:
            raise ValueError(f"codex_decision_has_support:{decision['candidate_id']}")
        if decision.get("reviewer") != "Codex /root" or decision.get("provider_calls") != 0:
            raise ValueError(f"codex_decision_provenance_mismatch:{decision['candidate_id']}")
        gate.require(source, "negative", [{"id": decision["candidate_id"], "canonical_family": decision["canonical_family"], "chunk_id": decision["chunk_id"]}])
        rebound_decision = dict(decision)
        rebound_decision["legacy_fact_revision_sha256"] = decision["fact_revision_sha256"]
        rebound_decision["fact_revision_sha256"] = canonical_hash
        rebound_decision["fact_hash_rebound_from"] = "required_facts_sha256"
        codex_decisions_by_question.setdefault(qid, []).append(rebound_decision)

    # Build the new immutable derivative. The ten unauditable history items are
    # omitted from the history lane and reintroduced as explicit Codex reviews.
    out_rows = []
    distribution = Counter()
    for qid in sorted(labels):
        label, source, prior = labels[qid], eligible[qid], v58_rows[qid]
        canonical_hash = fact_revision(label["required_facts"])
        history = verified_by_id[qid]
        manual = [x for x in history if x.get("manual_rejudgment")]
        packet_history = [x for x in history if not x.get("manual_rejudgment")]
        decisions_for_q = codex_decisions_by_question.get(qid, []) + manual
        total = len(packet_history) + len(decisions_for_q)
        if total < prior["proposed_total_source_admitted_negative_count"]:
            raise ValueError(f"negative_floor_regressed:{qid}")
        distribution[total] += 1
        out_rows.append({
            "question_id": qid,
            "query_sha256": sha_text(label["query"]),
            "required_facts_sha256": canonical_hash,
            "fact_revision_sha256": canonical_hash,
            "legacy_fact_revision_sha256": label["fact_revision_sha256"],
            "source_eligible_row_sha256": source["row_sha256"],
            "source_group": source.get("source_group"),
            "verified_historical_negative_reviews": packet_history,
            "codex_rejudgments_and_replacements": decisions_for_q,
            "negative_count_after_rebind": total,
            "candidate_count_at_least_two": total >= 2,
            "controller_admission": False,
            "train_admitted": False,
        })
    if sum(distribution.values()) != 138 or sum(1 for row in out_rows if row["candidate_count_at_least_two"]) != 138:
        raise ValueError(f"floor_not_met:{dict(distribution)}")

    HERE.mkdir(parents=True, exist_ok=True)
    out_path = HERE / "negative-ledger-v66-codex.jsonl"
    proof_path = HERE / "audit-v66.jsonl"
    out_path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in out_rows), encoding="utf-8")
    proof_path.write_text("".join(json.dumps({"question_id": row["question_id"], "query_sha256": row["query_sha256"], "required_facts_sha256": row["required_facts_sha256"], "legacy_fact_revision_sha256": row["legacy_fact_revision_sha256"], "verified_packet_negatives": len(row["verified_historical_negative_reviews"]), "codex_reviewed_negatives": len(row["codex_rejudgments_and_replacements"]), "negative_count_after_rebind": row["negative_count_after_rebind"], "candidate_count_at_least_two": row["candidate_count_at_least_two"], "independent_source_group_family_count": None}, ensure_ascii=False, sort_keys=True) + "\n" for row in out_rows), encoding="utf-8")
    summary = {
        "schema": "question-pool-negative-fact-rebind-v66-codex",
        "status": "PASS_FACT_HASH_AND_NEGATIVE_PROVENANCE_ONLY; INDEPENDENT_NEGATIVE_DIVERSITY_PENDING",
        "questions": 138,
        "legacy_fact_hash_mismatches_recomputed_from_exact_required_facts": 138,
        "canonical_required_facts_hash_matches": 138,
        "source_rebind_fact_lists_exact": 138,
        "historical_raw_packet_reviews_verified": sum(len(row["verified_historical_negative_reviews"]) for row in out_rows),
        "legacy_missing_raw_packet_reviews_rejudged_by_codex": sum(sum(bool(x.get("manual_rejudgment")) for x in row["codex_rejudgments_and_replacements"]) for row in out_rows),
        "existing_codex_reviewed_replacements_rebound": sum(sum(not x.get("manual_rejudgment") for x in row["codex_rejudgments_and_replacements"]) for row in out_rows),
        "negative_count_distribution": {str(k): distribution[k] for k in sorted(distribution)},
        "questions_below_two_negative_candidate_count": sum(n for count, n in distribution.items() if count < 2),
        "negative_source_group_and_family_independence_audited": False,
        "train_positive_rows_with_two_independent_negatives": None,
        "provider_calls": 0,
        "controller_admission": False,
        "train_admitted": False,
        "warning": "The count of two candidates per question does not verify independent source-group/family diversity. This revision only repairs fact-hash binding and negative evidence provenance; positive-source admission, split/Gold gates, independent negative diversity, pair384, controller admission and TRAIN readiness remain separate gates.",
    }
    summary_path = HERE / "summary-v66.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema": "question-pool-negative-fact-rebind-v66-codex-manifest",
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "controller_admission": False,
        "train_admitted": False,
        "inputs": {str(path.relative_to(ROOT)).replace("\\", "/"): sha_bytes(path.read_bytes()) for path in paths},
        "outputs": {path.name: sha_bytes(path.read_bytes()) for path in (out_path, proof_path, summary_path)},
    }
    (HERE / "manifest-v66.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
