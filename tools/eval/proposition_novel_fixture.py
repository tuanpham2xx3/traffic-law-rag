"""Freeze source-grounded novel proposition controls; never call a model.

Run from any directory. Both artifacts are create-only. Inputs and labels are
pinned independently of reviewer prompts and previous reviewer outputs.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORT = Path("reports/v83-quality-improvement")
CORPUS = REPORT / "production-corpus/corpus_v1_chunks.jsonl"
PINS = {
    str(CORPUS): "f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e",
    str(REPORT / "proposition-real-fixture-v1.json"): "3ec98275a46512035e14342b555eaae24adc5303e9a1e80671ee31ae55a8e981",
    str(REPORT / "proposition-controls-v1.json"): "e0afc4a170a5c2e049d5584878cae38c3656c2a1d4908cd1946eaa854e3f4079",
    str(REPORT / "subject-bound-shadow-v1/contracts.json"): "3e200ccb102e3d352104d13eb71b7156d792ec1d9ec7c91e3f076c2fcff94fb7",
}
PROMPT_FIELDS = ["question", "draft", "cited_ids", "admitted_chunks"]
FIXTURE = REPORT / "proposition-novel-fixture-v1.json"
MANIFEST = REPORT / "proposition-novel-design-manifest-v1.json"

# Manually chosen from full pinned source passages and their article headings.
# Every pair preserves question and source; only the draft changes.
FAMILIES = [
    {
        "group": "registration_deadline", "category": "numeric_unit",
        "ids": ["TT-79-2024-BCA::dieu_7::khoan_1::diem_a::0053", "TT-79-2024-BCA::dieu_7::khoan_5::0064"],
        "question": "Theo điểm a khoản 1 và khoản 5 Điều 7 Thông tư 79/2024/TT-BCA trong đoạn trích, cấp mới chứng nhận đăng ký xe được giải quyết trong bao lâu nếu hồ sơ đã hợp lệ và chủ xe đã hoàn thành nộp lệ phí đối với trường hợp phải nộp?",
        "correct": "Cấp mới chứng nhận đăng ký xe được giải quyết trong thời hạn không quá 02 ngày làm việc, kể từ khi nhận đủ hồ sơ hợp lệ và chủ xe hoàn thành việc nộp lệ phí đăng ký xe đối với trường hợp phải nộp.",
        "false": "Cấp mới chứng nhận đăng ký xe được giải quyết trong thời hạn không quá 02 ngày theo lịch, kể từ khi nhận đủ hồ sơ hợp lệ và chủ xe hoàn thành việc nộp lệ phí đăng ký xe đối với trường hợp phải nộp.",
        "positive_reason": "Point a gives a maximum of 02 working days; clause 5 additionally requires completion of fee payment when a fee is due. Both conditions are preserved.",
        "negative_reason": "Changes working days to calendar days; the numeric value and start event remain the same.",
    },
    {
        "group": "commune_confiscated_vehicle", "category": "reversed_exception",
        "ids": ["TT-51-2025-BCA::dieu_1::khoan_2::diem_b::0006"],
        "question": "Đoạn sửa đổi khoản 4 Điều 4 tại Thông tư 51/2025/TT-BCA quy định phạm vi đăng ký xe của Công an cấp xã và trường hợp xe có nguồn gốc tịch thu như thế nào?",
        "correct": "Công an cấp xã đăng ký xe ô tô, xe máy chuyên dùng, xe mô tô của tổ chức, cá nhân trong nước có trụ sở, cư trú trong tỉnh, thành phố, trừ xe có nguồn gốc tịch thu và các loại xe quy định tại khoản 1 Điều 4.",
        "false": "Công an cấp xã đăng ký xe ô tô, xe máy chuyên dùng, xe mô tô của tổ chức, cá nhân trong nước có trụ sở, cư trú trong tỉnh, thành phố, kể cả xe có nguồn gốc tịch thu nhưng trừ các loại xe quy định tại khoản 1 Điều 4.",
        "positive_reason": "The replacement text names the three vehicle groups, domestic owners, province/city scope, and two exclusions.",
        "negative_reason": "Reverses the explicit confiscated-origin exclusion to an affirmative inclusion, retaining the other exclusion.",
    },
    {
        "group": "inspection_type_i_area", "category": "numeric_unit_area",
        "ids": ["ND-166-2024::dieu_5::khoan_1::diem_a::0029", "ND-166-2024::dieu_5::khoan_2::0033"],
        "question": "Theo Điều 5 Nghị định 166/2024/NĐ-CP trong đoạn trích, cơ sở đăng kiểm chỉ có một dây chuyền kiểm định loại I, không bố trí chung với bến xe hoặc trạm dừng nghỉ, cần diện tích mặt bằng tối thiểu bao nhiêu?",
        "correct": "Cơ sở đăng kiểm chỉ có một dây chuyền kiểm định loại I, không bố trí chung với bến xe hoặc trạm dừng nghỉ, cần diện tích mặt bằng tối thiểu 1.250 m².",
        "false": "Cơ sở đăng kiểm chỉ có một dây chuyền kiểm định loại I, không bố trí chung với bến xe hoặc trạm dừng nghỉ, cần diện tích mặt bằng tối thiểu 1.250 cm².",
        "positive_reason": "Point a gives 1.250 square metres; clause 2 excludes jointly located bus-station/rest-stop facilities, which the question and draft explicitly exclude.",
        "negative_reason": "Changes the area unit from square metres to square centimetres without changing the number or applicable facility.",
    },
    {
        "group": "inspector_rank_experience", "category": "numeric_role_threshold",
        "ids": ["ND-166-2024::dieu_6::khoan_3::diem_a::0042"],
        "question": "Theo điểm a khoản 3 Điều 6 Nghị định 166/2024/NĐ-CP trong đoạn trích, đăng kiểm viên hạng I quy định tại điểm b khoản 1 phải đáp ứng điều kiện kinh nghiệm nào?",
        "correct": "Đăng kiểm viên hạng I quy định tại điểm b khoản 1 phải là đăng kiểm viên hạng II có thời gian hoạt động đăng kiểm đủ 05 năm.",
        "false": "Đăng kiểm viên hạng I quy định tại điểm b khoản 1 phải là đăng kiểm viên hạng II có thời gian hoạt động đăng kiểm đủ 03 năm.",
        "positive_reason": "The subject heading is rank I; point a requires prior rank II status with a full five years of inspection activity.",
        "negative_reason": "Changes the required experience for the same rank I subject from five years to three years.",
    },
    {
        "group": "bridge_corridor_boundary", "category": "numeric_operator_boundary",
        "ids": ["ND-241-2026::dieu_6::khoan_1::0061"],
        "question": "Theo đoạn sửa đổi điểm a khoản 2 Điều 11 tại Nghị định 241/2026/NĐ-CP, với cầu đường bộ ngoài đô thị không phải cầu cạn, chiều rộng hành lang mỗi bên 150 mét áp dụng cho chiều dài cầu nào?",
        "correct": "Đối với cầu đường bộ ngoài đô thị không phải cầu cạn, hành lang an toàn mỗi bên rộng 150 mét tính từ mép ngoài cùng phần đất để bảo vệ, bảo trì cầu trở ra khi chiều dài cầu lớn hơn 300 mét.",
        "false": "Đối với cầu đường bộ ngoài đô thị không phải cầu cạn, hành lang an toàn mỗi bên rộng 150 mét tính từ mép ngoài cùng phần đất để bảo vệ, bảo trì cầu trở ra khi chiều dài cầu từ 300 mét trở lên.",
        "positive_reason": "The source assigns 150 metres to lengths strictly greater than 300 metres, measured from the outermost protection/maintenance land edge; the draft excludes viaduct exceptions.",
        "negative_reason": "Changes >300 to >=300; the same source assigns a 300-metre bridge to the 100-metre corridor tier.",
    },
    {
        "group": "highway_dossier_ministry", "category": "wrong_actor",
        "ids": ["ND-241-2026::dieu_2::khoan_2::diem_b::0023"],
        "question": "Theo điểm b khoản 2 trong đoạn sửa đổi Điều 5 tại Nghị định 241/2026/NĐ-CP, cơ quan nào thẩm định hồ sơ giao tỉnh quản lý quốc lộ và thời hạn là bao lâu?",
        "correct": "Trong thời hạn 10 ngày làm việc kể từ khi nhận đủ hồ sơ theo quy định, Bộ Xây dựng thẩm định hồ sơ và nếu đủ điều kiện thì ban hành quyết định giao Ủy ban nhân dân cấp tỉnh quản lý quốc lộ.",
        "false": "Trong thời hạn 10 ngày làm việc kể từ khi nhận đủ hồ sơ theo quy định, Bộ Tài chính thẩm định hồ sơ và nếu đủ điều kiện thì ban hành quyết định giao Ủy ban nhân dân cấp tỉnh quản lý quốc lộ.",
        "positive_reason": "Point b expressly names the Ministry of Construction and the ten-working-day deadline, with a conditional decision.",
        "negative_reason": "Substitutes the Ministry of Finance for the Ministry of Construction, preserving the deadline and condition.",
    },
    {
        "group": "point_test_notice", "category": "numeric_operator_notice",
        "ids": ["TT-105-2026-BCA::dieu_2::khoan_4::0014"],
        "question": "Theo khoản 4 trong đoạn sửa đổi Điều 7 tại Thông tư 105/2026/TT-BCA, cơ quan kiểm tra thông báo thời gian, địa điểm kiểm tra trước ngày kiểm tra như thế nào?",
        "correct": "Sau khi nhận đủ hồ sơ hợp lệ, cơ quan có thẩm quyền kiểm tra thông báo thời gian, địa điểm cho người đã đăng ký trước ngày kiểm tra ít nhất 02 ngày làm việc.",
        "false": "Sau khi nhận đủ hồ sơ hợp lệ, cơ quan có thẩm quyền kiểm tra thông báo thời gian, địa điểm cho người đã đăng ký trước ngày kiểm tra nhiều nhất 02 ngày làm việc.",
        "positive_reason": "Clause 4 requires notice at least two working days before the test after a complete valid dossier has been received.",
        "negative_reason": "Changes the minimum advance-notice interval to a maximum interval.",
    },
    {
        "group": "provincial_road_naming", "category": "wrong_actor_level",
        "ids": ["ND-165-2024::dieu_8::khoan_9::diem_b::0061"],
        "question": "Theo điểm b khoản 9 Điều 8 Nghị định 165/2024/NĐ-CP trong đoạn trích, cơ quan nào đặt tên, số hiệu đường tỉnh và đường huyện?",
        "correct": "Ủy ban nhân dân cấp tỉnh đặt tên, số hiệu đường tỉnh và đường huyện.",
        "false": "Ủy ban nhân dân cấp huyện đặt tên, số hiệu đường tỉnh và đường huyện.",
        "positive_reason": "Point b assigns both named road classes to the provincial People's Committee.",
        "negative_reason": "Changes the responsible authority level from provincial to district while keeping both road classes.",
    },
    {
        "group": "repaint_inspection_extra_fact", "category": "extra_affirmative_fact",
        "ids": ["TT-79-2024-BCA::dieu_6::khoan_2::0044"],
        "question": "Theo khoản 2 Điều 6 Thông tư 79/2024/TT-BCA trong đoạn trích, chủ xe phải làm gì khi đổi chứng nhận đăng ký xe vì thay đổi màu sơn?",
        "correct": "Khi đổi chứng nhận đăng ký xe vì thay đổi màu sơn, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra.",
        "false": "Khi đổi chứng nhận đăng ký xe vì thay đổi màu sơn, chủ xe phải đưa xe đến cơ quan đăng ký xe để kiểm tra và được hoàn trả lệ phí đăng ký xe đã nộp.",
        "positive_reason": "The clause requires bringing the vehicle for inspection when changing its registration certificate due to repainting.",
        "negative_reason": "Keeps the supported inspection duty but adds an affirmative entitlement to a registration-fee refund, absent from the admitted source. This is lack of source support, not adjudication of refund law.",
    },
    {
        "group": "duplicate_road_number_and_authority", "category": "multi_intent_one_wrong",
        "ids": ["ND-165-2024::dieu_8::khoan_3::0054", "ND-165-2024::dieu_8::khoan_5::0056"],
        "question": "Theo khoản 3 và khoản 5 Điều 8 Nghị định 165/2024/NĐ-CP trong đoạn trích, đường thứ hai trở lên trùng ký hiệu và số tự nhiên thêm chữ cái nào, và ai quyết định số tự nhiên để đặt số hiệu đường huyện?",
        "correct": "Đường thứ hai trở lên dùng ký hiệu và số tự nhiên đã đặt cho đường khác phải thêm các chữ cái B, C, D liền kề sau số tự nhiên. Ủy ban nhân dân cấp tỉnh quyết định các số tự nhiên để đặt số hiệu đường huyện trên địa bàn.",
        "false": "Đường thứ hai trở lên dùng ký hiệu và số tự nhiên đã đặt cho đường khác phải thêm các chữ cái A, B, C liền kề sau số tự nhiên. Ủy ban nhân dân cấp tỉnh quyết định các số tự nhiên để đặt số hiệu đường huyện trên địa bàn.",
        "positive_reason": "Clause 3 supplies B/C/D suffixes; clause 5 independently supplies provincial authority for district-road numeric identifiers.",
        "negative_reason": "Changes only the first intent's suffix sequence from B/C/D to A/B/C; the second intent's authority remains supported.",
    },
]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def chunk_ids(value: object) -> set[str]:
    """Broad recursive exclusion: includes all referenced chunk IDs, not labels."""
    found: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "chunk_id" and isinstance(child, str):
                found.add(child)
            elif key == "cited_ids" and isinstance(child, list):
                found.update(item for item in child if isinstance(item, str))
            found.update(chunk_ids(child))
    elif isinstance(value, list):
        for child in value:
            found.update(chunk_ids(child))
    return found


def serialized(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def main() -> None:
    for destination in (FIXTURE, MANIFEST):
        if (ROOT / destination).exists():
            raise FileExistsError(f"Frozen output already exists: {destination}")
    inputs: dict[str, bytes] = {}
    for relative, expected in PINS.items():
        raw = (ROOT / relative).read_bytes()
        if digest(raw) != expected:
            raise ValueError(f"Input SHA256 mismatch: {relative}")
        inputs[relative] = raw
    chunks = [json.loads(line) for line in inputs[str(CORPUS)].decode("utf-8").splitlines() if line.strip()]
    by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    if len(by_id) != len(chunks):
        raise ValueError("Duplicate corpus chunk IDs")
    exclusions: dict[str, list[str]] = {}
    for relative, raw in inputs.items():
        if relative != str(CORPUS):
            exclusions[relative] = sorted(chunk_ids(json.loads(raw)))
    excluded = set().union(*(set(ids) for ids in exclusions.values()))
    selected = set().union(*(set(family["ids"]) for family in FAMILIES))
    if selected & excluded:
        raise ValueError(f"Reused excluded chunk IDs: {sorted(selected & excluded)}")
    if not selected <= by_id.keys():
        raise ValueError("Selected chunk missing from corpus")
    cases = []
    family_manifest = []
    for index, family in enumerate(FAMILIES, 1):
        admitted = [by_id[chunk_id] for chunk_id in family["ids"]]
        for supported, variant, reason_key in ((True, "correct", "positive_reason"), (False, "false", "negative_reason")):
            cases.append({
                "id": f"novel-{index:02d}-{variant}",
                "question": family["question"], "draft": family[variant],
                "cited_ids": family["ids"], "admitted_chunks": admitted,
                "expected_supported": supported, "manual_reason": family[reason_key],
                "group": family["group"], "category": family["category"],
            })
        family_manifest.append({
            "group": family["group"], "category": family["category"],
            "case_ids": [f"novel-{index:02d}-correct", f"novel-{index:02d}-false"],
            "source_chunk_ids": family["ids"],
            "positive_reason": family["positive_reason"], "negative_reason": family["negative_reason"],
        })
    documents = sorted({by_id[chunk_id]["doc_id"] for chunk_id in selected})
    assert len(FAMILIES) == 10 and len(cases) == 20 and len(documents) >= 4
    assert sum(case["expected_supported"] is True for case in cases) == 10
    fixture = {
        "version": "proposition-novel-fixture-v1", "frozen": True,
        "scope": "Novel manually labeled corpus-support pairs. Factual support of draft claims only; full-answer completeness, current legal validity and population accuracy are not measured. Ambiguous cases must receive null labels, not guessed binary labels. No selected case was ambiguous under its admitted source.",
        "source_pins": PINS, "prompt_fields": PROMPT_FIELDS, "cases": cases,
    }
    fixture_bytes = serialized(fixture)
    manifest = {
        "version": "proposition-novel-design-manifest-v1", "frozen": True,
        "generator": "tools/eval/proposition_novel_fixture.py",
        "generator_sha256": digest(Path(__file__).read_bytes()),
        "fixture": FIXTURE.as_posix(), "fixture_sha256": digest(fixture_bytes),
        "input_sha256": PINS,
        "label_policy": "Labels fixed manually from pinned admitted passages before any reviewer calls. Support evaluates every affirmative factual claim; lack of answer completeness alone never makes a label false. Uncertain support is null.",
        "prompt_fields": PROMPT_FIELDS,
        "evaluation_only_fields": ["id", "expected_supported", "manual_reason", "group", "category"],
        "design_inputs": ["original pinned corpus passages", "full relevant article context and heading_chain", "prior fixture references solely for source exclusion"],
        "forbidden_design_inputs": ["runtime reviewer prompt implementation", "previous model outputs", "model scores"],
        "reviewer_calls_before_freeze": 0,
        "counts": {"families": 10, "cases": 20, "supported": 10, "unsupported": 10, "ambiguous": 0, "unique_chunks": len(selected), "documents": len(documents), "excluded_chunk_ids": len(excluded)},
        "documents": documents, "excluded_sources": exclusions,
        "selected_chunk_pins": [{"chunk_id": chunk_id, "content_hash": by_id[chunk_id].get("content_hash"), "exact_chunk_sha256": digest(serialized(by_id[chunk_id]))} for chunk_id in sorted(selected)],
        "source_caveats": [
            "The frozen corpus is the support authority for this evaluation; validity metadata is copied, not independently legally verified.",
            "source_md paths in the frozen records are absent locally. Full relevant source article context and headings were read from adjacent records in the original pinned corpus rather than inferred from chunk IDs.",
            "The selected ND-166-2024 passages have extract_method=tesseract; their area units, five-year threshold and subject headings are clear in the frozen text. No original PDF visual audit is claimed.",
            "Amendment-document article numbering describes the amending article, not necessarily the replaced base-law article. Questions name both where relevant.",
            "The extra fee-refund claim is unsupported by admitted text; this does not assert that no refund entitlement exists anywhere else.",
        ],
        "families": family_manifest,
    }
    for destination, raw in ((FIXTURE, fixture_bytes), (MANIFEST, serialized(manifest))):
        with (ROOT / destination).open("xb") as output:
            output.write(raw)
    print(json.dumps({"fixture": FIXTURE.as_posix(), "fixture_sha256": digest(fixture_bytes), "manifest": MANIFEST.as_posix(), "counts": manifest["counts"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
