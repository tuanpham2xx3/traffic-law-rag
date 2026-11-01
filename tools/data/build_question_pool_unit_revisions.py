"""Build source-bound Silver unit revision/gap proposals without ledger mutation."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tools.eval.verify_question_pilot50 import digest

ROOT = Path(__file__).resolve().parents[2]
V72 = ROOT / "reports/question-pool-coverage-stage-v1"
V72_CONTROLLER = ROOT / "reports/question-pool-label-token-split-v72"
MERGE = ROOT / "reports/unified37-merged100-v3"
CROSSWALK = ROOT / "reports/unified37-question-reconciliation-166-v4"
OUT = ROOT / "reports/unified37-question-source-unit-proposals-v3"


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def norm(value: str) -> str:
    value = re.sub(r"<!--\s*tc_page:.*?-->", " ", value, flags=re.I | re.S)
    return " ".join(value.split())


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=True, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def source_path(doc: str) -> Path:
    path = ROOT / f"data/laws/unified37/v1/sources/markdown/{doc}.md"
    if not path.is_file():
        raise ValueError("selected_source_missing:" + doc)
    return path


def proposal(*, qid: str, fact_index: int, family: str, doc: str, source_quote: str,
             question_fact: str, proposed_fact: str, kind: str, rationale: str,
             source_hash_expected: str | None = None, old_unit_id: str | None = None,
             input_row_hash: str | None = None) -> dict:
    src = source_path(doc)
    src_hash = digest(src)
    if source_hash_expected and src_hash != source_hash_expected:
        raise ValueError("source_hash_mismatch:" + qid)
    text = src.read_text(encoding="utf-8-sig")
    if norm(source_quote) not in norm(text):
        raise ValueError("source_quote_not_exact:" + qid)
    stable = hashlib.sha256((family + "\n" + proposed_fact + "\n" + source_quote).encode("utf-8")).hexdigest()[:24]
    return {
        "schema": "question-pool-source-unit-proposal-v1",
        "proposal_id": f"{qid}::fact-{fact_index}::{stable}",
        "question_id": qid,
        "fact_index": fact_index,
        "proposal_kind": kind,
        "canonical_family_as_reviewed": family,
        "document_id": doc,
        "source_markdown_path": src.relative_to(ROOT).as_posix(),
        "source_markdown_sha256": src_hash,
        "source_quote": source_quote,
        "source_quote_sha256": sha_text(source_quote),
        "question_required_fact": question_fact,
        "proposed_bounded_unit_fact": proposed_fact,
        "previous_bounded_unit_id": old_unit_id,
        "parent_mapping_row_sha256": input_row_hash,
        "source_quote_verified_exact_after_page_marker_and_whitespace_normalization": True,
        "normalization": "remove only tc_page comments and collapse whitespace; preserve characters, numbers, punctuation, units and polarity",
        "reviewer": "Codex /root",
        "rationale": rationale,
        "silver_ledger_appended": False,
        "question_row_changed": False,
        "train_admitted": False,
        "current_law_certified": False,
        "provider_calls": 0,
    }


def build() -> dict:
    if OUT.exists():
        raise FileExistsError("immutable_output_exists:" + str(OUT))
    coverage_manifest = j(V72 / "manifest.json")
    for rel, expected in coverage_manifest["outputs"].items():
        path = V72 / rel
        if not path.is_file() or digest(path) != expected:
            raise ValueError("coverage_input_drift:" + rel)
    merged_manifest = j(MERGE / "manifest.json")
    for pin in merged_manifest["artifacts"]:
        path = MERGE / pin["path"]
        if not path.is_file() or digest(path) != pin["sha256"]:
            raise ValueError("merged100_input_drift:" + pin["path"])

    maps = jl(V72 / "question-fact-unit-mapping.jsonl")
    affected = [m for m in maps if m["mapping_status"] != "covered"]
    if len(affected) != 4:
        raise ValueError("unexpected_v72_uncovered_fact_count")
    v72_questions = {r["id"]: r for r in jl(V72_CONTROLLER / "combined-decisions-v72.jsonl") if r.get("decision") == "train"}
    merged_questions = {q["id"]: q for q in jl(MERGE / "questions.jsonl")}
    merged_reviews = {r["question_id"]: r for r in jl(CROSSWALK / "manual-crosswalk-review-22.jsonl")}
    crosswalk_summary = j(CROSSWALK / "manual-crosswalk-review-summary.json")
    v72_proofs = {}
    for qid, row in v72_questions.items():
        if qid in {m["question_id"] for m in affected}:
            path = Path(row["proof"]["path"])
            proof = j(path)
            if digest(path) != row["proof"]["sha256"] or proof.get("passed") is not True:
                raise ValueError("v72_proof_not_pinned_or_passed:" + qid)
            v72_proofs[qid] = proof

    proposals = []
    for m in affected:
        qid = m["question_id"]
        if qid not in v72_questions:
            raise ValueError("affected_question_not_current_v72_train:" + qid)
        # The current row and proof stay immutable; only a bounded-unit derivative is proposed.
        if m["mapping_status"] == "source_quote_match_unit_fact_revision_pending":
            if qid == "amendment-wave-012":
                new_fact = "Nếu không gia hạn thời gian lưu hành cho phương tiện Trung Quốc, cơ quan có thẩm quyền trả lời bằng văn bản nêu rõ lý do."
                why = "Giữ đúng yêu cầu trả lời bằng văn bản và nêu lý do; không gán thời hạn 01 ngày áp dụng cho trường hợp từ chối vì câu nguồn chỉ gắn thời hạn đó với việc gia hạn."
                scoped_quote = '''1. Sửa đổi điểm b khoản 4 như sau:
"b) Trong thời hạn 01 ngày làm việc, kể từ khi nhận đủ hồ sơ hợp lệ theo
quy định, cơ quan có thẩm quyền thực hiện gia hạn thời gian lưu hành tại Việt
Nam cho phương tiện cho phương tiện của Trung Quốc. Cơ quan có thẩm quyền
thực hiện việc gia hạn bằng văn bản và trả lại Giấy phép vận tải đường bộ quốc
tế giữa Việt Nam và Trung Quốc cho tổ chức, đơn vị kinh doanh vận tải. Trường
hợp không gia hạn, cơ quan có thẩm quyền trả lời bằng văn bản nêu rõ lý do;".'''
            elif qid == "authoring-wave-02":
                new_fact = "Người duy nhất đăng ký được xác định là người trúng đấu giá; người này nhận thông báo và biên bản trúng đấu giá trước thời điểm tổ chức cuộc đấu giá."
                why = "Bỏ hàm ý đồng thời không có trong nguồn; giữ đúng chủ thể, kết quả và mốc nhận thông báo trước thời điểm tổ chức cuộc đấu giá."
                scoped_quote = m["exact_quote"]
            else:
                raise ValueError("unexpected_fact_revision_question:" + qid)
            if m["mapped_unit_semantic_verdict"] != "unsupported" or not m["mapped_unit_id"]:
                raise ValueError("expected_unsupported_bounded_unit:" + qid)
            proposals.append(proposal(
                qid=qid, fact_index=m["fact_index"], family=m["source_family"], doc=m["selected_positive_chunk_id"].split("::")[0],
                source_quote=scoped_quote, question_fact=m["required_fact"], proposed_fact=new_fact,
                kind="NARROW_EXISTING_BOUNDED_UNIT_FACT_REVISION", rationale=why,
                old_unit_id=m["mapped_unit_id"], input_row_hash=m["question_row_sha256"],
            ))
        elif m["mapping_status"] == "confirmed_bounded_inventory_gap":
            doc = m["source_family"].split("::", 1)[0]
            if doc.endswith("-PART1") or doc.endswith("-PART2"):
                doc = doc.rsplit("-PART", 1)[0]
            if qid == "authoring-v3-12":
                scoped_quote = '''2. Tổ chức hành nghề đấu giá tài sản có trách nhiệm thu, quản lý, sử dụng tiền bán hồ sơ theo quy định tại khoản 3 Điều 66 và điểm d khoản 2 Điều 78 Luật Đấu giá tài sản năm 2016 (được sửa đổi, bổ sung năm 2024).'''
                if m["fact_index"] == 1:
                    explicit_fact = "Việc thu, quản lý, sử dụng tiền bán hồ sơ đấu giá của tổ chức hành nghề đấu giá tài sản thực hiện theo khoản 3 Điều 66 và điểm d khoản 2 Điều 78 Luật Đấu giá tài sản năm 2016 (được sửa đổi, bổ sung năm 2024)."
                else:
                    explicit_fact = m["required_fact"]
            else:
                scoped_quote = m["exact_quote"]
                explicit_fact = m["required_fact"]
            proposals.append(proposal(
                qid=qid, fact_index=m["fact_index"], family=m["source_family"], doc=doc,
                source_quote=scoped_quote, question_fact=m["required_fact"], proposed_fact=explicit_fact,
                kind="NEW_BOUNDED_UNIT_GAP_PROPOSAL", rationale="Exact source quote is present in the selected positive, but no exact bounded-ledger unit exists. Proposal only; verify unit scope and lineage before adding to a new ledger revision.",
                input_row_hash=m["question_row_sha256"],
            ))
        else:
            raise ValueError("unexpected_uncovered_status:" + m["mapping_status"])

    for qid in ("unified37-pilot50-038", "unified37-b02-b-006"):
        review = merged_reviews[qid]
        question = merged_questions[qid]
        facts = question["required_facts"]
        if len(facts) != 1:
            raise ValueError("expected_single_fact:" + qid)
        srcpath = ROOT / review["source_evidence"]["markdown_path"]
        if digest(srcpath) != review["source_evidence"]["markdown_sha256"]:
            raise ValueError("merged_gap_source_drift:" + qid)
        if qid == "unified37-b02-b-006":
            source_quote = '''1. Phạm vi bảo hiểm
Doanh nghiệp bảo hiểm có trách nhiệm bồi thường cho những thiệt hại sau:

a) Thiệt hại ngoài hợp đồng về sức khỏe, tính mạng và tài sản đối với người thứ ba do xe cơ giới tham gia giao thông, hoạt động gây ra.'''
        else:
            source_quote = facts[0]["source_quote"]
        explicit_fact = facts[0]["text"]
        if qid == "unified37-pilot50-038":
            explicit_fact = "Hành động cố ý gây thiệt hại của chủ xe cơ giới, người lái xe hoặc người bị thiệt hại là trường hợp loại trừ trách nhiệm bảo hiểm; doanh nghiệp bảo hiểm không có trách nhiệm bồi thường."
        proposals.append(proposal(
            qid=qid, fact_index=0, family=review["canonical_family_as_received"],
            doc=review["source_evidence"]["markdown_path"].rsplit("/", 1)[-1][:-3],
            source_quote=source_quote, question_fact=facts[0]["text"], proposed_fact=explicit_fact,
            kind="NEW_BOUNDED_UNIT_GAP_PROPOSAL", rationale="Manual crosswalk confirms no bounded unit for this exact source-backed fact; preserve as proposal, not a ledger append.",
            source_hash_expected=review["source_evidence"]["markdown_sha256"], input_row_hash=review["input_row_sha256"],
        ))

    if len(proposals) != 6:
        raise ValueError("expected_six_source_unit_proposals")
    OUT.mkdir(parents=True)
    write_jsonl(OUT / "unit-proposals.jsonl", proposals)
    summary = {
        "schema": "question-pool-source-unit-proposals-summary-v3",
        "gate": "PASS_SOURCE_BOUND_PROPOSALS_NOT_LEDGER_ADMITTED",
        "proposal_count": len(proposals),
        "v72_fact_revision_proposals": sum(p["proposal_kind"] == "NARROW_EXISTING_BOUNDED_UNIT_FACT_REVISION" for p in proposals),
        "bounded_unit_gap_proposals": sum(p["proposal_kind"] == "NEW_BOUNDED_UNIT_GAP_PROPOSAL" for p in proposals),
        "source_quotes_exactly_verified": len(proposals),
        "ledger_appends": 0,
        "train_admissions": 0,
        "gold_test_opened": False,
        "provider_calls": 0,
        "limitations": [
            "These proposals do not change V72, the immutable 613-unit Silver ledger, or merged100 candidate bytes.",
            "Two ND-156 Appendix I rows remain excluded because their family identity is wrong and the source edition is not image-confirmed.",
            "Proposal verification is source-text fidelity only, not current-law certification or global split admission.",
        ],
        "next_action": "Independently review the six proposal facts, create a separate hash-pinned bounded-ledger revision only after fact/unit scope review, then rejudge affected rows and split lineage. Resolve ND-156 Appendix I identity separately after image/source approval.",
    }
    write_json(OUT / "summary.json", summary)
    inputs = [
        {"path": "reports/question-pool-coverage-stage-v1/manifest.json", "sha256": digest(V72 / "manifest.json")},
        {"path": "reports/question-pool-coverage-stage-v1/question-fact-unit-mapping.jsonl", "sha256": digest(V72 / "question-fact-unit-mapping.jsonl")},
        {"path": "reports/question-pool-label-token-split-v72/manifest-v72.json", "sha256": digest(V72_CONTROLLER / "manifest-v72.json")},
        {"path": "reports/unified37-merged100-v3/manifest.json", "sha256": digest(MERGE / "manifest.json")},
        {"path": "reports/unified37-question-reconciliation-166-v4/manual-crosswalk-review-22.jsonl", "sha256": digest(CROSSWALK / "manual-crosswalk-review-22.jsonl")},
        {"path": "reports/unified37-question-reconciliation-166-v4/manual-crosswalk-review-summary.json", "sha256": digest(CROSSWALK / "manual-crosswalk-review-summary.json")},
    ]
    artifacts = [{"path": p.name, "sha256": digest(p)} for p in sorted(OUT.iterdir()) if p.is_file()]
    write_json(OUT / "manifest.json", {"schema": "question-pool-source-unit-proposals-manifest-v3", "gate": summary["gate"], "provider_calls": 0, "inputs": inputs, "artifacts": artifacts})
    return verify()


def verify() -> dict:
    manifest = j(OUT / "manifest.json")
    for pin in manifest["artifacts"]:
        if digest(OUT / pin["path"]) != pin["sha256"]:
            raise ValueError("proposal_artifact_hash_drift:" + pin["path"])
    for pin in manifest["inputs"]:
        if digest(ROOT / pin["path"]) != pin["sha256"]:
            raise ValueError("proposal_input_hash_drift:" + pin["path"])
    rows = jl(OUT / "unit-proposals.jsonl")
    if len(rows) != 6 or any(r["silver_ledger_appended"] or r["train_admitted"] for r in rows):
        raise ValueError("unsafe_proposal_status")
    return {"gate": j(OUT / "summary.json")["gate"], "proposals": len(rows), "train_admissions": 0}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    print(json.dumps(verify() if args.verify else build(), ensure_ascii=True, indent=2))
