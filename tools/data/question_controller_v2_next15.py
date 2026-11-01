"""Build the Codex-reviewed, hash-pinned next-15 question derivative."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tokenizers import Tokenizer

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_controller_v2_units import validate_candidate_labels
from tools.data.repair_reranker_dataset import audit_pair


PARENT_QUESTIONS = "reports/unified37-merged100-v3/questions.jsonl"
PARENT_SHA256 = "e0f007fa33a669a59bc3d73710051b3365ecdf63c97df1404bc9d757d87fd095"
SPLIT_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json"
SPLIT_SHA256 = "b298cc29624f44037b55321c46cf6da58b17a1ad4f3926de6d324351ddcda93c"
CROSSWALK_PATH = "reports/unified37-question-reconciliation-166-v7/merged100-bounded-unit-crosswalk.jsonl"
CROSSWALK_SHA256 = "d64d32261838663ed1c0581f68aac3209e7846c3734158ca38e4106fd74cf41d"
UNIT_PATH = "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
UNIT_SHA256 = "0d007ff2d3660ed9846b431ec35dc4e887aa479ad860496579bc431fdf3d3b16"
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"

SOURCES = {
    "ND-151-2024-PART1": {
        "md": "data/laws/unified37/v1/sources/markdown/ND-151-2024-PART1.md",
        "md_sha256": "d4a0e5e3b4664edd2fd3428b3fa01d007f079e3e22551b8a5656cefb86e76fd0",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-151-2024/151-cp.signed.pdf",
        "pdf_sha256": "6ec6583812e0db65512e04babd30e03c3bf48bf9752a59a88804ac32929552d3",
    },
    "TT-14-2025-BXD-PART2": {
        "md": "data/laws/unified37/v1/sources/markdown/TT-14-2025-BXD-PART2.md",
        "md_sha256": "15aa8a09f58cc643ba0935a8c872e3281ac8e7c2f61bd6701366675d9b330ee5",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-14-2025-bxd/14-bxd.pdf",
        "pdf_sha256": "44db08af8ee88dadba01fca824eaeb7d1bfaf438822359db1784db9c48f33ecc",
    },
    "TT-17-2026-BXD-PART2": {
        "md": "data/laws/unified37/v1/sources/markdown/TT-17-2026-BXD-PART2.md",
        "md_sha256": "da5e7a51801d134673ac3298d9f612df331e3564cfbdd02028f2b86afce303ce",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-17-2026-bxd/17-bxd.pdf",
        "pdf_sha256": "0b9924f28f47ce03ff2f841be06a641137af155fb1ec0a374cc07aa42ee69db5",
    },
    "ND-236-2026-PART1": {
        "md": "data/laws/unified37/v1/sources/markdown/ND-236-2026-PART1.md",
        "md_sha256": "9daab03448ceae7e0cb44a4f05abe09b2cb2b5716e5fae0cd449d26fc2f13403",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-236-2026/236-ndcp.signed.pdf",
        "pdf_sha256": "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a",
    },
    "ND-176-2024": {
        "md": "data/laws/unified37/v1/sources/markdown/ND-176-2024.md",
        "md_sha256": "082ff11ae9bd18fbc98fea95bc9fed038298ff2f53a208bb1392e0fc075112c4",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-176-2024/176-nd.signed.pdf",
        "pdf_sha256": "23705e4c5feac319726879b4a976fcd41b31bb5850ec38594e29735a0e86889b",
    },
}

PINS = {
    "unified37-pilot-b01-013": "1926ca7491b30df9cd559e715252c0218d209e181d894d9919dddc169bf5b10a",
    "unified37-pilot-b01-014": "5cb11cf1ef11c150c8bea29c40f64723c255738ea33f0adc0b5b39a63ef76947",
    "unified37-pilot-b01-015": "f1b1071a379c4bfb48c8ac5a6ed536a383c01ae675185c3c7813d3a4dc5aab0c",
    "unified37-pilot-b01-016": "1cf9c83923312105c4b2a66d28be23e30536ed1746eb145fb80407877e245ad6",
    "unified37-pilot-b01-017": "2f8a8d61b64fdfd32c30d88e07fb4e8f2dc61b20f4da4fd2cf34c5b09fcac8b7",
    "unified37-pilot-b01-018": "bcfc0c6e2307c74e4aae9cdffa853150480730c3d5401863378c7958de76e6df",
    "unified37-pilot-b01-019": "7cab3774632b517c2aebe3b6ef312cf94dc1d1ececa05509dfaa45d166fd2b11",
    "unified37-pilot-b01-020": "a9f7ece0442bc58d336123fe0d377e57c3a03ea5187dd02bee9d76f1d3d710d8",
    "unified37-pilot-b01-021": "871ec55eb4a7051111c545fafeed5b06ab201d800bca5e7cb95b74d59a2da59c",
    "unified37-pilot-b01-022": "72ea623e45d79d0c364bee76d58e2be1139e2fd70c613bb5e597e9e89994414a",
    "unified37-pilot-b01-023": "25d1144ac7ffce85892501af4fae6aa1d31283de547f51713e673b28e19481ea",
    "unified37-pilot-b01-024": "5fce44862f683933dcd4d06ee88140bb09bfc3b7a21428fee9701faa81dcab21",
    "unified37-pilot-b01-025": "bf09940619d4228cf3b602c54453beb21b26ccb6eae581f2eeb811df94418eed",
    "unified37-pilot50-026": "831669e68c71451f4835ed7846a8e29f12406db064593b8c3c31824ebef1db15",
    "unified37-pilot50-027": "d43318d4cf98bde968d0aad8a918cd9ed8f37e711321659d90feae89b553c34e",
}

PAGE_BY_ID = {
    **{f"unified37-pilot-b01-{n:03d}": 9 for n in (13, 14)},
    **{f"unified37-pilot-b01-{n:03d}": 11 for n in (15, 16)},
    "unified37-pilot-b01-017": 12, "unified37-pilot-b01-018": 12,
    "unified37-pilot-b01-019": 19, "unified37-pilot-b01-020": 19,
    "unified37-pilot-b01-021": 28, "unified37-pilot-b01-022": 29,
    "unified37-pilot-b01-023": 6, "unified37-pilot-b01-024": 6,
    "unified37-pilot-b01-025": 14,
    "unified37-pilot50-026": 1, "unified37-pilot50-027": 2,
}

DOC_BY_ID = {
    **{f"unified37-pilot-b01-{n:03d}": "ND-151-2024-PART1" for n in range(13, 19)},
    **{f"unified37-pilot-b01-{n:03d}": "TT-14-2025-BXD-PART2" for n in range(19, 23)},
    **{f"unified37-pilot-b01-{n:03d}": "TT-17-2026-BXD-PART2" for n in (23, 24)},
    "unified37-pilot-b01-025": "ND-236-2026-PART1",
    "unified37-pilot50-026": "ND-176-2024", "unified37-pilot50-027": "ND-176-2024",
}

IMAGE_DIR = "tmp-question-controller-pdf-check/next15-source-pages"
IMAGE_HASHES = {
    "ND-151-2024-PART1-p9.png": "f28da368f07cf29fcb1804b4cf4449adfd58492d301a39f9db2a73fc0f3972f1",
    "ND-151-2024-PART1-p11.png": "9ca63aeb83fac98c032535d538d33d5829478298f4968e4690f835d89177d243",
    "ND-151-2024-PART1-p12.png": "702ef4ce12f11b94870501600bb5ccdd1c6b134c510100bab4676ad10bad1373",
    "TT-14-2025-BXD-PART2-p19.png": "31a2fe9b8993384439d608c0666924f80fab31946d33597af9bbbedcd13467c2",
    "TT-14-2025-BXD-PART2-p28.png": "8c92c2128230afda331d57982b3f8a87291888bdc81213d59ee051b07cfd9d23",
    "TT-14-2025-BXD-PART2-p29.png": "1b3a3ed5eed97957835da936e61a21dd4886aab73aeb48c0037e5117a5b01b4e",
    "TT-17-2026-BXD-PART2-p6.png": "0cd42796c46294b7b705fdf5696fa259ff5cf2278cda3b6926ddee2367e3a940",
    "ND-236-2026-PART1-p14.png": "2281bcfaab2effd2bc345d2e569054e6e360199c414a58e9a59d3f85c463a298",
    "ND-176-2024-p1.png": "4e34c854ad5877217c8fa7d3764b2136a9e6f0ac8a7f1b45c9a1a2567088b3a5",
    "ND-176-2024-p2.png": "939209e04eb0254f3d4231d457df8ccc00953bc30819c81bcd0a6dcc72107d82",
}

# Keep the original source quote intact as the evidence span. Split only the
# answer requirements so a candidate that supports a genuine subset can be
# labeled partial rather than being mislabeled negative.
FACT_GROUPS = {
    "unified37-pilot-b01-013": [
        "Số và ngày, tháng, năm xuất hóa đơn.",
        "Tên, mã số thuế, địa chỉ và số điện thoại của người bán.",
        "Tên và địa chỉ người mua.", "Tên hàng hóa.",
    ],
    "unified37-pilot-b01-014": [
        "Họ tên, số định danh cá nhân, ngày sinh, quốc tịch và nơi cư trú của người điều khiển.",
        "Số, hạng và cơ quan cấp giấy phép lái xe.",
        "Số chứng chỉ bồi dưỡng kiến thức pháp luật về giao thông đường bộ.",
        "Cơ sở đào tạo và cấp chứng chỉ bồi dưỡng.",
        "Thông tin về kết quả khám sức khỏe người điều khiển.",
    ],
    "unified37-pilot-b01-015": [
        "Thời gian quản lý, đơn vị vận tải, biển số xe, họ tên và số giấy phép lái xe.",
        "Loại hình hoạt động, thời điểm bắt đầu, thời điểm kết thúc và thời gian lái xe.",
    ],
    "unified37-pilot-b01-016": [
        "Số vụ tai nạn.", "Số người chết và số người bị thương.",
        "Tài sản bị thiệt hại.", "Phân loại tai nạn và hệ số an toàn giao thông đường bộ.",
    ],
    "unified37-pilot-b01-017": [
        "Họ tên, số định danh cá nhân và ngày sinh.",
        "Tình trạng hành nghề lái xe ô tô và nơi làm việc nếu hành nghề.",
        "Nơi khám sức khỏe và thời gian khám.",
        "Kết quả khám lâm sàng và cận lâm sàng.",
        "Kết luận sức khỏe.",
    ],
    "unified37-pilot-b01-018": [
        "Thông tin cá nhân và cư trú của người học/lái xe.",
        "Thông tin khóa đào tạo, cơ sở đào tạo, hoàn thành khóa học, kỳ thi và kết quả trúng tuyển.",
        "Thông tin cấp, đổi, cấp lại giấy phép: ngày tháng, cơ quan, hạng, thời hạn và số phôi.",
    ],
    "unified37-pilot-b01-019": [
        "Thời hạn rà soát, lập danh sách và bàn giao hồ sơ là 10 ngày kể từ ngày ban hành quyết định giải thể.",
        "Cơ sở phải rà soát, lập danh sách thí sinh đã được cấp chứng chỉ hoặc xác nhận hoàn thành khóa học, rồi bàn giao hồ sơ học viên đang quản lý cho Sở Xây dựng.",
    ],
    "unified37-pilot-b01-021": [
        "Dữ liệu được lưu là dữ liệu về bồi dưỡng, kiểm tra và cấp chứng chỉ tại cơ sở bồi dưỡng kiến thức pháp luật giao thông đường bộ.",
        "Thời hạn lưu trữ tối thiểu là 03 năm.",
    ],
    "unified37-pilot-b01-022": [
        "Dữ liệu quản lý DAT tại Cục Đường bộ Việt Nam.",
        "Thời hạn lưu trữ tối thiểu là 03 năm.",
    ],
    "unified37-pilot50-026": [
        "Nguồn được hỏi là kinh phí thu từ xử phạt vi phạm hành chính về trật tự, an toàn giao thông đường bộ sau khi nộp ngân sách.",
        "Bộ Công an là một trong các cơ quan được sử dụng nguồn kinh phí đó.",
    ],
    "unified37-pilot50-027": [
        "Nguồn kinh phí gồm tiền xử phạt vi phạm hành chính về trật tự, an toàn giao thông đường bộ và tiền đấu giá biển số sau khi nộp ngân sách.",
        "Quy định áp dụng cho kinh phí của Bộ Công an.",
        "Việc dự toán, quản lý, sử dụng và quyết toán theo quy định ngân sách nhà nước đối với hoạt động thuộc lĩnh vực an ninh và trật tự, an toàn xã hội.",
    ],
}

PARTIALS = {
    "unified37-pilot-b01-015": {
        "ND-151-2024-PART1::dieu_11::khoan_7::0092": ([0], "Đoạn này nêu họ tên và số giấy phép lái xe của người điều khiển; không nêu các trường về thời điểm hoạt động và thời gian lái xe của nhóm dữ liệu quản lý thời gian."),
    },
    "unified37-pilot-b01-017": {
        "ND-151-2024-PART1::dieu_11::khoan_7::0092": ([0, 4], "Đoạn này chỉ có thông tin định danh người điều khiển và nhắc chung kết quả khám sức khỏe; không có tình trạng hành nghề, nơi/thời gian khám, kết quả lâm sàng/cận lâm sàng hay kết luận chi tiết."),
        "ND-151-2024-PART1::dieu_11::khoan_6::diem_a::0090": ([0], "Đoạn này có thông tin định danh và cư trú của người học/lái xe, nhưng không phải danh mục dữ liệu sức khỏe."),
    },
    "unified37-pilot-b01-019": {
        "TT-14-2025-BXD-PART2::dieu_16::khoan_2::diem_a::0109": ([0], "Cùng nêu thời hạn 10 ngày, nhưng tính từ ngày quyết định thu hồi giấy phép có hiệu lực và áp dụng cho trường hợp thu hồi, không phải giải thể."),
    },
    "unified37-pilot-b01-021": {
        "TT-14-2025-BXD-PART2::dieu_27::khoan_1::diem_a::0201": ([1], "Cũng nêu thời hạn lưu trữ DAT 03 năm, nhưng tại cơ sở đào tạo lái xe; không phải loại dữ liệu bồi dưỡng, kiểm tra, cấp chứng chỉ tại cơ sở được hỏi."),
    },
    "unified37-pilot-b01-022": {
        "TT-14-2025-BXD-PART2::dieu_27::khoan_1::diem_a::0201": ([1], "Cùng nêu DAT lưu tối thiểu 03 năm, nhưng ở cơ sở đào tạo lái xe chứ không phải dữ liệu DAT tại Cục Đường bộ Việt Nam."),
    },
    "unified37-pilot50-026": {
        "ND-176-2024::dieu_9::khoan_1::0055": ([1], "Đoạn này nói Bộ Công an tổ chức việc quản lý, sử dụng cùng nguồn thu, nhưng không phải danh sách cơ quan được sử dụng kinh phí tại khoản 1 Điều 2."),
    },
    "unified37-pilot50-027": {
        "ND-176-2024::dieu_4::khoan_2::0011": ([0], "Đoạn này cùng đề cập kinh phí xử phạt giao thông và việc quản lý/quyết toán, nhưng nói về phân bổ ngân sách địa phương; không xác nhận kinh phí của Bộ Công an hay phân loại lĩnh vực an ninh, trật tự."),
        "ND-176-2024::dieu_9::khoan_1::0055": ([0, 1], "Đoạn này xác nhận Bộ Công an tổ chức quản lý, sử dụng nguồn thu xử phạt và đấu giá, nhưng không nêu quy tắc ngân sách theo lĩnh vực an ninh, trật tự."),
    },
}

# These are explicit, question-scoped Codex crosswalk reviews of existing
# bounded-ledger rows. They do not append to or rewrite the Silver unit ledger.
MANUAL_UNIT_REVIEWS = {
    "unified37-pilot-b01-020": {
        "unit_ids": ["8e6a498133eb0d9f129a48f6e84e6789f6100213"],
        "decision": "REVIEWED_EXISTING_UNIT_SUPPORTS_REQUIRED_FACT_SCOPE",
        "rationale": "The existing source-backed unit is the exact Điều 16 khoản 3 điểm a body; it includes the precise obligation to continue managing the students. The parent crosswalk was scoped-partial because its older question fact was only a phrase; this derivative pins the question-level fact and does not promote the whole unit or mutate the bounded ledger.",
    },
    "unified37-pilot-b01-022": {
        "unit_ids": ["5c4c20de813e9e53f5292d8d5fa4e54231aa4078"],
        "decision": "REVIEWED_EXISTING_UNIT_SUPPORTS_REQUIRED_FACT_SCOPE",
        "rationale": "The existing source-backed unit is the exact Điều 27 khoản 4 điểm a body and explicitly gives Cục Đường bộ Việt Nam DAT retention as at least 03 years. The other selected unit concerns a different 10-year data category and is not used.",
    },
    "unified37-pilot-b01-024": {
        "unit_ids": [
            "b947974717abb086babc2a730cece1eb83db9d0d",
            "51d2aeacef75877f2b4ab3fa93cfe9b46010a51d",
        ],
        "decision": "REVIEWED_EXISTING_UNITS_SUPPORT_ALL_REQUIRED_FACT_SCOPE",
        "rationale": "The two existing unit facts from the exact Điều 8 khoản 3 amended text cover the electronic return channels for certificates issued by Sở Xây dựng and the supplemental paper copy on request. Both point to the same verified PDF page and source paragraph; adjacent unit facts about a different issuer/return route are excluded.",
    },
}


class NextFifteenReviewError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(row: dict[str, Any]) -> str:
    return _sha(json.dumps(row, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _norm(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[\s\S]*?-->", " ", text, flags=re.IGNORECASE)
    return " ".join(text.split())


def build_next15_rows(root: Path, *, tokenizer_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    root = root.resolve()
    parent_path = root / PARENT_QUESTIONS
    parent_bytes = parent_path.read_bytes()
    if _sha(parent_bytes) != PARENT_SHA256:
        raise NextFifteenReviewError("merged100_parent_hash_mismatch")
    for path, expected, name in ((SPLIT_PATH, SPLIT_SHA256, "split"),
                                 (CROSSWALK_PATH, CROSSWALK_SHA256, "crosswalk"),
                                 (UNIT_PATH, UNIT_SHA256, "unit_ledger"),
                                 (str(tokenizer_path), TOKENIZER_SHA256, "tokenizer")):
        if _sha((root / path).read_bytes() if not Path(path).is_absolute() else Path(path).read_bytes()) != expected:
            raise NextFifteenReviewError(f"{name}_parent_hash_mismatch")
    for doc_id, binding in SOURCES.items():
        md_path = Path(binding["md"])
        if _sha((md_path if md_path.is_absolute() else root / md_path).read_bytes()) != binding["md_sha256"]:
            raise NextFifteenReviewError(f"source_markdown_hash_mismatch:{doc_id}")
        pdf_path = Path(binding["pdf"])
        if _sha((pdf_path if pdf_path.is_absolute() else root / pdf_path).read_bytes()) != binding["pdf_sha256"]:
            raise NextFifteenReviewError(f"source_pdf_hash_mismatch:{doc_id}")
    image_hashes = {}
    for filename, expected in IMAGE_HASHES.items():
        image_path = root / IMAGE_DIR / filename
        if _sha(image_path.read_bytes()) != expected:
            raise NextFifteenReviewError(f"source_page_image_hash_mismatch:{filename}")
        image_hashes[filename] = expected

    parent_rows = _read_jsonl(parent_path)
    parent_by_id = {row["id"]: row for row in parent_rows}
    if len(parent_by_id) != 100 or len(PINS) != 15:
        raise NextFifteenReviewError("parent_question_count_or_selected_batch_invalid")
    crosswalk = {row["question_id"]: row for row in _read_jsonl(root / CROSSWALK_PATH)
                 if row.get("question_id") in PINS}
    if len(crosswalk) != len(PINS):
        raise NextFifteenReviewError("root_reviewed_crosswalk_rows_missing")
    ledger_rows = _read_jsonl(root / UNIT_PATH)
    ledger = {row["stable_unit_id"]: row for row in ledger_rows}
    split_rows = json.loads((root / SPLIT_PATH).read_text(encoding="utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in split_rows}
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    normalized_source = {doc: _norm((root / Path(source["md"])).read_text(encoding="utf-8-sig"))
                         for doc, source in SOURCES.items()}
    output: list[dict[str, Any]] = []
    manual_unit_review_rows: list[dict[str, Any]] = []

    for question_id, expected_hash in PINS.items():
        parent = parent_by_id.get(question_id)
        if parent is None or _canonical_hash(parent) != expected_hash:
            raise NextFifteenReviewError(f"question_parent_hash_mismatch:{question_id}")
        mapping = crosswalk[question_id]
        source_doc = DOC_BY_ID[question_id]
        source = SOURCES[source_doc]
        original_fact = (parent.get("required_facts") or [])[0]
        quote = original_fact.get("source_quote")
        if not isinstance(quote, str) or _norm(quote) not in normalized_source[source_doc]:
            raise NextFifteenReviewError(f"source_quote_not_in_pinned_markdown:{question_id}")
        if source_doc != "ND-176-2024" and not any(
                f"<!-- tc_page: {PAGE_BY_ID[question_id]} " in line
                for line in (root / Path(source["md"])).read_text(encoding="utf-8-sig").splitlines()):
            raise NextFifteenReviewError(f"source_page_marker_missing:{question_id}")

        bounded_ids = mapping.get("exact_quote_unit_ids")
        unit_review = MANUAL_UNIT_REVIEWS.get(question_id)
        if unit_review:
            bounded_ids = unit_review["unit_ids"]
        unit_ok = (mapping.get("global_train_admitted") is False
                   and isinstance(bounded_ids, list) and bool(bounded_ids)
                   and all(unit_id in ledger for unit_id in bounded_ids))
        if unit_ok:
            positive_parent = next(c for c in parent["candidates"] if c.get("label") == "positive")
            exact_split = split_by_chunk.get(positive_parent["chunk_id"])
            unit_ok = bool(exact_split) and all(
                ledger[unit_id].get("canonical_family") == exact_split.get("canonical_family")
                and ledger[unit_id].get("body_sha256_verified") is True
                and any(record.get("chunk_id") == positive_parent["chunk_id"]
                        for record in ledger[unit_id].get("source_records", []))
                and _norm(quote) in _norm(ledger[unit_id].get("text", ""))
                for unit_id in bounded_ids)
        unit_review_record = None
        if unit_review:
            unit_review_record = {
                "schema": "question-controller-manual-unit-crosswalk-review-v1",
                "question_id": question_id,
                "question_sha256": expected_hash,
                "parent_crosswalk_sha256": _canonical_hash(mapping),
                "parent_unit_ledger_sha256": UNIT_SHA256,
                "positive_chunk_id": next(c["chunk_id"] for c in parent["candidates"]
                                          if c.get("label") == "positive"),
                "required_quote_sha256": _sha(quote.encode("utf-8")),
                "unit_ids": bounded_ids,
                "unit_hashes": {unit_id: _canonical_hash(ledger[unit_id]) for unit_id in bounded_ids},
                "decision": unit_review["decision"],
                "rationale": unit_review["rationale"],
                "reviewer": "Codex /root",
                "source_pdf_sha256": source["pdf_sha256"],
                "source_page": PAGE_BY_ID[question_id],
                "unit_ledger_mutated": False,
                "provider_calls": 0,
            }
            if not unit_ok:
                raise NextFifteenReviewError(f"manual_unit_review_evidence_invalid:{question_id}")
            manual_unit_review_rows.append(unit_review_record)

        fact_texts = FACT_GROUPS.get(question_id, [original_fact.get("text") or quote])
        facts = []
        for fact_text in fact_texts:
            facts.append({
                "text": fact_text, "quote": quote,
                "source_quote_sha256": _sha(quote.encode("utf-8")),
                "bounded_unit_ids": bounded_ids if isinstance(bounded_ids, list) else [],
                "bounded_unit_scope": "root-reviewed question mapping; answer requirement scoped from exact source quote",
                "canonical_family": (ledger[bounded_ids[0]]["canonical_family"]
                                     if unit_ok else parent["candidates"][0].get("canonical_family")),
                "source_markdown_path": source["md"],
                "source_markdown_sha256": source["md_sha256"],
                "source_image_verification": {
                    "verified": True, "method": "PDF_PAGE_IMAGE_REVIEW",
                    "physical_page": PAGE_BY_ID[question_id],
                    "image_path": f"{IMAGE_DIR}/{source_doc}-p{PAGE_BY_ID[question_id]}.png",
                    "image_sha256": IMAGE_HASHES[f"{source_doc}-p{PAGE_BY_ID[question_id]}.png"],
                    "pdf_path": source["pdf"], "pdf_sha256": source["pdf_sha256"],
                    "reviewer": "Codex /root",
                },
                "crosswalk_row_sha256": _canonical_hash(unit_review_record or mapping),
            })

        row = copy.deepcopy(parent)
        row["revision"] = "question-controller-next15-r1"
        row["parent_question_sha256"] = expected_hash
        row["required_facts"] = facts
        row["fact_revision_sha256"] = fact_revision(facts)
        row["candidate_verdicts_invalidated"] = True
        row["reviewer"] = "Codex /root"
        row["review_provenance"] = "Codex source/fact/candidate review against hash-pinned Markdown, visually reviewed PDF page images, exact split rows and crosswalk; provider calls 0."
        row["source_validity_scope"] = "Only the cited page of the pinned PDF was visually checked; this does not approve a whole OCR edition or establish current legal validity."
        row["provider_calls"] = 0
        candidates = []
        for old in parent["candidates"]:
            candidate = copy.deepcopy(old)
            chunk_id = candidate["chunk_id"]
            split = split_by_chunk.get(chunk_id)
            if not split:
                raise NextFifteenReviewError(f"exact_split_row_missing:{question_id}:{chunk_id}")
            if split.get("canonical_family") != candidate.get("canonical_family"):
                raise NextFifteenReviewError(f"candidate_family_mismatch:{question_id}:{chunk_id}")
            if split.get("split") != "train" or split.get("train_admitted") is not True:
                raise NextFifteenReviewError(f"candidate_not_exactly_train_admitted:{question_id}:{chunk_id}")
            candidate["source_group_id"] = split.get("source_group_id")
            candidate["source_revision_sha256"] = split.get("selected37_markdown_sha256") or source.get("md_sha256")

            partial = PARTIALS.get(question_id, {}).get(chunk_id)
            if candidate.get("label") == "positive":
                label, supported, reason = "positive", list(range(len(facts))), None
            elif partial:
                label, supported, reason = "partial", partial[0], partial[1]
            else:
                label, supported = "negative", []
                reason = "Đoạn này không hỗ trợ thành phần đáp án được hỏi sau khi đối chiếu toàn bộ query và passage."
            candidate.update({
                "label": label, "verified": True, "uncertain": False,
                "supported_fact_indexes": supported, "supported_fact_indices": supported,
                "reason": reason, "reviewer": "Codex /root",
                "review_provenance": "Candidate independently rejudged against current fact revision and full legal passage; provider calls 0.",
                "fact_revision_sha256": row["fact_revision_sha256"],
                "passage_sha256": _sha(candidate["passage"].encode("utf-8")),
                "source_passage_sha256": _sha(str(candidate.get("source_passage") or candidate["passage"]).encode("utf-8")),
            })
            visible_quotes = [fact["quote"] for fact in facts] if label == "positive" else []
            audit = audit_pair(tokenizer, row["query"], candidate["passage"], visible_quotes, max_length=384)
            entire_visible = (audit["encoded_pair_tokens"] <= 384
                              and audit["passage_visible_char_end"] >= len(candidate["passage"]))
            if label == "positive" and not audit["all_evidence_visible"]:
                raise NextFifteenReviewError(f"positive_quote_not_visible:{question_id}:{chunk_id}")
            if not entire_visible:
                raise NextFifteenReviewError(f"candidate_pair_truncated:{question_id}:{chunk_id}")
            candidate["merge_runtime_pair384"] = {
                "tokens": audit["encoded_pair_tokens"], "max_length": 384,
                "tokenizer_sha256": TOKENIZER_SHA256, "entire_passage_visible": True,
                "quote_checks": audit["quote_checks"],
            }
            candidate["runtime_pair384"] = candidate["merge_runtime_pair384"]
            candidates.append(candidate)

        counts = validate_candidate_labels([{
            "label": c["label"], "supported_fact_indices": c["supported_fact_indexes"],
            "passage": c["passage"], "reason": c.get("reason"),
            "verified": c["verified"], "uncertain": c["uncertain"],
        } for c in candidates], fact_count=len(facts))
        if counts.get("positive") != 1 or counts.get("negative", 0) < 2:
            raise NextFifteenReviewError(f"candidate_label_counts_not_trainable:{question_id}:{counts}")
        normalized_negative_passages = {
            " ".join(c["passage"].split()).casefold()
            for c in candidates if c["label"] == "negative"
        }
        if len(normalized_negative_passages) < 2:
            raise NextFifteenReviewError(f"negative_passages_not_distinct:{question_id}")
        positive = next(c for c in candidates if c["label"] == "positive")
        positive_audit = audit_pair(tokenizer, row["query"], positive["passage"],
                                    [fact["quote"] for fact in facts], max_length=384)
        row["pair384_audit"] = {
            "passed": positive_audit["all_evidence_visible"] and positive_audit["encoded_pair_tokens"] <= 384,
            "query_passage_tokens": positive_audit["encoded_pair_tokens"], "max_length": 384,
            "pair_mode": "query_passage", "tokenizer_sha256": TOKENIZER_SHA256,
            "quote_checks": positive_audit["quote_checks"],
            "truncated_pair_tokens": positive_audit["untruncated_pair_tokens"],
        }
        row["candidates"] = candidates
        row["label_counts"] = counts
        row["source_valid"] = True
        row["gate_results"] = {
            "source": True, "unit": unit_ok, "labels": True,
            "pair384": row["pair384_audit"]["passed"],
            "split_witness": False, "protected_scope": False,
            "controller_admission": False,
        }
        row["gate_valid"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["assessment_status"] = "source_and_semantic_gates_verified"
        row["blockers"] = ["pending_exact_split_and_protected_scope_review"]
        if not unit_ok:
            row["blockers"] = ["bounded_unit_mapping_not_certified"]
            row["assessment_status"] = "source_reviewed_blocked"
        if not row["pair384_audit"]["passed"]:
            raise NextFifteenReviewError(f"positive_pair384_failed:{question_id}")
        output.append(row)

    receipt = {
        "schema": "question-controller-next15-review-v1",
        "question_ids": list(PINS), "question_count": len(output),
        "source_markdown_hashes": {doc: item["md_sha256"] for doc, item in SOURCES.items()},
        "source_pdf_hashes": {doc: item["pdf_sha256"] for doc, item in SOURCES.items()},
        "source_page_image_hashes": image_hashes,
        "tokenizer_sha256": TOKENIZER_SHA256, "provider_calls": 0,
        "reviewer": "Codex /root", "gold_test_text_opened": False,
        "source_pages_visually_reviewed": sorted({f"{DOC_BY_ID[qid]}:{PAGE_BY_ID[qid]}" for qid in PINS}),
        "manual_unit_crosswalk_reviews": manual_unit_review_rows,
        "source_editions_promoted": False,
    }
    if parent_path.read_bytes() != parent_bytes:
        raise NextFifteenReviewError("parent_questions_mutated")
    return output, receipt
