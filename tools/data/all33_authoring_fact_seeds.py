"""Materialize 50 manually reviewed source-relative facts for bounded drafting.

This is an authoring packet. It never creates questions, labels negatives,
admits TRAIN rows, or certifies all33 corpus coverage.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.all33_answer_units import ROOT, ARTICLE, load_jsonl, normalized, sha_bytes, write_stage

FACTS = {
 4: "Người đăng ký xe thuộc trường hợp khoản 2 Điều 6 Thông tư 155/2025/TT-BTC phải xuất trình chứng minh thư ngoại giao, chứng minh thư công vụ hoặc chứng thư lãnh sự theo quy định của Bộ Ngoại giao.",
 6: "Mức hỗ trợ cung cấp thông tin vi phạm của một vụ, việc không quá 10% số tiền xử phạt vi phạm hành chính và tối đa 5.000.000 đồng cho một vụ, việc.",
 7: "Khi việc thoát nước từ công trình đường bộ buộc phải qua bất động sản khác, người quản lý, sử dụng đường bộ phải bồi thường nếu việc xây dựng, lắp đặt hệ thống thoát nước gây thiệt hại cho chủ sở hữu bất động sản.",
 8: "Sổ giấy phép lái xe quốc tế IDP có kích thước A6, 148 mm x 105 mm.",
 9: "Tổ hợp đầu kéo kéo sơ mi rơ moóc có từ sáu trục và khoảng cách tâm chốt kéo đến tâm trục bánh đầu tiên từ 3,2 m đến 4,5 m có khối lượng toàn bộ không quá 40 tấn; trường hợp chở một công te nơ không quá 42 tấn.",
 10: "Bốn hình mẫu hướng dẫn lái xe gắn máy gồm hình số 8, vạch đường thẳng, đường có vạch cản và đường gồ ghề.",
 11: "Giới hạn trách nhiệm bảo hiểm đối với thiệt hại tài sản do ô tô, máy kéo, rơ moóc hoặc sơ mi rơ moóc được kéo bởi ô tô hoặc máy kéo gây ra là 100 triệu đồng trong một vụ tai nạn.",
 12: "Tiền bán hồ sơ tham gia đấu giá là 100 nghìn đồng trên một biển số ô tô và 50 nghìn đồng trên một biển số mô tô, xe gắn máy.",
 13: "Thời gian học lái xe ban đêm được tính từ 18 giờ ngày hôm trước đến 05 giờ sáng ngày hôm sau.",
 14: "Theo định nghĩa xe chở hàng bốn bánh có gắn động cơ tại Điều 34 Luật Trật tự, an toàn giao thông đường bộ 2024, xe dùng động cơ điện có công suất không lớn hơn 15 kW.",
 15: "Taxi tải trong định nghĩa tại khoản 2 Điều 8 Nghị định 158/2024/NĐ-CP sử dụng ô tô có trọng tải từ 1.500 kg trở xuống.",
 17: "Với cơ sở đăng kiểm có từ ba dây chuyền kiểm định trở lên, diện tích tăng thêm cho mỗi dây chuyền kể từ dây chuyền thứ ba là 625 m².",
 18: "Cơ quan đại diện ngoại giao, cơ quan lãnh sự và cơ quan đại diện của tổ chức quốc tế thuộc hệ thống Liên hợp quốc thuộc nhóm miễn lệ phí tại khoản 1 Điều 6 Thông tư 155/2025/TT-BTC.",
 19: "Giá tối đa và giá cụ thể dịch vụ kiểm định xe cơ giới, xe máy chuyên dùng không bao gồm giá kiểm định các thiết bị xếp dỡ và thiết bị áp lực lắp trên xe.",
 20: "Khen thưởng tập thể, cá nhân có thành tích xuất sắc trong bảo đảm trật tự, an toàn giao thông là một nội dung chi của Bộ Công an được nêu tại khoản 10 Điều 5 Nghị định 176/2024/NĐ-CP.",
 21: "Tỷ lệ đất dành cho giao thông trên đất xây dựng đô thị đạt từ 11% đến 26%, phù hợp với tiêu chuẩn theo loại đô thị và các quy định liên quan.",
 22: "Phòng Cảnh sát giao thông báo cáo Giám đốc Công an cấp tỉnh ban hành quyết định tổ chức kỳ sát hạch lái xe.",
 23: "Đơn nguyên hàng là một kiện hàng còn nguyên kẹp chì, niêm phong của cơ quan hải quan, an ninh, quốc phòng, hoặc một cấu kiện xây dựng, phương tiện, thiết bị, máy móc nguyên chiếc.",
 24: "Nội dung giáo dục giao thông cho học sinh tiểu học có một số quy tắc giao thông đường bộ thường gặp và nhận biết sự cần thiết phải tuân thủ quy tắc giao thông đường bộ.",
 25: "Giới hạn trách nhiệm bảo hiểm đối với thiệt hại tài sản do mô tô hai bánh, mô tô ba bánh, xe gắn máy kể cả xe máy điện và loại có kết cấu tương tự gây ra là 50 triệu đồng trong một vụ tai nạn.",
 26: "Tiền trúng đấu giá là số tiền người trúng đấu giá nộp để được cấp quyền sử dụng biển số xe thông qua quyết định xác nhận biển số xe trúng đấu giá.",
 27: "Dữ liệu DAT được truyền từ thiết bị DAT trên xe ô tô tập lái về máy chủ của cơ sở đào tạo lái xe.",
 28: "Giấy phép lái xe hạng D2 cấp cho người lái ô tô chở người kể cả xe buýt trên 16 đến 29 chỗ, không kể chỗ người lái.",
 29: "Xe bốn bánh có gắn động cơ kinh doanh vận tải hành khách phải có niên hạn sử dụng không quá 20 năm.",
 30: "Khi kiểm soát phương tiện trên đường cao tốc, đặt biển 245a Đi chậm hoặc biển 245b đối với tuyến đường đối ngoại ở phía trước Tổ Cảnh sát giao thông theo hướng xe cần kiểm soát đi tới.",
 31: "Trước ngày 15/01 hằng năm, cơ sở đăng kiểm rà soát và gửi danh sách xe hết niên hạn sử dụng của năm trước đến Cục Đăng kiểm Việt Nam, Sở Giao thông vận tải và Phòng Cảnh sát giao thông địa phương.",
 32: "Thông tư 155/2025/TT-BTC không áp dụng cho việc cấp chứng nhận đăng ký và biển số xe máy chuyên dùng tham gia giao thông đường bộ và xe cơ giới của quân đội dùng vào mục đích quốc phòng.",
 33: "Ô tô chở người có cùng khoảng cách trục nhưng được sản xuất hoặc cải tạo thành nhiều kiểu số chỗ áp dụng giá kiểm định của kiểu có số người cho phép chở lớn nhất đã được cơ quan có thẩm quyền chứng nhận.",
 35: "Tờ khai hàng hóa ký gửi được lập thành 02 bản, mỗi bên giữ một bản.",
 36: "Hồ sơ cá nhân dự sát hạch các hạng B1, B, C1, C, D1, D2, D, BE, C1E, CE, D1E, D2E, DE có chứng chỉ sơ cấp, chứng chỉ đào tạo hoặc xác nhận hoàn thành khóa đào tạo.",
 37: "Tổ hợp đầu kéo kéo sơ mi rơ moóc có từ sáu trục và khoảng cách tâm chốt kéo đến tâm trục bánh đầu tiên lớn hơn 4,5 m đến 6,5 m có khối lượng toàn bộ không quá 44 tấn.",
 39: "Xe cơ giới có niên hạn sử dụng nhỏ hơn một năm thuộc trường hợp áp dụng thời hạn bảo hiểm bắt buộc trách nhiệm dân sự dưới một năm.",
 40: "Chi phí đấu giá thanh toán cho tổ chức hành nghề đấu giá là 10 nghìn đồng trên một biển số ô tô đưa ra đấu giá và 2 nghìn đồng trên một biển số mô tô, xe gắn máy.",
 41: "Dữ liệu quản lý DAT được truyền từ máy chủ của cơ sở đào tạo lái xe về máy chủ của Cục Đường bộ Việt Nam.",
 42: "Người trúng đấu giá phải đăng ký gắn biển trong 12 tháng kể từ khi được cấp quyết định xác nhận; bất khả kháng hoặc trở ngại khách quan cho phép kéo dài thêm tối đa 06 tháng.",
 43: "Xe bốn bánh có gắn động cơ kinh doanh vận tải hàng hóa phải có phù hiệu XE CHỞ HÀNG dán cố định phía bên phải mặt trong kính trước.",
 44: "Khi giải quyết sự cố cháy nổ xe trên đường bộ, quy định nêu việc đặt biển 245a Đi chậm hoặc biển 245b đối với tuyến đối ngoại.",
 45: "Cơ sở đăng kiểm bị thu hồi giấy chứng nhận khi có từ 05 lượt đăng kiểm viên bị tạm đình chỉ hoặc từ 03 lượt bị thu hồi chứng chỉ trong 12 tháng liên tục.",
 46: "Thông tư 40/2025/TT-BXD áp dụng với tổ chức, cá nhân liên quan dịch vụ kiểm định và miễn kiểm định lần đầu xe cơ giới, xe máy chuyên dùng; loại trừ mô tô và xe gắn máy.",
 47: "Bồi dưỡng lực lượng địa phương trực tiếp bảo đảm trật tự, an toàn giao thông làm ban đêm hoặc làm thêm giờ là một nội dung chi tại khoản 13 Điều 6 Nghị định 176/2024/NĐ-CP.",
 48: "Công trình đường bộ đang khai thác chưa bảo đảm cấp kỹ thuật, quá thời hạn khai thác hoặc không đáp ứng lưu lượng vận tải phải từng bước được đầu tư, xây dựng, nâng cấp, cải tạo để bảo đảm yêu cầu kỹ thuật.",
 50: "Tổ hợp đầu kéo kéo sơ mi rơ moóc có năm trục và khoảng cách tâm chốt kéo đến tâm trục bánh đầu tiên từ 3,2 m đến 4,5 m có khối lượng toàn bộ không quá 38 tấn.",
 52: "Tổ chức hành nghề đấu giá tài sản bán và tiếp nhận hồ sơ tham gia từ ngày niêm yết đấu giá đến trước ngày mở cuộc đấu giá 02 ngày.",
 54: "Người lái xe ô tô kinh doanh vận tải và vận tải nội bộ không được lái xe liên tục quá 04 giờ.",
 55: "Xe bốn bánh có gắn động cơ kinh doanh vận tải hành khách phải có phù hiệu XE CHỞ KHÁCH dán cố định phía bên phải mặt trong kính trước.",
 57: "Dây chuyền kiểm định loại II kiểm định được xe cơ giới có khối lượng phân bố lên mỗi trục đơn đến 13.000 kg.",
 60: "Việc sử dụng đất bảo vệ, bảo trì đường bộ chồng lấn hành lang bảo vệ đê hoặc phạm vi bảo vệ công trình thủy lợi không được làm ảnh hưởng vận hành và an toàn của công trình tương ứng.",
 61: "Số người giám sát kỳ sát hạch lái xe ô tô tối thiểu là 03 người.",
 62: "Cụm trục kép có khoảng cách hai tâm trục 1,0 m ≤ d < 1,3 m có tải trọng cụm trục không quá 16 tấn.",
 64: "Giấy phép lái xe hạng D1 cấp cho người lái ô tô chở người trên 08 đến 16 chỗ, không kể chỗ người lái.",
}


def full_heading(unit: dict, source_units: list[dict]) -> str:
    candidates = [row for row in source_units if row["source_id"] == unit["source_id"] and row["family"] == unit["family"]
                  and row["char_start"] <= unit["char_start"] and ARTICLE.match(row["raw_quote"].splitlines()[0] if row["raw_quote"].splitlines() else "")]
    if not candidates:
        raise ValueError(f"no_exact_parent_heading:{unit['unit_id']}")
    parent = max(candidates, key=lambda row: row["char_start"])
    lines = []
    for line in parent["raw_quote"].splitlines():
        if not line.strip():
            if lines:
                break
            continue
        lines.append(line)
    return normalized("\n".join(lines))


def main(*, reviewed_path=None, facts=None, out=None) -> None:
    base = ROOT / "reports/all33-coverage-v2-r5"
    reviewed_path = reviewed_path or ROOT / "reports/all33-source-scope-review-v1/source-scope-approved-units.jsonl"
    facts = FACTS if facts is None else facts
    split_path = ROOT / "reports/all33-lineage-repaired-split-v2/component-split.jsonl"
    units = load_jsonl(base / "02-answer-units/answer-units.jsonl")
    by_id = {row["unit_id"]: row for row in units}
    split = {family: row for row in load_jsonl(split_path) for family in row["families"]}
    tokenizer_path = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.no_truncation()
    rows = []
    for reviewed in load_jsonl(reviewed_path):
        number = int(reviewed["review_id"].split("-")[1])
        unit = by_id[reviewed["unit"]["unit_id"]]
        if sha_bytes(json.dumps(unit, ensure_ascii=False, sort_keys=True).encode()) != reviewed["source_packet_sha256"]:
            raise ValueError(f"reviewed_source_changed:{number}")
        heading = full_heading(unit, units)
        if number == 54 and "vận tải nội bộ" not in heading:
            raise ValueError("driver_hours_parent_actor_incomplete")
        if number == 10 and "trung học phổ thông" not in heading:
            raise ValueError("school_training_parent_actor_incomplete")
        quote = unit["quote"]
        evidence = "\n".join(dict.fromkeys(value for value in (heading, unit["inherited_clause_context"], quote) if value))
        count = len(tokenizer.encode("", evidence).ids)
        if count + 64 > 384:
            raise ValueError(f"source_evidence_exceeds_reserved_query_budget:{number}:{count}")
        assignment = split[unit["family"]]
        if assignment["split"] != "train":
            raise ValueError(f"reviewed_unit_not_in_train:{number}")
        fact = facts[number]
        rows.append({"slot_id": f"AUTHOR50-{len(rows)+1:03d}", "review_id": reviewed["review_id"],
                     "unit_id": unit["unit_id"], "instrument_id": unit["instrument_id"], "family": unit["family"],
                     "component_id": assignment["component_id"], "split": "train", "source_id": unit["source_id"],
                     "source_md": unit["source_md"], "source_sha256": unit["source_sha256"],
                     "source_char_start": unit["char_start"], "source_char_end": unit["char_end"],
                     "source_raw_quote_sha256": unit["quote_sha256"], "source_pages": unit["physical_pages"],
                     "source_pdf_bindings": unit["pdf_bindings"], "heading_context": heading,
                     "clause_context": unit["inherited_clause_context"], "evidence_text": evidence,
                     "evidence_sha256": sha_bytes(evidence.encode()), "evidence_pair_tokens_with_empty_query": count,
                     "query_token_budget": 64, "pair_max_length": 384,
                     "required_facts": [{"fact": fact, "quote": quote}],
                     "fact_scope_note": reviewed["approved_fact_scope"], "fact_reviewer": "Codex /root",
                     "review_is_independent": False, "authoring_authorized": False,
                     "runtime_chunk_admitted": False, "train_admitted": False,
                     "current_law_certified": False})
    if len(rows) != 50 or len({row["unit_id"] for row in rows}) != 50 or set(facts) != {int(row['review_id'].split('-')[1]) for row in rows}:
        raise ValueError("fact_seed_cardinality_or_identity")
    summary = {"schema": "reviewed50-authoring-fact-seeds-v1", "passed": True,
               "fact_seeds": len(rows), "instruments": len({row["instrument_id"] for row in rows}),
               "instrument_counts": dict(Counter(row["instrument_id"] for row in rows)),
               "max_evidence_tokens": max(row["evidence_pair_tokens_with_empty_query"] for row in rows),
               "query_token_budget": 64, "source_relative_only": True, "new_questions": 0,
               "authoring_authorized": 0, "train_admissions": 0,
               "note": "Facts and exact source quotes are locked. An independent authoring-release verifier must grant draft permission."}
    write_stage(out or ROOT / "reports/all33-authoring-fact-seeds-v1", {"fact-seeds.jsonl": rows, "summary.json": summary},
                schema="reviewed50-authoring-fact-seeds-manifest-v1",
                inputs=[reviewed_path, split_path, base / "02-answer-units/answer-units.jsonl", tokenizer_path, Path(__file__)], passed=True)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
