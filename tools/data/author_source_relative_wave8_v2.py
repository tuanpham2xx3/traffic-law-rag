"""Author a fresh, source-bound Wave 8 batch from plan-v8. Provider-free."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from tools.data.amendment_train_promotion import _verify_manifest

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PLAN = H / "source-relative-question-wave8-plan-v8"
OUT = H / "source-relative-question-wave8-draft-v3"

# One standalone question and one atomic expected fact for each exact source family.
SEEDS = [
 ("Sau khi nhận đủ hồ sơ hợp lệ xin gia hạn thời gian lưu hành cho phương tiện Lào, cơ quan có thẩm quyền xử lý trong bao lâu và nếu không gia hạn thì phải làm gì?", "Trong 01 ngày làm việc, cơ quan có thẩm quyền gia hạn bằng văn bản hoặc ghi vào giấy phép liên vận và trả lại giấy phép; nếu không gia hạn thì trả lời bằng văn bản, nêu rõ lý do."),
 ("Cơ sở đào tạo lái xe phải dùng dữ liệu từ những hệ thống nào để phục vụ thanh tra, kiểm tra?", "Dữ liệu từ hệ thống quản lý, giám sát đào tạo lái xe và hệ thống thông tin chứng chỉ bồi dưỡng kiến thức pháp luật được dùng phục vụ thanh tra, kiểm tra và cung cấp cho cơ quan chức năng khi được yêu cầu."),
 ("Nếu hồ sơ đề nghị giới thiệu tuyến vận tải cần sửa đổi, bổ sung, cơ quan giới thiệu phải thông báo bằng cách nào và trong thời hạn nào?", "Cơ quan giới thiệu thông báo trực tiếp, bằng văn bản hoặc qua hệ thống dịch vụ công trực tuyến trong 01 ngày làm việc kể từ ngày nhận hồ sơ."),
 ("Kết thúc một kỳ sát hạch lái xe, ai thông qua và ký biên bản tổng hợp kết quả kỳ sát hạch?", "Chủ tịch Hội đồng sát hạch thông qua biên bản với các thành viên, thống nhất, ký tên và đóng dấu biên bản tổng hợp kết quả kỳ sát hạch."),
 ("Theo quy định được dẫn chiếu, hàng siêu trường làm cho xe hoặc tổ hợp xe có chiều dài bao ngoài từ mức nào?", "Một kích thước bao ngoài là chiều dài lớn hơn 20,0 mét."),
 ("Những xe nào được xếp vào nhóm xe làm nhiệm vụ trong tình trạng khẩn cấp theo quy định này?", "Bao gồm xe phục vụ Ban chỉ đạo và xe phục vụ các lực lượng chức năng được huy động khi tình trạng khẩn cấp được ban bố."),
 ("Xe hợp đồng từ 8 chỗ trở lên hoặc xe cải tạo từ loại trên 8 chỗ bị cấm dùng để đón, trả khách ở những địa điểm nào?", "Xe không được dùng để đón, trả khách tại trụ sở, văn phòng hoặc địa điểm cố định khác do đơn vị vận tải thuê hay hợp tác kinh doanh trên các tuyến đường phố."),
 ("Cơ quan chủ trì kiểm định Taximet còn phối hợp thực hiện những nhiệm vụ gì?", "Cơ quan này phối hợp thanh tra, kiểm tra và xử lý vi phạm hành chính đối với tổ chức kiểm định và sử dụng Taximet."),
 ("Bộ Kế hoạch và Đầu tư phối hợp bảo đảm kinh phí cho hạ tầng công nghệ phục vụ hoạt động nào?", "Bảo đảm kinh phí đầu tư hạ tầng công nghệ thông tin phục vụ quản lý hoạt động kinh doanh vận tải bằng xe ô tô."),
 ("Khi chở hàng rời, vật liệu xây dựng hoặc phế thải, xe phải đáp ứng yêu cầu nào về che phủ?", "Hàng phải được che đậy kín và việc vận chuyển phải theo quy định được dẫn chiếu tại Luật Trật tự, an toàn giao thông đường bộ."),
 ("Sở Xây dựng phải tiếp nhận phần mềm quản lý đào tạo lái xe do cơ quan nào chuyển giao?", "Cục Đường bộ Việt Nam chuyển giao phần mềm ứng dụng quản lý, giám sát đào tạo lái xe cho Sở Xây dựng."),
 ("Quỹ bảo hiểm xe cơ giới phối hợp thực hiện những hoạt động nào về tuyên truyền và hỗ trợ?", "Phối hợp tuyên truyền, giáo dục; đề phòng, hạn chế tổn thất và chi hỗ trợ nhân đạo theo quy định."),
 ("Trong bao lâu cơ quan tiếp nhận phải xem xét cấp mới hoặc cấp lại giấy phép dùng thiết bị phát tín hiệu ưu tiên sau khi nhận đủ hồ sơ hợp lệ?", "Trong 02 ngày làm việc kể từ ngày nhận đủ hồ sơ và văn bản đề nghị hợp lệ."),
 ("Những trường hợp nào có thể dẫn đến thu hồi giấy phép lưu hành xe, và cơ quan phải quyết định thu hồi trong bao lâu?", "Vi phạm điều kiện giấy phép hoặc gây hư hỏng công trình đường bộ mà chưa bồi thường, sửa chữa, khắc phục; quyết định thu hồi được ban hành trong 03 ngày làm việc kể từ khi phát hiện."),
 ("Quỹ bảo hiểm xe cơ giới phải được quản lý và sử dụng theo những nguyên tắc nào?", "Quỹ phải được quản lý, sử dụng minh bạch, hiệu quả và đúng mục đích."),
 ("Xe kinh doanh vận tải chở trẻ em mầm non, học sinh phải sơn màu gì và có dấu hiệu nhận biết ở đâu?", "Thân xe phải sơn màu vàng đậm; biển nhận biết đặt ở mặt trước và hai cạnh bên phía trên cửa sổ."),
 ("Danh mục tình huống giao thông và phương án xử lý phải được cập nhật, công bố với tần suất nào?", "Định kỳ hằng năm phải rà soát, cập nhật, bổ sung và công bố danh mục, dấu hiệu nhận biết cùng phương án xử lý."),
 ("Tổ giám sát sát hạch phải làm gì khi phát hiện vi phạm trong kỳ sát hạch?", "Lập biên bản và đề nghị Hội đồng sát hạch xử lý kịp thời, đúng quy định."),
 ("Sở Xây dựng phải truyền những nhóm dữ liệu đào tạo nào về Cục Đường bộ Việt Nam và từ thời điểm nào?", "Sở truyền dữ liệu thuộc các điểm a–d khoản 2 và điểm a–c khoản 5 Điều 25 về Cục Đường bộ Việt Nam từ ngày 01/07/2026."),
 ("Giấy tờ đã được cấp trước khi chuyển thẩm quyền còn được sử dụng đến khi nào?", "Giấy tờ chưa hết hiệu lực hoặc thời hạn tiếp tục được sử dụng đến khi hết hạn hoặc bị sửa đổi, thay thế, bãi bỏ, hủy bỏ hay thu hồi bởi cơ quan có thẩm quyền."),
 ("Người trong Công an nhân dân làm thủ tục đổi giấy phép lái xe phải nộp hồ sơ ở đâu và cần làm gì để đối chiếu?", "Nộp trực tiếp tại Phòng Cảnh sát giao thông hoặc Công an cấp xã được bố trí tiếp nhận; chụp ảnh tại cơ quan, xuất trình bản chính giấy tờ để đối chiếu và nộp lệ phí khi tiếp nhận."),
 ("Khi xếp chồng các kiện hàng dạng trụ có bề mặt trơn nhẵn, cần dùng biện pháp gì?", "Phải đặt vật liệu đệm lót giữa các lớp hàng để chống trơn trượt."),
 ("Sở Giao thông vận tải quản lý tuyến xe buýt nội tỉnh và liên tỉnh bằng những công việc nào?", "Xây dựng, điều chỉnh, bổ sung và công bố mạng lưới tuyến, biểu đồ chạy xe và giá vé."),
 ("Các khóa đào tạo đã kiểm tra hoàn thành trước ngày Thông tư có hiệu lực được xác nhận theo quy định nào?", "Tiếp tục xác nhận hoàn thành khóa học theo Thông tư 35/2024/TT-BGTVT."),
 ("Doanh nghiệp bảo hiểm phải nộp trước ngày 30 tháng 6 bao nhiêu phần trăm khoản đóng góp vào Quỹ bảo hiểm xe cơ giới?", "Nộp 50% tổng số tiền quy định tại các khoản 1 và 2 trước ngày 30 tháng 6 hằng năm."),
 ("Đơn vị vận tải phải xây dựng và ban hành quy trình điện tử để giải quyết thủ tục nào?", "Quy trình điện tử cấp giấy phép vận tải quốc tế và giấy phép liên vận đối với loại giấy phép có hạn ngạch."),
 ("Khi đổi giấy phép lái xe tại điểm tiếp nhận cấp xã, hồ sơ điện tử được xử lý và đồng bộ thế nào?", "Công an cấp xã tiếp nhận, kiểm tra, cập nhật, xác thực hồ sơ điện tử rồi đồng bộ dữ liệu vào hệ thống giấy phép lái xe tại Phòng Cảnh sát giao thông."),
 ("Khi mời, bảo lãnh người nước ngoài điều khiển xe cơ giới nước ngoài vào Việt Nam, cần thực hiện những thủ tục và quy định nào?", "Thực hiện thủ tục mời, bảo lãnh, trừ trường hợp miễn thị thực, đồng thời tuân thủ pháp luật về nhập cảnh, xuất cảnh, quá cảnh và cư trú."),
 ("Việc biên soạn, thẩm định và ban hành giáo trình đào tạo lái xe theo quy trình nào?", "Thực hiện theo trình tự quy định tại Phụ lục IX của Thông tư."),
 ("Giao diện hợp đồng vận tải điện tử phải hiển thị những thông tin liên hệ nào của đơn vị vận tải?", "Phải thể hiện tên hoặc logo và số điện thoại liên hệ trong trường hợp khẩn cấp."),
 ("Cơ sở đào tạo mô tô hạng A1, A, B1 sử dụng nhóm tài liệu nào làm tài liệu quản lý đào tạo?", "Sử dụng tài liệu tại các điểm a, e và g khoản 2 Điều 9."),
 ("Xe bánh xích lưu hành trên đường bộ phải có giấy tờ gì theo quy định được dẫn chiếu?", "Phải có giấy phép lưu hành xe theo Phụ lục IV do cơ quan có thẩm quyền cấp."),
 ("Hiệp hội Bảo hiểm Việt Nam phải báo cáo Bộ Tài chính về nội dung nào liên quan đến Quỹ bảo hiểm xe cơ giới?", "Hiệp hội báo cáo Bộ Tài chính về tỷ lệ đóng góp vào Quỹ bảo hiểm xe cơ giới."),
 ("Người có giấy phép lái xe nước ngoài làm thủ tục đổi giấy phép tại Việt Nam phải nộp hồ sơ ở đâu và cần làm gì để đối chiếu?", "Nộp trực tiếp tại Phòng Cảnh sát giao thông hoặc Công an cấp xã được bố trí tiếp nhận; chụp ảnh tại cơ quan, xuất trình bản chính giấy tờ để đối chiếu và nộp lệ phí khi tiếp nhận."),
 ("Người nâng hạng giấy phép lái xe thuộc các nhóm hạng được liệt kê tại điểm a phải có thời gian lái xe an toàn tối thiểu bao lâu?", "Thời gian lái xe an toàn đối với các trường hợp nâng hạng được liệt kê tại điểm a là từ 02 năm trở lên."),
 ("Khi các kiện hàng có khoảng cách hoặc còn khoảng trống trong thùng xe, phải làm gì để hàng không va chạm hay xê dịch?", "Dùng thiết bị, dụng cụ chèn lót để chống va chạm, xê dịch và cố định hàng hóa."),
 ("Những loại xe nào phải lắp thiết bị ghi nhận hình ảnh người lái xe?", "Xe kinh doanh chở từ 08 chỗ trở lên, xe ô tô đầu kéo, xe cứu thương và xe cứu hộ giao thông đường bộ phải lắp thiết bị này."),
 ("Giấy chứng nhận đăng ký kinh doanh trong hồ sơ vận tải phải có những mã số đăng ký nào?", "Gồm mã số doanh nghiệp, đơn vị phụ thuộc, hợp tác xã, liên hiệp hợp tác xã, tổ hợp tác và hộ kinh doanh."),
 ("Bảo hiểm bắt buộc trách nhiệm dân sự của chủ xe cơ giới bồi thường những thiệt hại nào cho người thứ ba?", "Bồi thường thiệt hại ngoài hợp đồng về sức khỏe, tính mạng và tài sản của người thứ ba do xe cơ giới tham gia giao thông, hoạt động gây ra."),
 ("Giấy vận tải hàng hóa cần có những thông tin tối thiểu nào và phải lưu trong bao lâu?", "Giấy vận tải ghi đơn vị vận tải, biển số xe, bên thuê, hành trình, thông tin hợp đồng nếu có, loại và khối lượng hàng; lưu tối thiểu 03 năm."),
 ("Khi lưu hành xe quá tải trọng hoặc quá khổ giới hạn trên đường bộ, phải có giấy phép nào?", "Phải có giấy phép lưu hành xe theo Phụ lục III do cơ quan có thẩm quyền cấp."),
 ("Nếu thiết bị dùng trong sát hạch lái xe hoạt động không chính xác hoặc không ổn định, đơn vị phải báo cho ai?", "Báo cáo Phòng Cảnh sát giao thông và Cục Cảnh sát giao thông để xử lý kịp thời."),
 ("Trong hồ sơ xin cấp mới giấy phép sử dụng thiết bị phát tín hiệu ưu tiên, cơ quan hoặc tổ chức cần nộp giấy tờ nào?", "Nộp văn bản đề nghị cấp giấy phép theo Mẫu số 02b Phụ lục II."),
 ("Báo cáo quyết toán năm của Quỹ bảo hiểm xe cơ giới phải gửi cho ai và trước thời hạn nào?", "Gửi Bộ Tài chính và các doanh nghiệp bảo hiểm trước ngày 31 tháng 3 của năm kế tiếp, đồng thời công bố công khai cùng ý kiến kiểm toán."),
 ("Đơn vị kinh doanh vận tải nộp hồ sơ xin giấy phép vận tải quốc tế hoặc giấy phép liên vận qua những hình thức nào?", "Nộp trực tiếp, trực tuyến trên Cổng dịch vụ công quốc gia hoặc qua dịch vụ bưu chính."),
 ("Người khuyết tật học lái xe hạng A1 điều khiển xe mô tô ba bánh dành cho người khuyết tật được chọn hình thức đào tạo thế nào?", "Người học lựa chọn hình thức đào tạo theo khoản 1 Điều 4 của Thông tư."),
 ("Nếu hồ sơ xin Giấy phép liên vận Việt Nam–Lào cần sửa đổi, bổ sung, cơ quan có thẩm quyền phải thông báo trong bao lâu?", "Thông báo nội dung cần sửa đổi, bổ sung trong 01 ngày làm việc kể từ ngày nhận hồ sơ."),
 ("Khi vận chuyển hàng siêu trường, siêu trọng, cần dựa vào những yếu tố nào để chọn tuyến, phương tiện và cách xếp hàng?", "Căn cứ loại hàng và địa điểm đi, đến để chọn tuyến đường, phương tiện, thiết bị hỗ trợ và phương án xếp hàng phù hợp, bảo đảm an toàn."),
 ("Hồ sơ người học bồi dưỡng kiến thức pháp luật về giao thông cần nộp bao nhiêu ảnh, kích thước và điều kiện về thời điểm chụp ra sao?", "Cần 03 ảnh màu kích thước 2x3 cm, chụp không quá 06 tháng, kiểu căn cước."),
 ("Xe bốn bánh có gắn động cơ dùng kinh doanh vận tải hành khách phải đáp ứng điều kiện gì, và đơn vị cần hướng dẫn hành khách ra sao?", "Xe phải đáp ứng điều kiện tham gia giao thông; đơn vị phải hướng dẫn hành khách bảo đảm an toàn khi ngồi trên xe."),
]

TOPIC_OVERRIDES = {12: "fees_finance", 15: "fees_finance", 22: "infrastructure_safety", 25: "fees_finance", 33: "fees_finance", 39: "fees_finance", 44: "fees_finance"}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    if len(SEEDS) != 50:
        raise ValueError(f"seed_count={len(SEEDS)}")
    errors = _verify_manifest(ROOT, ROOT / PLAN)
    if errors:
        raise ValueError({"plan_manifest_errors": errors})
    packets = [json.loads(s) for s in (ROOT / PLAN / "packets.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    if len(packets) != 50:
        raise ValueError("expected_50_plan_packets")
    rows, families = [], set()
    for i, (packet, (query, fact)) in enumerate(zip(packets, SEEDS, strict=True), 1):
        source = packet["source"]
        family = packet["canonical_family"]
        if family in families:
            raise ValueError("duplicate_family:" + family)
        families.add(family)
        if query.count("?") != 1 or not query.endswith("?"):
            raise ValueError(f"bad_query:{i}")
        rows.append({
            "id": f"wave8b-{i:03d}", "query": query,
            "topic": TOPIC_OVERRIDES.get(i, packet["topic"]),
            "required_facts": [{"fact": fact, "quote": source["passage"]}],
            "canonical_family": family, "unit_id": packet["answer_unit_id"], "packet": packet,
            "source_review_state": "PENDING_PDF_AND_TRAIN_GATES", "train_admitted": False,
            "current_law_certified": False,
        })
    OUT.mkdir(parents=True)
    qpath = OUT / "questions.jsonl"
    qpath.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n")
    summary = {"schema": "source-relative-question-wave8-draft-v2", "question_rows": 50,
               "unique_families": len(families), "full_vietnamese_diacritics": True, "provider_calls": 0,
               "pdf_verification": "pending", "train_admitted": False, "current_law_certified": False}
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    inputs = [ROOT / PLAN / "manifest.json", ROOT / PLAN / "packets.jsonl", Path(__file__).resolve()]
    manifest = {"schema": "source-relative-question-wave8-draft-v2-manifest-v1",
                "inputs": {str(p.resolve()): sha(p) for p in inputs},
                "outputs": {p.name: sha(p) for p in OUT.iterdir() if p.is_file()}, "train_admitted": False}
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
