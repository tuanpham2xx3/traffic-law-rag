"""Persist explicit Codex source-scope decisions after reading the review packet.

These receipts concern bounded source facts, not all33 semantic completeness,
evaluation isolation, question quality or TRAIN admission.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage

APPROVED = {
    4: "Giấy tờ ngoại giao/công vụ/lãnh sự phải xuất trình khi đăng ký; giữ nguyên đầy đủ nhóm chủ thể và điều kiện của khoản 2.",
    6: "Mức hỗ trợ thông tin vi phạm của một vụ việc có đồng thời trần 10% tiền phạt và 5 triệu đồng; không diễn giải thành khoản tiền chắc chắn được nhận.",
    7: "Nghĩa vụ bồi thường của người quản lý, sử dụng đường bộ khi làm hệ thống thoát nước gây thiệt hại; giữ điều kiện bất động sản bị đường thoát nước đi qua.",
    8: "Kích thước sổ IDP là A6, 148 mm x 105 mm; không yêu cầu suy luận nội dung biểu mẫu Phụ lục XV.",
    9: "Tổ hợp đầu kéo-sơ mi rơ moóc từ sáu trục, khoảng cách 3,2–4,5 m: giới hạn thường 40 tấn, chở một công te nơ 42 tấn; giữ cả điều kiện và ngoại lệ.",
    10: "Bốn hình mẫu hướng dẫn kỹ năng lái xe gắn máy; không suy đoán đối tượng học từ phần tiêu đề đang bị xuống dòng.",
    11: "Trần thiệt hại tài sản do ô tô/máy kéo/rơ moóc tương ứng gây ra là 100 triệu đồng/vụ; không nhầm với thiệt hại sức khỏe hoặc tính mạng.",
    12: "Tiền bán hồ sơ tham gia đấu giá là 100 nghìn đồng/biển ô tô và 50 nghìn đồng/biển mô tô, xe gắn máy; khác bước giá và giá khởi điểm đã có trong TRAIN.",
    13: "Định nghĩa thời gian học lái xe ban đêm từ 18 giờ hôm trước đến 05 giờ hôm sau.",
    14: "Giới hạn công suất động cơ điện 15 kW của xe chở hàng bốn bánh có gắn động cơ; giữ đúng loại phương tiện, không áp dụng cho mọi xe điện.",
    15: "Ngưỡng trọng tải đến 1.500 kg trong định nghĩa taxi tải; không hỏi toàn bộ điều kiện kinh doanh chỉ từ đoạn này.",
    17: "Diện tích tăng thêm 625 m² cho mỗi dây chuyền từ dây chuyền thứ ba; không biến thành tổng diện tích tối thiểu của cả cơ sở.",
    18: "Nhóm cơ quan ngoại giao/lãnh sự/tổ chức thuộc hệ thống Liên hợp quốc trong Điều 6 miễn lệ phí; phải mang kèm tiêu đề điều để xác định ý nghĩa.",
    19: "Giá dịch vụ kiểm định xe không bao gồm kiểm định thiết bị xếp dỡ và thiết bị áp lực lắp trên xe.",
    20: "Nội dung chi khen thưởng tập thể/cá nhân có thành tích trong bảo đảm trật tự an toàn giao thông thuộc nội dung chi của Bộ Công an.",
    21: "Tỷ lệ đất giao thông trên đất xây dựng đô thị từ 11% đến 26%; giữ đúng mẫu số và điều kiện theo loại đô thị.",
    22: "Phòng Cảnh sát giao thông báo cáo Giám đốc Công an cấp tỉnh ban hành quyết định tổ chức sát hạch; không đổi thành Phòng tự ban hành quyết định.",
    23: "Định nghĩa đơn nguyên hàng; giới hạn câu hỏi ở các dạng kiện hàng/cấu kiện/phương tiện nguyên chiếc được nêu.",
    24: "Nội dung nhận biết, tuân thủ quy tắc giao thông trong giáo dục học sinh tiểu học; không đổi thành chương trình mầm non hoặc trung học.",
    25: "Trần thiệt hại tài sản do mô tô/xe gắn máy và loại tương tự gây ra là 50 triệu đồng/vụ; khác giới hạn 100 triệu của ô tô và 150 triệu về con người.",
    26: "Định nghĩa tiền trúng đấu giá là số tiền nộp để được cấp quyền sử dụng biển số qua quyết định xác nhận; không đồng nhất với lệ phí đăng ký.",
    27: "Dữ liệu DAT đi từ thiết bị trên xe tập lái đến máy chủ cơ sở đào tạo; phân biệt dữ liệu quản lý DAT đi từ cơ sở đến Cục.",
    28: "Phạm vi số chỗ xe chở người hạng D2 trên 16 đến 29, không kể ghế lái; không suy rộng toàn bộ quyền lái xe từ một fact.",
    29: "Niên hạn xe bốn bánh có gắn động cơ kinh doanh chở khách không quá 20 năm; khác giới hạn xe hợp đồng/xe tuyến cự ly trong TRAIN.",
    30: "Biển 245a/245b khi kiểm soát phương tiện trên đường cao tốc; chỉ hỏi fact biển báo, không tuyên bố liệt kê đầy đủ các yêu cầu được dẫn chiếu.",
    31: "Hạn trước 15/01 hàng năm và nơi nhận báo cáo xe hết niên hạn của năm trước; giữ phạm vi trách nhiệm cơ sở đăng kiểm.",
    32: "Thông tư 155 không áp dụng cho đăng ký xe máy chuyên dùng và xe quân đội dùng vào quốc phòng; không đánh đồng mọi xe công an/quân đội.",
    33: "Cùng khoảng cách trục, nhiều kiểu số chỗ: giá kiểm định theo kiểu có số người cho phép chở lớn nhất đã được chứng nhận.",
    35: "Tờ khai hàng hóa ký gửi lập 02 bản, mỗi bên giữ một bản; không suy thành số bộ hồ sơ khác.",
    36: "Giấy chứng chỉ/xác nhận đào tạo trong hồ sơ cá nhân dự sát hạch; giữ nguyên các hạng được liệt kê, không áp dụng cho A1/A.",
    37: "Tổ hợp từ sáu trục và khoảng cách lớn hơn 4,5 đến 6,5 m có giới hạn 44 tấn; bỏ dấu câu trang trí cuối đoạn khỏi quote được chọn, không đổi số.",
    39: "Xe có niên hạn còn lại nhỏ hơn một năm thuộc ngoại lệ thời hạn bảo hiểm dưới một năm; phải giữ lead-in khoản 1.",
    40: "Chi phí đấu giá 10 nghìn/biển ô tô và 2 nghìn/biển mô tô, xe gắn máy; khác tiền bán hồ sơ và bước giá.",
    41: "Dữ liệu quản lý DAT truyền từ máy chủ cơ sở đào tạo về máy chủ Cục Đường bộ Việt Nam; khác luồng dữ liệu DAT ở mục 27.",
    42: "Thời hạn đăng ký gắn biển trúng đấu giá 12 tháng, được kéo dài tối đa 06 tháng khi bất khả kháng/trở ngại khách quan; không hỏi thủ tục gia hạn đã có trong TRAIN.",
    43: "Xe bốn bánh kinh doanh chở hàng dùng phù hiệu XE CHỞ HÀNG phía phải mặt trong kính trước; giữ đúng chủ thể từ tiêu đề Điều 10.",
    44: "Biển 245a/245b khi giải quyết cháy nổ xe; cùng giá trị biển với mục 30 nhưng có điều kiện kích hoạt khác, phải giữ điều kiện này.",
    45: "Thu hồi khi từ 05 lượt tạm đình chỉ hoặc 03 lượt thu hồi chứng chỉ trong 12 tháng liên tục; giữ chữ lượt, không đổi thành số người khác nhau.",
    46: "Thông tư 40 áp dụng kiểm định/miễn lần đầu xe cơ giới và xe máy chuyên dùng, loại trừ mô tô/xe gắn máy; không nhầm chứng nhận phí của Thông tư khác.",
    47: "Nội dung chi bồi dưỡng lực lượng địa phương làm ban đêm/làm thêm giờ phục vụ bảo đảm giao thông; không suy ra mức tiền không có trong đoạn.",
    48: "Đường khai thác chưa đạt cấp kỹ thuật/quá thời hạn/không đáp ứng lưu lượng phải từng bước đầu tư nâng cấp; không suy ra thời hạn xử lý cụ thể.",
    50: "Tổ hợp năm trục, khoảng cách tâm chốt kéo đến tâm trục đầu tiên sơ mi rơ moóc từ 3,2 đến 4,5 m có giới hạn 38 tấn; khác điều kiện sáu trục.",
    52: "Bán/tiếp nhận hồ sơ đấu giá từ ngày niêm yết đến trước ngày mở đấu giá 02 ngày; phân biệt với hoàn tiền hồ sơ sau đấu giá.",
    54: "Thời gian lái xe theo Điều 64: không quá 10 giờ/ngày, 48 giờ/tuần và 04 giờ liên tục; phải gắn đối tượng từ tiêu đề đầy đủ của điều trước authoring.",
    55: "Xe bốn bánh kinh doanh chở khách dùng phù hiệu XE CHỞ KHÁCH phía phải mặt trong kính trước; khác xe chở hàng ở mục 43.",
    57: "Dây chuyền kiểm định loại II kiểm định khối lượng phân bố lên mỗi trục đơn đến 13.000 kg; không đổi thành tổng khối lượng xe.",
    60: "Sử dụng đất bảo vệ đường chồng hành lang đê/công trình thủy lợi phải bảo đảm an toàn; giới hạn fact ở nghĩa vụ bảo vệ công trình, không suy ra quyền sử dụng đất.",
    61: "Tổ giám sát kỳ sát hạch mô tô tối thiểu 02 người, ô tô tối thiểu 03 người; khác sát hạch viên ngồi trên xe của fact TRAIN cũ.",
    62: "Cụm trục kép có 1,0 m ≤ d < 1,3 m được tối đa 16 tấn; giữ chính xác dấu bao gồm và loại trừ hai biên.",
    64: "Hạng D1 cho xe chở người trên 08 đến 16 chỗ, không kể lái xe; phân biệt hạng D2 ở mục 28.",
}

HOLDS = {
    1: "Generic implementation/signature block; not a useful isolated legal answer fact.",
    2: "Substantive reporting sentence is mixed with recipient/signature and scan-note content; create a narrower source-bound unit first.",
    3: "Context makes this a repeal effect, not ordinary vehicle-lifetime content; requires effect/target relation review.",
    5: "Price disclosure/posted-price duties semantically overlap the old fee provision found in proposed evaluation; needs component closure.",
    16: "Source contains stray printed page number 29 inside the sentence; needs a source/PDF derivative before reuse.",
    34: "Generic other-security spending clause; insufficiently scoped for the intended road-law question batch.",
    38: "Article title only, even though wrapped across source lines; no answer proposition.",
    49: "Clause heading only; the recognition rule is in following points.",
    56: "Source includes stray printed page number 15 and a generic criminal-procedure rule close to an existing fact.",
    58: "Same exclusion/scope fact already selected from this instrument in SR-046; do not count as extra coverage.",
    63: "Wrapped article heading only; no answer proposition.",
    70: "Appendix routing references; resolve and bind the referred procedure before asking about actual procedure content.",
}


def main() -> None:
    packet_path = ROOT / "reports/all33-slot-source-review-v3/source-review-packet.jsonl"
    rows = load_jsonl(packet_path)
    if len(rows) != 70 or len(APPROVED) != 50 or set(APPROVED) & set(HOLDS):
        raise ValueError("manual_source_review_decision_cardinality")
    receipts, approved_units = [], []
    for index, packet in enumerate(rows, 1):
        if packet["review_id"] != f"SR-{index:03d}":
            raise ValueError("manual_review_packet_order_changed")
        unit = packet["unit"]
        digest = sha_bytes(json.dumps(unit, ensure_ascii=False, sort_keys=True).encode())
        if digest != packet["source_packet_sha256"]:
            raise ValueError(f"manual_review_source_packet_hash:{packet['review_id']}")
        verdict = "PASS_BOUNDED_SOURCE_SCOPE" if index in APPROVED else "HOLD" if index in HOLDS else "RESERVE_NOT_APPROVED"
        receipt = {"review_id": packet["review_id"], "unit_id": unit["unit_id"], "source_packet_sha256": digest,
                   "packet_file_sha256": sha_bytes(packet_path.read_bytes()), "verdict": verdict,
                   "reason": APPROVED.get(index) or HOLDS.get(index) or "Not needed in the first bounded 50; no approval is granted.",
                   "source_scope_reviewed": index in APPROVED or index in HOLDS,
                   "nearest_train_fact_review_scope": "three lexical-nearest facts only; not exhaustive semantic review of all394 facts",
                   "nearest_train_fact_ids": [{"query_id": fact["query_id"], "fact_index": fact["fact_index"]} for fact in packet["nearest_train_facts"]],
                   "reviewer": "Codex /root", "review_is_independent": False, "review_date": "2026-11-03",
                   "evaluation_semantic_alias_review_complete": False,
                   "authoring_authorized": False, "train_admitted": False, "current_law_certified": False}
        receipts.append(receipt)
        if index in APPROVED:
            approved_units.append({"review_id": packet["review_id"], "unit": unit, "approved_fact_scope": APPROVED[index],
                                   "source_packet_sha256": digest, "component_id": packet["slot"]["component_id"],
                                   "split_status": "proposal_not_frozen", "authoring_authorized": False})
    summary = {"schema": "all33-bounded-source-scope-review-v1", "passed": True,
               "source_scope_approved": len(approved_units), "holds": len(HOLDS), "reserve_not_approved": len(rows)-len(APPROVED)-len(HOLDS),
               "approved_instruments": len({row["unit"]["instrument_id"] for row in approved_units}),
               "approved_instrument_counts": dict(Counter(row["unit"]["instrument_id"] for row in approved_units)),
               "new_questions": 0, "authoring_authorized": 0, "train_admissions": 0,
               "remaining_gates": ["semantic alias closure and frozen split", "full parent/actor context for scoped facts", "reviewed exact fact quotes before question authoring"],
               "review_is_independent": False, "reviewer": "Codex /root", "provider_calls": 0}
    write_stage(ROOT / "reports/all33-source-scope-review-v1", {"receipts.jsonl": receipts,
                "source-scope-approved-units.jsonl": approved_units, "summary.json": summary},
                schema="all33-source-scope-review-manifest-v1", inputs=[packet_path, Path(__file__)], passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
