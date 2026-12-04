"""Author 50 source-bound Wave 9 questions from plan-v7; no provider calls."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from tools.data.amendment_train_promotion import _verify_manifest

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PLAN = H / "source-relative-question-wave9-plan-v8"
OUT = H / "source-relative-question-wave9-draft-v4"

# One natural-language query and one atomic answer fact per exact source family.
SEEDS = [
    ("Các giấy phép sử dụng thiết bị phát tín hiệu xe ưu tiên đã cấp cho nhóm đối tượng ở khoản 6, 7, 8 Điều 18 phải xử lý thế nào khi Nghị định mới có hiệu lực?", "Cơ quan, tổ chức đã được cấp giấy phép trước đó phải làm thủ tục đề nghị cấp mới theo Chương IV của Nghị định."),
    ("Nếu hồ sơ giấy phép được nộp trực tiếp hoặc qua bưu chính, cán bộ tiếp nhận phải cập nhật thông tin hồ sơ vào đâu?", "Cán bộ tiếp nhận cập nhật thông tin hồ sơ đúng quy định vào hệ thống dịch vụ công trực tuyến của cơ quan có thẩm quyền cấp phép."),
    ("Sau khi tiếp nhận hồ sơ cấp IDP, Phòng Cảnh sát giao thông phải xử lý và đồng bộ dữ liệu ra sao?", "Phòng Cảnh sát giao thông kiểm tra, cập nhật và xác thực hồ sơ điện tử, in và kiểm tra chất lượng IDP, rồi đồng bộ dữ liệu vào hệ thống của Cục Cảnh sát giao thông."),
    ("Cục Đường bộ Việt Nam phải cập nhật định kỳ tải trọng và khổ giới hạn đường bộ trước ngày nào hằng năm?", "Cục Đường bộ Việt Nam cập nhật định kỳ hằng năm trước ngày 20 tháng 3."),
    ("Người có chứng chỉ bị mất được cấp lại theo số hiệu nào nếu tên vẫn có trong hồ sơ lưu trữ?", "Chứng chỉ được cấp lại theo số hiệu chứng chỉ đã cấp trước đó."),
    ("Theo đoạn quy định về hợp đồng vận tải, ai phải thanh toán cước phí vận chuyển?", "Hành khách hoặc người thuê vận tải phải thanh toán cước phí vận chuyển."),
    ("Muốn xem hướng dẫn xếp và che đậy hàng rời thì tra phụ lục nào của Thông tư?", "Việc xếp hàng rời và che đậy hàng rời được hướng dẫn tại Phụ lục XII."),
    ("Hồ sơ đề nghị giới thiệu cấp Giấy phép vận tải loại D dùng mẫu văn bản nào?", "Hồ sơ dùng văn bản đề nghị giới thiệu cấp Giấy phép vận tải loại D theo Mẫu số 10 Phụ lục X."),
    ("Chính quyền các cấp được giao trách nhiệm gì đối với bảo hiểm bắt buộc?", "Các cơ quan chức năng và chính quyền các cấp tổ chức thực hiện bảo hiểm bắt buộc."),
    ("Hệ thống giấy phép lái xe ở Công an cấp xã tối thiểu phải quản lý những thông tin nhận diện nào?", "Hệ thống quản lý tối thiểu số giấy phép lái xe, họ tên, số định danh cá nhân, ngày sinh, quốc tịch và nơi cư trú."),
    ("Hạn hoàn thành hệ thống thông tin quản lý đào tạo lái xe và hệ thống chứng chỉ pháp luật giao thông là khi nào?", "Các hệ thống phải hoàn thành trước ngày 01 tháng 7 năm 2026."),
    ("Cơ sở y tế cần cung cấp những giấy tờ gì để hỗ trợ doanh nghiệp bảo hiểm giải quyết bồi thường tai nạn giao thông?", "Cơ sở y tế cung cấp bản sao hồ sơ bệnh án, giấy chứng nhận thương tích, Giấy báo tử hoặc văn bản xác nhận liên quan đến cấp cứu, chữa trị nạn nhân."),
    ("Cục Đường bộ Việt Nam cấp giấy phép cho những loại phương tiện thương mại nào được nêu trong khoản này?", "Cục Đường bộ Việt Nam cấp giấy phép cho xe vận chuyển hành khách theo hợp đồng và xe vận tải hàng hóa."),
    ("Giờ xuất bến của một chuyến xe khách được dùng làm mốc để xác định điều gì?", "Giờ xuất bến là mốc xác định thời điểm xe phải rời bến xe khách."),
    ("Hồ sơ xin cấp hoặc cấp lại giấy phép vận tải đường bộ quốc tế Việt Nam–Lào cần văn bản theo mẫu nào?", "Hồ sơ có văn bản đề nghị cấp hoặc cấp lại theo Mẫu số 01 Phụ lục XI."),
    ("Nhà trường và gia đình học sinh phải cam kết điều gì về việc giao xe cho học sinh?", "Gia đình không giao xe cho học sinh điều khiển khi học sinh chưa đủ điều kiện theo quy định pháp luật."),
    ("Học viên dự tập huấn phải đáp ứng điều kiện tham gia nào mới được dự kiểm tra?", "Học viên phải tham gia đầy đủ nội dung chương trình tập huấn mới đủ điều kiện dự kiểm tra."),
    ("Trong phạm vi quản lý của Bộ Quốc phòng, đơn vị chức năng chịu trách nhiệm gì với thiết bị phát tín hiệu xe ưu tiên?", "Đơn vị chức năng quản lý, lắp đặt, sử dụng thiết bị và cấp, thu hồi giấy phép sử dụng thiết bị phát tín hiệu xe ưu tiên."),
    ("Cán bộ được giao tại điểm tiếp nhận cấp xã làm những việc gì trong quy trình cấp IDP?", "Cán bộ tiếp nhận hồ sơ cấp IDP, chuyển dữ liệu đến Cục Cảnh sát giao thông, in và trả IDP."),
    ("Trước khi cho xe tải hàng hóa nội bộ khởi hành, người lái xe phải kiểm tra những gì?", "Người lái xe kiểm tra điều kiện an toàn của xe và việc sắp xếp, chằng buộc hàng hóa trên xe."),
    ("Các chính sách về vận tải được hướng dẫn thực hiện cho những nhóm hành khách nào theo đoạn trích?", "Các nhóm được nêu gồm người khuyết tật, người cao tuổi và các đối tượng chính sách."),
    ("Theo khoản 4 được sửa đổi, đơn vị kinh doanh vận tải có thể nộp hồ sơ trực tiếp, trực tuyến qua đâu hoặc qua cách nào?", "Hồ sơ được nộp trực tiếp, trực tuyến trên Cổng dịch vụ công quốc gia hoặc qua dịch vụ bưu chính."),
    ("Cục Đường bộ Việt Nam công bố thông tin tải trọng và khổ giới hạn của quốc lộ trên đâu?", "Cục Đường bộ Việt Nam công bố thông tin trên Trang thông tin điện tử của Cục."),
    ("Khi khai thác dữ liệu về đào tạo lái xe, phải tuân theo quy định về những lĩnh vực nào?", "Việc khai thác dữ liệu phải tuân theo pháp luật về công nghệ thông tin và an toàn thông tin mạng."),
    ("Theo Nghị định về bảo hiểm bắt buộc, tổ chức cần thực hiện hoạt động tuyên truyền nào?", "Tổ chức tuyên truyền việc thực hiện bảo hiểm bắt buộc theo chức năng, nhiệm vụ quản lý nhà nước."),
    ("Khi xin giấy phép vận tải loại B, C, F hoặc G từ lần thứ hai trong năm, người được cấp lần đầu phải xuất trình giấy tờ gì?", "Người lái xe hoặc nhân viên đơn vị vận tải xuất trình Giấy chứng nhận đăng ký xe ô tô."),
    ("Nếu xe tải hàng hóa thuộc sở hữu của thành viên hợp tác xã, văn bản nào phải được lập giữa thành viên và hợp tác xã?", "Phải có hợp đồng dịch vụ giữa thành viên và hợp tác xã, trong đó quy định quyền, trách nhiệm và nghĩa vụ của hợp tác xã trong quản lý, sử dụng, điều hành xe."),
    ("Đơn vị cung cấp phần mềm ứng dụng hỗ trợ kết nối vận tải thuộc phạm vi quản lý, hướng dẫn của những bộ nào theo đoạn trích?", "Việc quản lý và hướng dẫn đơn vị cung cấp phần mềm ứng dụng hỗ trợ kết nối vận tải có sự phối hợp của Bộ Giao thông vận tải, Bộ Công Thương và Bộ Công an."),
    ("Hồ sơ cấp hoặc cấp lại giấy phép liên vận cho phương tiện thương mại Việt Nam–Lào–Campuchia dùng mẫu đề nghị nào?", "Hồ sơ dùng văn bản đề nghị cấp hoặc cấp lại theo Mẫu số 01 Phụ lục IX."),
    ("Hàng hóa trên xe phải được chằng buộc, chèn lót thế nào để bảo đảm an toàn khi xe chạy?", "Hàng phải được xếp gọn, dàn đều và chằng buộc, chèn lót chắc chắn để không xê dịch theo các phương ngang, phương dọc và phương thẳng đứng."),
    ("Thông tư không áp dụng việc đào tạo, cấp chứng chỉ cho nhóm lực lượng nào khi làm nhiệm vụ quốc phòng, an ninh?", "Thông tư không áp dụng đối với lực lượng quân đội, công an làm nhiệm vụ quốc phòng, an ninh."),
    ("Đoạn trích yêu cầu phối hợp với Bộ Tài chính và các bộ, ngành liên quan để thực hiện hoạt động gì?", "Phối hợp hướng dẫn và tuyên truyền việc thực hiện bảo hiểm bắt buộc."),
    ("Xe bốn bánh gắn động cơ kinh doanh vận tải hành khách phải có quyền sở hữu hoặc sử dụng phương tiện trên căn cứ nào?", "Đơn vị kinh doanh phải sở hữu xe hoặc có quyền sử dụng hợp pháp theo hợp đồng thuê bằng văn bản hay hợp đồng hợp tác kinh doanh."),
    ("Cơ sở dữ liệu về trật tự, an toàn giao thông đường bộ phải tuân theo khung kiến trúc nào?", "Cơ sở dữ liệu được xây dựng phù hợp với khung kiến trúc Chính phủ điện tử Việt Nam."),
    ("Trước khi mở tuyến xe buýt có điểm đầu hoặc điểm cuối trong khu vực cảng hàng không, phải thống nhất với cơ quan nào?", "Phải thống nhất với Cảng vụ hàng không trước khi mở tuyến xe buýt."),
    ("Ở phần thi qua vạch kết thúc, không bật đèn xi nhan phải bị trừ bao nhiêu điểm?", "Không bật đèn xi nhan phải khi qua vạch kết thúc bị trừ 05 điểm."),
    ("Thông tư nêu những phương pháp nào để đào tạo lái xe?", "Đào tạo bằng hình ảnh, tranh vẽ biển báo, mô hình, sa hình, kỹ năng xử lý tình huống, hỏi–đáp và thực hành làm mẫu."),
    ("Khổ giới hạn đường bộ được quy định tại khoản nào của Điều 27 Luật Đường bộ?", "Khổ giới hạn đường bộ được quy định tại khoản 2 Điều 27 Luật Đường bộ."),
    ("Đoạn trích yêu cầu phối hợp với Bộ Tài chính và các cơ quan liên quan để thực hiện chương trình nào?", "Phối hợp tổ chức thực hiện Nghị định thư số 5 về Chương trình bảo hiểm bắt buộc xe cơ giới ASEAN."),
    ("Hồ sơ xin cấp hoặc cấp lại giấy phép vận tải đường bộ quốc tế ASEAN có thể nộp theo những hình thức nào?", "Hồ sơ được nộp trực tiếp, trực tuyến tại Cổng dịch vụ công quốc gia hoặc qua dịch vụ bưu chính."),
    ("Người dự sát hạch lái xe phải đáp ứng yêu cầu gì về tuổi và sức khỏe?", "Người dự sát hạch phải đủ tuổi tính đến ngày dự sát hạch và đáp ứng yêu cầu sức khỏe theo khoản 1, khoản 2 Điều 59 của Luật."),
    ("Khi được kết nối và chia sẻ cơ sở dữ liệu giao thông, cơ quan nhà nước được khai thác dữ liệu để làm gì?", "Cơ quan nhà nước khai thác, sử dụng dữ liệu phục vụ hoạt động quản lý nhà nước theo chức năng, nhiệm vụ được giao."),
    ("Thông tư quy định những hoạt động chính nào về đào tạo và chứng chỉ kiến thức pháp luật giao thông đường bộ?", "Thông tư quy định đào tạo lái xe; bồi dưỡng, kiểm tra, cấp và cấp lại chứng chỉ kiến thức pháp luật giao thông đường bộ, cùng tiêu chuẩn cơ sở đào tạo liên quan."),
    ("Theo khoản này, điều kiện về địa chỉ của tổ chức hoặc cá nhân đề nghị cấp giấy phép lưu hành xe là gì?", "Địa chỉ đăng ký kinh doanh hoặc đăng ký hoạt động của tổ chức, cá nhân phải nằm trên địa bàn tỉnh."),
    ("Theo quy định sửa đổi, hồ sơ xin giấy phép vận tải đường bộ quốc tế GMS được nộp theo những cách nào?", "Hồ sơ được nộp trực tiếp, trực tuyến tại Cổng dịch vụ công quốc gia hoặc qua dịch vụ bưu chính."),
    ("Cơ sở dữ liệu giao thông phải được duy trì và cập nhật như thế nào?", "Cơ sở dữ liệu phải được cập nhật đầy đủ, chính xác, kịp thời và duy trì liên tục, ổn định, thông suốt."),
    ("Theo đoạn trích, hoạt động kiểm tra, giám sát các doanh nghiệp bảo hiểm cần phối hợp với cơ quan nào?", "Hoạt động kiểm tra, giám sát doanh nghiệp bảo hiểm được thực hiện với sự phối hợp của Bộ Tài chính."),
    ("Trường hợp nào khiến giấy phép lái xe quốc gia không đủ điều kiện để cấp IDP theo đoạn trích?", "Không cấp IDP nếu giấy phép lái xe quốc gia bị tẩy xóa làm thiếu thông tin cần thiết hoặc có khác biệt về nhận dạng."),
    ("Theo quy định được sửa đổi, Sở Xây dựng có trách nhiệm tổ chức tập huấn nghiệp vụ vận tải cho ai?", "Sở Xây dựng tổ chức tập huấn nghiệp vụ vận tải cho người lái xe kinh doanh vận tải của đơn vị vận tải trên địa bàn tỉnh, thành phố do mình quản lý."),
    ("Xe tập lái phải thuộc những hạng xe nào được dẫn chiếu trong quy định?", "Xe tập lái phải phù hợp với các hạng xe tại điểm a, điểm b và điểm c khoản 1 Điều 57 Luật Trật tự, an toàn giao thông đường bộ."),
]

EXPECTED_FAMILIES = [
    "ND-151-2024::dieu_37", "ND-158-2024::dieu_59", "TT-12-2025-BCA::dieu_34", "TT-12-2025-BXD::dieu_7", "TT-14-2025-BXD::dieu_23",
    "ND-158-2024::dieu_17", "TT-12-2025-BXD::dieu_18", "ND-218-2026::dieu_21", "ND-67-2023::dieu_68", "TT-12-2025-BCA::dieu_30",
    "TT-14-2025-BXD::dieu_28", "ND-67-2023::dieu_65", "ND-158-2024::dieu_40", "ND-158-2024::dieu_3", "ND-218-2026::dieu_25",
    "ND-151-2024::dieu_6", "TT-12-2025-BCA::dieu_8", "ND-151-2024::dieu_24", "TT-12-2025-BCA::dieu_36", "ND-158-2024::dieu_25",
    "ND-158-2024::dieu_69", "ND-218-2026::dieu_19", "TT-12-2025-BXD::dieu_6", "TT-14-2025-BXD::dieu_26", "ND-67-2023::dieu_61",
    "ND-158-2024::dieu_45", "ND-158-2024::dieu_14", "ND-158-2024::dieu_68", "ND-218-2026::dieu_17", "TT-12-2025-BXD::dieu_13",
    "TT-14-2025-BXD::dieu_2", "ND-67-2023::dieu_67", "ND-158-2024::dieu_15", "ND-151-2024::dieu_10", "ND-218-2026::dieu_35",
    "TT-12-2025-BCA::dieu_39", "TT-14-2025-BXD::dieu_12", "TT-12-2025-BXD::dieu_5", "ND-67-2023::dieu_69", "ND-218-2026::dieu_11",
    "TT-12-2025-BCA::dieu_15", "ND-151-2024::dieu_14", "TT-14-2025-BXD::dieu_1", "TT-12-2025-BXD::dieu_24", "ND-218-2026::dieu_14",
    "ND-151-2024::dieu_9", "ND-67-2023::dieu_64", "TT-12-2025-BCA::dieu_28", "ND-218-2026::dieu_4", "TT-14-2025-BXD::dieu_8",
]

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    if len(SEEDS) != 50 or len(EXPECTED_FAMILIES) != 50:
        raise ValueError(f"seed_or_family_count={len(SEEDS)}/{len(EXPECTED_FAMILIES)}")
    errors = _verify_manifest(ROOT, ROOT / PLAN)
    if errors:
        raise ValueError({"plan_manifest_errors": errors})
    packets = [json.loads(s) for s in (ROOT / PLAN / "packets.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    if len(packets) != 50:
        raise ValueError("expected_50_plan_packets")
    rows, families = [], set()
    queries = set()
    for i, (packet, (query, fact)) in enumerate(zip(packets, SEEDS, strict=True), 1):
        source = packet["source"]
        family = packet["canonical_family"]
        if family != EXPECTED_FAMILIES[i - 1]:
            raise ValueError(f"source_family_seed_mismatch:{i}:{family}:{EXPECTED_FAMILIES[i - 1]}")
        if family in families:
            raise ValueError("duplicate_family:" + family)
        families.add(family)
        normalized_query = " ".join(query.casefold().split())
        if normalized_query in queries:
            raise ValueError(f"duplicate_query:{i}")
        queries.add(normalized_query)
        if query.count("?") != 1 or not query.endswith("?"):
            raise ValueError(f"bad_query:{i}")
        if not query.isascii() and not fact.isascii():
            pass
        else:
            raise ValueError(f"missing_vietnamese_diacritics:{i}")
        rows.append({
            "id": f"wave9-{i:03d}", "query": query, "topic": packet["topic"],
            "required_facts": [{"fact": fact, "quote": source["passage"]}],
            "canonical_family": family, "unit_id": packet["answer_unit_id"], "packet": packet,
            "source_review_state": "PENDING_PDF_AND_TRAIN_GATES", "train_admitted": False,
            "current_law_certified": False,
        })
    OUT.mkdir(parents=True)
    qpath = OUT / "questions.jsonl"
    qpath.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n")
    summary = {"schema": "source-relative-question-wave9-draft-v3", "question_rows": 50,
               "unique_families": len(families), "full_vietnamese_diacritics": True, "provider_calls": 0,
               "pdf_verification": "pending", "train_admitted": False, "current_law_certified": False}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    inputs = [ROOT / PLAN / "manifest.json", ROOT / PLAN / "packets.jsonl", Path(__file__).resolve()]
    manifest = {"schema": "source-relative-question-wave9-draft-manifest-v3",
                "inputs": {str(p.resolve()): sha(p) for p in inputs},
                "outputs": {p.name: sha(p) for p in OUT.iterdir() if p.is_file()}, "train_admitted": False}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
