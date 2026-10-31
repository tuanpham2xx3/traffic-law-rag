from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
IN = HERE / "shortlist-v2.jsonl"
OUT = HERE / "codex-decisions-v2.jsonl"
SUMMARY = HERE / "summary-review-v2.json"
MANIFEST = HERE / "manifest-review-v2.json"
SHORTLIST_MANIFEST = HERE / "manifest-v2.json"
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
LABELS = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
V66 = ROOT / "reports/question-pool-negative-fact-rebind-v1/negative-ledger-v66-codex.jsonl"
CHUNKS = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-chunk-revision-v2/chunks.jsonl"
TOKENIZER = Path(r"C:\PROJECT\GP-corpus-clean-v2\models\legal-reranker-v2-int8\tokenizer.json")

# Each note records the actual subject of the visible passage and why it does
# not establish any required fact. One V1 false negative was rejected and
# replaced before this review edition was created.
NOTES = {
    "amendment-question-001::independent-codex-v68::1": "Đoạn này liệt kê thông số kỹ thuật đăng kiểm của xe; không nói về giấy tờ chứng minh quyền sử dụng xe thuê.",
    "amendment-question-004::independent-codex-v68::1": "Đoạn này quy định xếp hàng trên rơ moóc và chiều cao hàng hóa; không nêu ngày hiệu lực của các cơ sở dữ liệu được hỏi.",
    "amendment-question-005::independent-codex-v68::1": "Đoạn này nói gia hạn đăng ký xe trúng đấu giá do bất khả kháng; không quy định thời hạn giấy phép liên vận hoặc số ngày mỗi chuyến.",
    "amendment-question-006::independent-codex-v68::1": "Đoạn này hướng dẫn thủ tục đổi giấy phép lái xe; không quy định giới hạn trách nhiệm bảo hiểm 150 triệu đồng.",
    "amendment-question-006::independent-codex-v68::2": "Đoạn này quy định chiều cao xếp hàng trên xe tải; không quy định giới hạn bảo hiểm sức khỏe, tính mạng.",
    "amendment-question-010::independent-codex-v68::1": "Đoạn này quy định doanh nghiệp bảo hiểm xử lý và giám định sau tai nạn; không nêu ngoại lệ kéo dài hiệu lực Điều 2.",
    "amendment-question-012::independent-codex-v68::1": "Đoạn này quy định ngừng khai thác tuyến vận tải Việt Nam–Lào; không liệt kê các nghị định bị bãi bỏ.",
    "amendment-wave-003::independent-codex-v68::1": "Đoạn này liệt kê dữ liệu về đối tượng vi phạm hành chính; không nêu quyền chấm dứt hợp đồng bảo hiểm khi xe chuyển chủ.",
    "amendment-wave-003::independent-codex-v68::2": "Đoạn này lập dự toán và phân bổ kinh phí xử phạt, đấu giá; không quy định quyền của chủ xe cũ với hợp đồng bảo hiểm.",
    "amendment-wave-004::independent-codex-v68::1": "Đoạn này quy định nộp thuế và tiền lãi từ tài khoản đấu giá; không nói thời hạn cơ sở đào tạo bảo đảm quyền lợi học viên.",
    "amendment-wave-005::independent-codex-v68::1": "Đoạn này quy định phân bổ kinh phí xử phạt ở địa phương; không nêu tỷ lệ chiều dài hàng so với chiều dài xe.",
    "amendment-wave-005::independent-codex-v68::2": "Đoạn này hướng dẫn xác định tổng khối lượng ma túy theo Bộ luật Hình sự; không quy định giới hạn chiều dài hàng hóa.",
    "amendment-wave-007::independent-codex-v68::1": "Đoạn này bàn giao học viên khi cơ sở đào tạo giải thể hoặc bị thu hồi giấy phép; không quy định giấy phép vận tải loại E.",
    "amendment-wave-008::independent-codex-v68::1": "Đoạn này quy định dữ liệu thiết bị giám sát hành trình được chia sẻ; không nêu tải trọng tối đa của tổ hợp xe.",
    "amendment-wave-008::independent-codex-v68::2": "Đoạn này quy định tạm ứng bảo hiểm sau tai nạn; không nêu khối lượng tối đa của tổ hợp xe kéo rơ moóc.",
    "amendment-wave-010::independent-codex-v68::1": "Đoạn này quy định thời hạn sử dụng báo cáo khảo sát đường để cấp giấy phép xe quá khổ; không nói biên độ điều chỉnh phí bảo hiểm.",
    "amendment-wave-010::independent-codex-v68::2": "Đoạn này quy định thủ tục cấp giấy phép liên vận Việt Nam–Lào; không nói mức tăng hoặc giảm phí bảo hiểm.",
    "amendment-wave-014::independent-codex-v68::1": "Đoạn này nêu điều kiện tổ chức đấu giá không đủ điều kiện tham gia chấm điểm; không xác định thông tư bị bãi bỏ.",
    "amendment-wave-014::independent-codex-v68::2": "Đoạn này quy định chuyển tiếp cho dịch vụ xe buýt thí điểm; không nêu số hiệu thông tư bị bãi bỏ.",
    "amendment-wave-016::independent-codex-v68::1": "Đoạn này chỉ ghi ngày hiệu lực và nơi nhận của thông tư; không quy định cách chằng buộc hàng để tránh xê dịch, rơi vãi.",
    "amendment-wave-016::independent-codex-v68::2": "Đoạn này liệt kê dữ liệu trừ điểm giấy phép lái xe; không quy định việc cố định hàng trên rơ moóc.",
    "amendment-wave-017::independent-codex-v68::1": "Đoạn này quy định dùng báo cáo khảo sát đường khi cấp phép xe quá khổ; không nêu mức giảm trừ bảo hiểm tài sản 5%.",
    "amendment-wave-017::independent-codex-v68::2": "Đoạn này là biểu mẫu thông tin gia đình và kỷ luật; không nói mức giảm trừ bồi thường bảo hiểm.",
    "amendment-wave-018::independent-codex-v68::1": "Đoạn này liệt kê dữ liệu đào tạo, sát hạch và giấy phép lái xe; không nêu tải trọng cụm trục kép.",
    "amendment-wave-018::independent-codex-v68::2": "Đoạn này quy định cách trả chứng chỉ bồi dưỡng kiến thức pháp luật; không nêu tải trọng cụm trục kép.",
    "amendment-wave-019::independent-codex-v68::1": "Đoạn này quy định hình thức trả kết quả giấy phép liên vận Việt Nam–Lào; không quy định tỷ lệ tham dự học lý thuyết 70%.",
    "amendment-wave-021::independent-codex-v68::1": "Đoạn này quy định trả kết quả giấy phép liên vận Campuchia–Việt Nam; không nói tiêu chí xếp loại hạnh kiểm học sinh.",
    "amendment-wave-022::independent-codex-v68::1": "Đoạn này liệt kê thông tin đăng kiểm và giấy tờ xe; không nêu giấy phép liên vận Campuchia–Việt Nam phải trả lại.",
    "amendment-wave-022::independent-codex-v68::2": "Đoạn này nói kê khai, nộp thuế tiền đấu giá biển số; không quy định trả lại giấy phép liên vận Campuchia–Việt Nam.",
    "authoring-v3-05::independent-codex-v68::1": "Đoạn này hướng dẫn tiếp nhận và yêu cầu bổ sung hồ sơ cấp giấy phép vận tải; không liệt kê nội dung quy chế đấu giá biển số.",
    "authoring-v3-06::independent-codex-v68::1": "Đoạn này quy định thời gian dùng báo cáo khảo sát đường cho xe quá khổ; không nêu ngày Nghị định 176/2024 có hiệu lực.",
    "authoring-v3-08::independent-codex-v68::1": "Đoạn này quy định tiêu chí đánh giá hạnh kiểm học sinh về giao thông; không phân công lập và quyết định phương án phân bổ kinh phí địa phương.",
    "authoring-v3-10::independent-codex-v68::1": "Đoạn này nói thời hạn gửi thông báo trúng đấu giá và giá trị thay hợp đồng; không nêu các mục đích chi kinh phí bảo đảm an toàn giao thông.",
    "authoring-v3-10::independent-codex-v68::2": "Đoạn này phân loại giấy phép liên vận Việt Nam–Campuchia theo số lần đi lại và thời hạn; không nói kinh phí xử lý tai nạn, vi phạm hay ùn tắc.",
    "authoring-v3-12::independent-codex-v68::1": "Đoạn này trả kết quả giấy phép vận tải quốc tế Việt Nam–Trung Quốc; không nêu tổ chức thu, quản lý tiền bán hồ sơ đấu giá hoặc điều khoản Luật Đấu giá.",
    "authoring-wave-01::independent-codex-v68::1": "Đoạn này quy định hồ sơ và cách tiếp nhận đăng ký khai thác tuyến Việt Nam–Lào; không nói thời hạn niêm yết quy chế đấu giá.",
    "authoring-wave-02::independent-codex-v68::1": "Đoạn này quy định nội dung kiểm tra hoàn thành khóa đào tạo lái xe; không nói cách xử lý khi chỉ có một người đăng ký đấu giá.",
    "authoring-wave-04::independent-codex-v68::1": "Đoạn này quy định điểm đạt yêu cầu của khóa đào tạo lái xe; không nêu nơi và thời hạn công khai kết quả đấu giá.",
    "authoring-wave-05::independent-codex-v68::1": "Đoạn này quy định chiều dài xếp hàng trên xe; không nêu thời hạn Bộ Công an phê duyệt kết quả đấu giá.",
    "authoring-wave-06::independent-codex-v68::1": "Đoạn này quy định chiều cao hàng hóa trên xe tải; không nói cách thức, thời hạn gửi thông báo cho người trúng đấu giá.",
    "authoring-wave-08::independent-codex-v68::1": "Đoạn này liệt kê dữ liệu hình thức xử phạt vi phạm giao thông; không nêu hóa đơn và quyết định điện tử gửi cho người trúng đấu giá.",
    "authoring-wave-09::independent-codex-v68::1": "Đoạn này phân công quản lý các cơ sở dữ liệu giao thông; không nêu điều kiện hủy kết quả khi người trúng đấu giá qua đời.",
    "authoring-wave-09::independent-codex-v68::2": "Đoạn này quy định nộp lệ phí vào ngân sách; không nêu điều kiện hủy kết quả đấu giá khi người trúng đấu giá qua đời.",
    "authoring-wave-11::independent-codex-v68::1": "Đoạn này cho phép giảm trừ tiền bồi thường bảo hiểm khi không thông báo tai nạn; không nói thủ tục xin gia hạn đăng ký biển số trúng đấu giá.",
    "authoring-wave-12::independent-codex-v68::1": "Đoạn này quy định trả kết quả giấy phép vận tải; không nói việc thông báo người trúng đấu giá hoặc người thừa kế khi hồ sơ hoàn tiền không hợp lệ.",
    "wave-b-04::independent-codex-v68::1": "Đoạn này ghi dữ liệu về người liên quan trong tai nạn; không xác định người trúng đấu giá theo mức trả giá.",
    "wave-b-08::independent-codex-v68::1": "Đoạn này hướng dẫn hồ sơ đổi giấy phép lái xe; không nêu các cổng phải đăng thông báo lựa chọn tổ chức đấu giá.",
    "wave-b-11::independent-codex-v68::1": "Đoạn này hướng dẫn hồ sơ xin giấy phép lưu hành xe quá khổ; không nêu căn cứ lập dự toán hoặc cách phân bổ kinh phí xử phạt.",
    "wave-b-12::independent-codex-v68::1": "Đoạn này liệt kê thông tin người điều khiển phương tiện; không phân công Bộ Công an hướng dẫn quản lý, sử dụng tiền phạt và tiền đấu giá.",
}


def sha_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def normalized(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<!--\s*tc_page:[^>]*-->", " ", value)).strip()


def source_relation(body: str, source_text: str) -> str:
    body_n, source_n = normalized(body), normalized(source_text)
    if body_n and body_n in source_n:
        return "exact_contiguous_text"
    cursor = 0
    segments = [normalized(part) for part in re.split(r"\n+", body) if normalized(part)]
    for segment in segments:
        pos = source_n.find(segment, cursor)
        if pos < 0:
            return "not_found_in_order"
        cursor = pos + len(segment)
    return "ordered_source_segments_with_gaps" if segments else "empty_excerpt"


def frontmatter_status(text: str) -> str | None:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.S)
    if not match:
        return None
    status = re.search(r"^status:\s*(.*?)\s*$", match.group(1), flags=re.M)
    return status.group(1) if status else None


def main() -> None:
    rows = [json.loads(line) for line in IN.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != len(NOTES) or {r["candidate_id"] for r in rows} != set(NOTES):
        raise ValueError("review_note_coverage_mismatch")
    decisions = []
    relation_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    for row in rows:
        note = NOTES[row["candidate_id"]]
        source_text = Path(row["source_md"]).read_text(encoding="utf-8")
        relation = source_relation(row["candidate_passage_visible"], source_text)
        status = frontmatter_status(source_text)
        if relation not in {"exact_contiguous_text", "ordered_source_segments_with_gaps"} or not status:
            raise ValueError(f"source_text_unverified:{row['candidate_id']}:{relation}:{status}")
        relation_counts[relation] += 1
        status_counts[status] += 1
        decisions.append({
            "schema": "question-pool-independent-negative-codex-review-v2",
            "question_id": row["question_id"],
            "candidate_id": row["candidate_id"],
            "chunk_id": row["chunk_id"],
            "query_sha256": row["query_sha256"],
            "fact_revision_sha256": row["fact_revision_sha256"],
            "candidate_passage_sha256": row["candidate_passage_sha256"],
            "candidate_chunk_row_sha256": row["candidate_chunk_row_sha256"],
            "source_revision_sha256": row["source_revision_sha256"],
            "source_group_id": row["source_group_id"],
            "canonical_family": row["canonical_family"],
            "pair_tokens": row["pair_tokens"],
            "source_excerpt_relation": relation,
            "source_frontmatter_status": status,
            "source_document_approval": "pending_existing_document_review",
            "support": "none",
            "supported_fact_indices": [],
            "uncertain": False,
            "needs_external_context": False,
            "verdict": "negative",
            "reviewer": "Codex /root",
            "reviewer_note": note,
            "provider_calls": 0,
            "controller_admission": False,
            "train_admitted": False,
        })
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in decisions), encoding="utf-8")
    summary = {"schema": "question-pool-independent-negative-codex-review-v2", "status": "PASS_SEMANTIC_REVIEW_SOURCE_APPROVAL_PENDING", "decisions": len(decisions), "reviewer": "Codex /root", "provider_calls": 0, "source_excerpt_relation_counts": dict(sorted(relation_counts.items())), "source_frontmatter_status_counts": dict(sorted(status_counts.items())), "source_document_approval": "pending_existing_document_review", "false_negative_rejected_from_v1": "amendment-wave-019::independent-codex-v67::1", "controller_admission": False, "train_admitted": False}
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    input_paths = [IN, SHORTLIST_MANIFEST, ELIGIBLE, LABELS, V66, CHUNKS, TOKENIZER, ROOT / "tools/data/question_pool_admission_guard.py", ROOT / "tools/data/amendment_train_labels.py", HERE / "build_v2.py", HERE / "review_v2.py"]
    manifest = {"schema": "question-pool-independent-negative-codex-review-v2-manifest", "inputs": {p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p): sha(p) for p in input_paths}, "outputs": {p.name: sha(p) for p in (OUT, SUMMARY)}, "reviewer": "Codex /root", "provider_calls": 0, "controller_admission": False, "train_admitted": False}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
