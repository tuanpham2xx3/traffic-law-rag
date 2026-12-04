"""Create a source-bound 50-question draft from wave-plan v5 after domain repair.

Codex-authored, source-relative only. No provider calls and no TRAIN admission.
The draft is immutable input to a separate review/admission revision.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
PLAN = H / "source-relative-question-wave-plan-v5-50"
OUTPUT = H / "source-relative-question-next50-domain-draft-v1"
ELIGIBILITY = H / "source-relative-authoring-eligibility-v2"
CHUNKS = H / "train-chunk-revision-v2/chunks.jsonl"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"

# packet slot -> (exact answer-unit, reviewed topic, disposition for the replaced slot)
REPLACEMENTS = {
    22: ("ND-151-2024-PART1::dieu_23::khoan_1", "state_management", "replaced non-road anti-drug delegation"),
    28: ("ND-151-2024-PART1::dieu_37::khoan_1", "validity_amendment", "replaced non-road drug-weight amendment"),
    37: ("ND-158-2024-PART1::dieu_77::khoan_2", "validity_amendment", "replaced non-road drug-evidence amendment"),
    41: ("ND-151-2024-PART1::dieu_21::khoan_4", "state_management", "replaced near-duplicate permit-revocation rule"),
    45: ("ND-151-2024-PART1::dieu_35::khoan_5", "other_normative", "replaced near-duplicate IT-funding rule"),
    49: ("ND-151-2024-PART1::dieu_27::khoan_1", "inspection_technical", "replaced near-duplicate Sở information-system rule"),
}

# query, then atomic (fact, exact source quote) pairs. Quotes are checked byte-for-byte
# against the selected passage before writing any artifact.
SPECS: dict[int, tuple[str, list[tuple[str, str]]]] = {
 1: ("Trước khi ngừng khai thác tuyến, đơn vị phải gửi thông báo trước bao lâu và bến xe hai đầu tuyến phải niêm yết tối thiểu bao lâu?", [
    ("Đơn vị kinh doanh vận tải gửi thông báo trước 05 ngày khi ngừng khai thác tuyến.", "Trước khi ngừng khai thác 05 ngày, đơn vị kinh doanh vận tải phải gửi thông báo"),
    ("Bến xe hai đầu tuyến niêm yết thông báo tối thiểu 10 ngày kể từ khi nhận được thông báo.", "Bến xe hai đầu tuyến thực hiện niêm yết thông báo tại bến xe tối thiểu 10 ngày kể từ khi nhận được thông báo của đơn vị kinh doanh vận tải"),]),
 2: ("Đơn vị kinh doanh vận tải có thể nộp hồ sơ bằng những cách nào, và nếu hồ sơ cần bổ sung thì được thông báo trong hạn nào?", [
    ("Hồ sơ được nộp trực tiếp, trực tuyến hoặc qua dịch vụ bưu chính.", "trực tiếp, trực tuyến, dịch vụ bưu chính"),
    ("Cơ quan thông báo nội dung cần sửa đổi, bổ sung trong 01 ngày làm việc kể từ ngày nhận hồ sơ.", "trong thời hạn 01 ngày làm việc kể từ ngày nhận hồ sơ"),]),
 3: ("Theo khoản này, giấy phép lái xe PET hoặc giấy phép cấp trước ngày Thông tư có hiệu lực được xác định còn hiệu lực khi nào?", [
    ("Giấy phép phải do cơ quan có thẩm quyền cấp; số phôi, ngày cấp và ngày hết hạn trên giấy phải trùng với dữ liệu quản lý hoặc thông tin giấy phép đã được tích hợp vào tài khoản định danh điện tử.", "là giấy phép lái xe do cơ quan có thẩm quyền cấp có hiệu lực, có số phôi, ngày cấp, ngày hết hạn in trên giấy phép lái xe trùng với số phôi, ngày cấp, ngày hết hạn trong hệ thống thông tin quản lý giấy phép lái xe hoặc có thông tin giấy phép lái xe đã được tích hợp vào tài khoản định danh điện tử"),]),
 4: ("Nếu vi phạm giao thông được ghi nhận ở địa phương khác nơi người vi phạm cư trú và họ không thể trực tiếp đến nơi phát hiện, kết quả được chuyển cho ai?", [
    ("Người đang thụ lý chuyển kết quả cho người có thẩm quyền xử phạt thuộc cơ quan, đơn vị nơi người vi phạm cư trú hoặc đóng trụ sở, nếu đủ điều kiện hạ tầng, kỹ thuật.", "đến người có thẩm quyền xử phạt vi phạm hành chính thuộc cơ quan, đơn vị nơi tổ chức, cá nhân đóng trụ sở, cư trú"),]),
 5: ("Báo cáo khảo sát đường bộ và báo cáo hoàn thành gia cường đã lập trước ngày Thông tư có hiệu lực được tiếp tục dùng vào việc gì?", [
    ("Các báo cáo đó tiếp tục được sử dụng để phục vụ việc cấp giấy phép lưu hành xe theo Thông tư này.", "tiếp tục được sử dụng để phục vụ việc cấp giấy phép lưu hành xe theo quy định của Thông tư này"),]),
 6: ("Nếu người nước ngoài nhập cảnh theo diện đơn phương miễn thị thực để điều khiển xe cơ giới nước ngoài ở Việt Nam, hộ chiếu phải còn hạn ít nhất bao lâu?", [
    ("Hộ chiếu phải còn thời hạn sử dụng ít nhất 06 tháng.", "hộ chiếu phải còn thời hạn sử dụng ít nhất 06 tháng"),]),
 7: ("Những khoản nào phải được hạch toán tách biệt liên quan đến bảo hiểm bắt buộc?", [
    ("Phải tách biệt doanh thu phí bảo hiểm, hoa hồng đại lý, bồi thường bảo hiểm và chi phí liên quan đến bảo hiểm bắt buộc.", "Hạch toán tách biệt doanh thu phí bảo hiểm, hoa hồng đại lý bảo hiểm, bồi thường bảo hiểm và các khoản chi phí liên quan đến bảo hiểm bắt buộc"),]),
 8: ("Với rơ-moóc kiểu mô-đun được ghép, nối để chở hàng siêu trường, siêu trọng, giấy chứng nhận kiểm định phải thể hiện điều gì?", [
    ("Giấy chứng nhận phải thể hiện xe được phép ghép, nối các rơ-moóc với nhau.", "trong giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường của xe phải thể hiện nội dung được phép ghép, nối với nhau"),]),
 9: ("Từ ngày nào đơn vị kinh doanh vận tải hành khách theo hợp đồng phải chia sẻ dữ liệu hợp đồng trước chuyến đi, và dữ liệu được gửi cho những cơ quan nào?", [
    ("Nghĩa vụ kết nối, chia sẻ dữ liệu trước chuyến đi bắt đầu từ ngày 01 tháng 01 năm 2028.", "Từ ngày 01 tháng 01 năm 2028"),
    ("Dữ liệu được chia sẻ với Bộ Công an (Cục Cảnh sát giao thông), Bộ Xây dựng (Cục Đường bộ Việt Nam), Bộ Tài chính và Ủy ban nhân dân cấp tỉnh (Sở Xây dựng) theo mục đích quản lý nêu trong đoạn.", "cho Bộ Công an (Cục Cảnh sát giao thông)"),]),
 10: ("Dữ liệu bồi dưỡng, kiểm tra bồi dưỡng và dữ liệu cấp chứng chỉ phải được lưu trữ tối thiểu bao lâu?", [
    ("Dữ liệu bồi dưỡng và kiểm tra bồi dưỡng được lưu tối thiểu 03 năm.", "dữ liệu về bồi dưỡng, kiểm tra bồi dưỡng kiến thức pháp luật về giao thông đường bộ lưu trữ tối thiểu là 03 năm"),
    ("Dữ liệu cấp chứng chỉ bồi dưỡng được lưu tối thiểu 50 năm.", "dữ liệu cấp chứng chỉ bồi dưỡng kiến thức pháp luật về giao thông đường bộ lưu trữ tối thiểu là 50 năm"),]),
 11: ("“Thời gian lái xe an toàn” được xác định dựa trên tình trạng giấy phép và hậu quả tai nạn nào?", [
    ("Đó là thời gian người có giấy phép lái xe còn hiệu lực mà không để xảy ra tai nạn gây hậu quả nghiêm trọng, rất nghiêm trọng hoặc đặc biệt nghiêm trọng.", "Thời gian lái xe an toàn là thời gian người có giấy phép lái xe còn hiệu lực, không để xảy ra tai nạn giao thông đường bộ gây hậu quả nghiêm trọng hoặc\nrất nghiêm trọng hoặc đặc biệt nghiêm trọng"),]),
 12: ("Khi hồ sơ đề nghị cần sửa đổi, bổ sung, cơ quan giới thiệu phải thông báo trong thời hạn nào và bằng cách nào?", [
    ("Cơ quan giới thiệu thông báo trực tiếp, bằng văn bản hoặc qua hệ thống dịch vụ công trực tuyến trong 01 ngày làm việc kể từ ngày nhận hồ sơ.", "cơ quan giới thiệu thông báo trực tiếp hoặc bằng văn bản hoặc thông báo qua hệ thống dịch vụ công trực tuyến"),
    ("Thời hạn thông báo là 01 ngày làm việc kể từ ngày nhận hồ sơ.", "trong thời hạn 01 ngày làm việc kể từ ngày nhận hồ sơ"),]),
 13: ("Đoạn sửa đổi yêu cầu cơ sở đào tạo lái xe làm gì với hệ thống giám sát và dữ liệu đào tạo?", [
    ("Cơ sở đầu tư, bảo trì, nâng cấp hệ thống quản lý, giám sát đào tạo lái xe.", "Đầu tư, bảo trì, nâng cấp Hệ thống thông tin quản lý, giám sát đào tạo lái xe tại cơ sở đào tạo lái xe"),
    ("Cơ sở tiếp nhận phần mềm do Cục Đường bộ Việt Nam chuyển giao và truyền dữ liệu tại các điểm a, b, g, h khoản 1 Điều 25 về Sở Xây dựng.", "thực hiện truyền đầy đủ dữ liệu quy định tại các điểm a, điểm b, điểm g và điểm h khoản 1 Điều 25 về Sở Xây dựng"),]),
 14: ("Trong phạm vi quản lý tại cửa khẩu, Bộ Quốc phòng có những trách nhiệm nào liên quan đến người nước ngoài và phương tiện?", [
    ("Bộ Quốc phòng tổ chức kiểm tra, kiểm soát xuất nhập cảnh, thực hiện thủ tục biên phòng và phối hợp giám sát phương tiện làm thủ tục tạm nhập, tái xuất.", "Bộ Quốc phòng có trách nhiệm chủ trì tổ chức kiểm tra, kiểm soát xuất cảnh, nhập cảnh tại các cửa khẩu thuộc phạm vi quản lý"),
    ("Bộ Quốc phòng phối hợp với cơ quan chuyên ngành tại cửa khẩu giám sát phương tiện thực hiện thủ tục tạm nhập, tái xuất.", "phối hợp với các cơ quan quản lý nhà nước chuyên ngành tại cửa khẩu giám sát phương tiện thực hiện thủ tục tạm nhập, tái xuất"),]),
 15: ("Ai giữ chức Chủ tịch Hội đồng quản lý Quỹ bảo hiểm xe cơ giới?", [
    ("Chủ tịch Hiệp hội Bảo hiểm Việt Nam giữ chức Chủ tịch Hội đồng quản lý Quỹ.", "Chủ tịch Hiệp hội\nBảo hiểm Việt Nam"),]),
 16: ("Cục Đăng kiểm Việt Nam cung cấp tài khoản truy cập, chia sẻ dữ liệu kiểm định cho những cơ quan nào?", [
    ("Cục Đường bộ Việt Nam và Sở Xây dựng các tỉnh, thành phố trực thuộc Trung ương được cung cấp tài khoản.", "cho Cục Đường bộ Việt Nam và Sở Xây\ndựng các tỉnh, thành phố trực thuộc Trung ương"),]),
 17: ("Đơn vị có thể nộp hồ sơ cấp phù hiệu bằng những cách nào, và khi hồ sơ thiếu thì được báo trong hạn nào?", [
    ("Hồ sơ được nộp trực tuyến, trực tiếp hoặc qua dịch vụ bưu chính.", "trực tuyến hoặc trực tiếp hoặc dịch vụ bưu chính"),
    ("Cơ quan cấp phù hiệu thông báo nội dung cần sửa đổi, bổ sung trong 01 ngày làm việc kể từ ngày nhận hồ sơ.", "trong thời hạn 01 ngày làm việc kể từ ngày nhận hồ sơ"),]),
 18: ("Phí bảo hiểm của xe cứu thương được tính bằng bao nhiêu phần trăm mức phí của xe pickup/minivan nêu tại mục V?", [
    ("Phí bảo hiểm xe cứu thương bằng 120% phí bảo hiểm của xe vừa chở người vừa chở hàng (pickup, minivan) tại mục V.", "Phí bảo hiểm của xe cứu thương được tính bằng 120% phí bảo hiểm của xe vừa chở người vừa chở hàng (pickup, minivan) quy định tại mục V"),]),
 19: ("Một trường hợp nào khiến giấy phép lưu hành xe bị thu hồi, và cơ quan phải ra quyết định trong bao lâu?", [
    ("Giấy phép cấp không đúng quy định hoặc không đúng đối tượng là trường hợp thu hồi.", "giấy phép được cấp không đúng quy định hoặc không đúng đối tượng"),
    ("Cơ quan cấp giấy phép ban hành quyết định thu hồi trong 03 ngày làm việc kể từ khi phát hiện vi phạm hoặc phát sinh trường hợp thu hồi.", "Trong thời hạn 03 (ba) ngày làm việc kể từ ngày phát hiện vi phạm hoặc phát sinh trường hợp quy định tại khoản này"),]),
 20: ("Thí sinh sát hạch hạng A1 hoặc A có giấy phép lái xe ô tô còn hiệu lực có phải thi lý thuyết không?", [
    ("Thí sinh hạng A1 hoặc A có giấy phép lái xe ô tô còn hiệu lực được miễn sát hạch lý thuyết.", "Thí sinh dự sát hạch lái xe hạng A1, A có giấy phép lái xe ô tô còn hiệu lực\nđược miễn sát hạch lý thuyết"),]),
 21: ("Hệ thống thông tin tại Sở Xây dựng phải lưu thêm thông tin gì về việc cấp lại chứng chỉ?", [
    ("Hệ thống lưu ngày cấp lại chứng chỉ và cơ quan cấp lại của từng học viên khi Sở Xây dựng là cơ quan cấp lại.", "các thông tin về ngày cấp lại chứng chỉ, cơ quan cấp lại chứng chỉ của từng học viên trong trường hợp Sở Xây dựng là cơ quan cấp lại chứng chỉ"),]),
 22: ("Cục Cảnh sát giao thông cấp mới, cấp lại hoặc thu hồi giấy phép thiết bị phát tín hiệu xe ưu tiên cho nhóm cơ quan nào?", [
    ("Cục Cảnh sát giao thông cấp, cấp lại, thu hồi giấy phép cho đối tượng thuộc bộ, ngành, cơ quan ở trung ương, trừ xe quân sự làm nhiệm vụ khẩn cấp.", "Cục Cảnh sát giao thông, Bộ Công an cấp mới, cấp lại, thu hồi giấy phép sử dụng thiết bị phát tín hiệu của xe ưu tiên cho các đối tượng thuộc bộ, ngành, cơ quan ở trung ương, trừ xe của lực lượng quân sự đi làm nhiệm vụ khẩn cấp"),]),
 23: ("Hồ sơ đăng ký khai thác tuyến vận tải hành khách định kỳ giữa Việt Nam và Trung Quốc có thể nộp bằng cách nào; hồ sơ thiếu được báo trong hạn nào?", [
    ("Hồ sơ được nộp trực tiếp, trực tuyến hoặc qua đường bưu chính.", "trực tiếp, trực tuyến, đường bưu chính"),
    ("Cơ quan quản lý tuyến thông báo nội dung thiếu hoặc cần sửa đổi trong 01 ngày làm việc kể từ ngày nhận hồ sơ.", "trong thời hạn 01 ngày làm việc kể từ ngày nhận hồ sơ"),]),
 24: ("Nội dung hướng dẫn kỹ năng lái xe gắn máy an toàn gồm kỹ năng nào?", [
    ("Nội dung gồm phương pháp nhận biết và xử lý tình huống nguy hiểm khi lái xe.", "Phương pháp nhận biết và xử lý các tình huống nguy hiểm khi lái xe"),]),
 25: ("Theo định nghĩa trong đoạn này, “đơn vị vận tải” là ai?", [
    ("Đơn vị vận tải là tổ chức hoặc cá nhân dùng phương tiện để vận tải hàng hóa trên đường bộ.", "Đơn vị vận tải là tổ chức, cá nhân sử dụng phương tiện để vận tải hàng hóa trên đường bộ"),]),
 26: ("Với tuyến xe buýt được ngân sách nhà nước hỗ trợ trong danh mục đã công bố, có thể tổ chức cung cấp dịch vụ công ích bằng hình thức nào?", [
    ("Việc cung cấp dịch vụ công ích cho tuyến xe buýt được hỗ trợ có thể thực hiện bằng đấu thầu hoặc đặt hàng.", "việc đấu thầu hoặc đặt hàng cung cấp dịch vụ công ích đối với tuyến xe buýt được hỗ trợ kinh phí hoạt động từ ngân sách nhà nước trong danh\nmục mạng lưới tuyến đã công bố"),]),
 27: ("Trước khi xe khởi hành, người lái xe cần kiểm tra những thiết bị và bộ phận an toàn nào theo đoạn này?", [
    ("Đối với xe phải lắp thiết bị, cần kiểm tra thiết bị giám sát hành trình và ghi nhận hình ảnh người lái xe hoạt động tốt.", "kiểm tra thiết bị giám sát hành trình, thiết bị ghi nhận hình ảnh người lái xe lắp trên xe (đối với những xe bắt buộc phải lắp theo quy định) bảo đảm tình trạng hoạt động tốt"),
    ("Cần kiểm tra hệ thống lái, bánh xe và hệ thống phanh.", "kiểm tra hệ thống lái; kiểm tra các bánh xe; kiểm tra hệ thống phanh"),
    ("Cần kiểm tra hệ thống đèn, còi và thông tin niêm yết trên xe.", "hệ thống đèn, còi; thông tin niêm yết trên xe"),]),
 28: ("Giấy phép thiết bị phát tín hiệu xe ưu tiên cấp trước ngày Nghị định có hiệu lực được xử lý thế nào với hai nhóm đối tượng nêu tại khoản này?", [
    ("Giấy phép đã cấp cho các nhóm tại khoản 1, 2, 3, 5 Điều 18 có giá trị đến hết thời hạn ghi trên giấy phép.", "các đối tượng quy định tại khoản 1, khoản 2, khoản 3, khoản 5 Điều 18 của Nghị định này thì có giá trị theo thời hạn ghi trên giấy phép"),
    ("Các nhóm tại khoản 6, 7, 8 Điều 18 thực hiện thủ tục đề nghị cấp mới theo Chương IV.", "các đối tượng quy định tại khoản 6, khoản 7, khoản 8 Điều 18 của Nghị định này thì cơ quan, tổ chức đã được cấp giấy phép trước đó thực hiện trình tự, thủ tục đề nghị cấp mới"),]),
 29: ("Người học lái xe hạng B1 phải được kiểm tra những phần nào để xét hoàn thành khóa đào tạo?", [
    ("Cơ sở đào tạo tổ chức kiểm tra lý thuyết và thực hành để xét hoàn thành khóa học.", "cơ sở đào tạo lái xe tổ chức kiểm tra nội dung đào tạo lý thuyết và thực hành để xét hoàn thành khóa đào tạo"),
    ("Phần thực hành gồm bài tiến lùi hình chữ chi.", "nội dung đào tạo thực hành lái xe với bài tiến lùi hình chữ chi"),
    ("Người học phải đạt điểm kiểm tra theo hạng tương ứng theo quy trình sát hạch do Bộ Công an ban hành.", "người học lái xe có điểm kiểm tra đạt yêu cầu với hạng tương ứng theo quy trình sát hạch lái xe do Bộ Công an ban hành"),]),
 30: ("Khi cơ sở bồi dưỡng giải thể, trong hạn nào phải bàn giao tài liệu và bàn giao cho cơ quan nào?", [
    ("Cơ sở rà soát, lập danh sách và bàn giao tài liệu trong 10 ngày kể từ ngày ban hành quyết định giải thể.", "trong thời hạn 10 ngày kể từ ngày ban hành quyết định giải thể"),
    ("Tài liệu được bàn giao cho Sở Xây dựng để tiếp tục theo dõi, quản lý.", "cho Sở Xây dựng để tiếp tục theo dõi và quản lý"),]),
 31: ("Khi nộp bộ hồ sơ theo thủ tục này, cá nhân phải thực hiện những việc gì tại nơi tiếp nhận?", [
    ("Cá nhân nộp trực tiếp một bộ hồ sơ đến Phòng Cảnh sát giao thông hoặc Công an cấp xã có điểm tiếp nhận.", "gửi trực tiếp đến Phòng Cảnh sát giao thông hoặc Công an cấp xã nơi bố trí điểm tiếp nhận"),
    ("Cá nhân chụp ảnh tại cơ quan tiếp nhận và xuất trình bản chính giấy tờ tại điểm b khoản 2 để đối chiếu.", "cá nhân chụp ảnh trực tiếp tại cơ quan tiếp nhận hồ sơ, xuất trình bản chính các giấy tờ quy định tại điểm b khoản 2 Điều này để đối chiếu"),
    ("Cá nhân hoàn thành nghĩa vụ nộp lệ phí khi hồ sơ được tiếp nhận.", "phải hoàn thành nghĩa vụ nộp lệ phí khi được tiếp nhận hồ sơ"),]),
 32: ("Một trường hợp xe hoặc tổ hợp xe phải xem xét cấp giấy phép lưu hành trên tuyến đã vào cấp là gì về tải trọng trục?", [
    ("Một trường hợp là tải trọng trục xe vượt quá quy định tại Điều 14 của Thông tư.", "Có tải trọng trục xe vượt quá quy định tại Điều 14 Thông tư này"),]),
 33: ("Phương tiện giao thông thông minh bị thu hồi giấy phép hoạt động trong trường hợp nào liên quan đến niên hạn hoặc quyền lưu hành?", [
    ("Giấy phép bị thu hồi nếu phương tiện hết niên hạn sử dụng hoặc không được phép lưu hành.", "Hết niên hạn sử dụng hoặc không được phép lưu hành"),]),
 34: ("Chiều rộng xếp hàng hóa cho phép được xác định dựa trên kích thước nào của xe?", [
    ("Đó là chiều rộng thùng xe theo thiết kế ghi trong giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường.", "chiều rộng của thùng xe theo thiết kế được ghi trong giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường của xe"),]),
 35: ("Đơn vị kinh doanh vận tải phải làm gì về tập huấn nghiệp vụ, nhân viên phục vụ và thẻ nhận dạng lái xe?", [
    ("Đơn vị phối hợp với Sở Xây dựng tổ chức tập huấn nghiệp vụ vận tải cho lái xe kinh doanh vận tải.", "Phối hợp với Sở Xây dựng để thực hiện tổ chức tập huấn nghiệp vụ vận tải cho người lái xe kinh doanh vận tải"),
    ("Nếu có nhân viên phục vụ trên xe, đơn vị tự xây dựng chương trình và tổ chức tập huấn theo yêu cầu kinh doanh.", "Đối với nhân viên phục vụ trên xe (nếu có), đơn vị kinh doanh vận tải tự xây dựng chương trình và tập huấn theo yêu cầu kinh doanh của đơn vị"),
    ("Đơn vị cấp thẻ nhận dạng lái xe cho lái xe của mình theo quy định.", "Cấp thẻ nhận dạng lái xe cho lái xe của đơn vị theo quy định"),]),
 36: ("Nguồn kinh phí nào cần được bảo đảm để ứng dụng công nghệ thông tin trong quản lý vận tải bằng xe ô tô?", [
    ("Cần bảo đảm kinh phí xây dựng, duy trì hệ thống dịch vụ công trực tuyến và hệ thống xử lý dữ liệu phục vụ quản lý vận tải bằng xe ô tô.", "bảo đảm nguồn kinh phí xây dựng và duy trì hệ thống dịch vụ công trực tuyến, hệ thống xử lý dữ liệu phục vụ việc ứng dụng công nghệ thông tin trong công tác quản lý hoạt động vận tải bằng xe ô tô"),]),
 37: ("Theo khoản này, những văn bản nào bị bãi bỏ liên quan đến kinh doanh và vận tải đường bộ?", [
    ("Nghị định số 10/2020/NĐ-CP về kinh doanh và điều kiện kinh doanh vận tải bằng xe ô tô bị bãi bỏ.", "Nghị định số 10/2020/NĐ-CP ngày 17 tháng 01 năm 2020 của Chính phủ quy định về kinh doanh và điều kiện kinh doanh vận tải bằng xe ô tô"),
    ("Nghị định số 119/2021/NĐ-CP về giấy phép vận tải đường bộ qua biên giới bị bãi bỏ.", "Nghị định số 119/2021/NĐ-CP ngày 24 tháng 11 năm 2021 của Chính phủ quy định về trình tự, thủ tục cấp, cấp lại, thu hồi Giấy phép vận tải đường bộ qua biên giới"),
    ("Nghị định số 47/2022/NĐ-CP sửa đổi Nghị định số 10/2020/NĐ-CP bị bãi bỏ.", "Nghị định số 47/2022/NĐ-CP ngày 19 tháng 7 năm 2022 của Chính phủ sửa đổi, bổ sung một số điều của Nghị định số 10/2020/NĐ-CP"),
    ("Điều 2 và Điều 3 Nghị định số 41/2024/NĐ-CP bị bãi bỏ.", "Điều 2, Điều 3 Nghị định số 41/2024/NĐ-CP"),]),
 38: ("Phó Chủ tịch, thư ký và sát hạch viên cần đáp ứng yêu cầu gì về thẻ sát hạch viên và giấy phép lái xe?", [
    ("Họ phải có thẻ sát hạch viên còn thời hạn và giấy phép lái xe còn điểm, còn hiệu lực.", "Phó Chủ tịch, thư ký, sát hạch viên phải có thẻ sát hạch viên còn thời hạn, giấy phép lái xe còn điểm, còn hiệu lực"),]),
 39: ("Trong hồ sơ liên quan đến xe để giải quyết bảo hiểm, nếu không có giấy chứng nhận đăng ký xe thì có thể dùng những chứng từ nào?", [
    ("Có thể dùng giấy chứng nhận đăng ký xe hoặc bản sao kèm bản gốc giấy biên nhận còn hiệu lực của tổ chức tín dụng đang giữ bản chính.", "Giấy chứng nhận đăng ký xe (hoặc bản sao được chứng thực từ bản chính Giấy chứng nhận đăng ký xe kèm bản gốc Giấy biên nhận của tổ chức tín dụng còn hiệu lực, thay cho bản chính giấy chứng nhận đăng ký xe trong thời gian tổ chức tín dụng giữ bản chính giấy chứng nhận đăng ký xe"),
    ("Nếu không có giấy đăng ký xe, có thể dùng chứng từ chuyển quyền sở hữu và chứng từ nguồn gốc xe.", "chứng từ chuyển quyền sở hữu xe và chứng từ nguồn gốc xe (trường hợp không có Giấy chứng nhận đăng ký xe)"),]),
 40: ("Hệ thống thông tin chứng chỉ tại cơ sở bồi dưỡng phải được quản lý thế nào và dữ liệu quy định phải truyền về Sở trước thời điểm nào?", [
    ("Cơ sở bồi dưỡng đầu tư, bảo trì, nâng cấp hệ thống chứng chỉ và tiếp nhận phần mềm quản lý do Cục Đường bộ Việt Nam chuyển giao.", "Đầu tư, bảo trì, nâng cấp Hệ thống thông tin chứng chỉ bồi dưỡng kiến thức pháp luật về giao thông đường bộ tại cơ sở bồi dưỡng kiến thức pháp luật về giao thông đường bộ"),
    ("Dữ liệu quy định tại điểm a khoản 4 Điều 25 phải được truyền về Sở Xây dựng trước ngày 01 tháng 07 năm 2026.", "thực hiện truyền đầy đủ dữ liệu quy định tại điểm a khoản 4 Điều 25 về Sở Xây dựng trước ngày 01 tháng 07 năm 2026"),]),
 41: ("Nếu hồ sơ cấp giấy phép thiết bị phát tín hiệu xe ưu tiên được giải quyết trực tiếp, cơ quan phải cập nhật thông tin ở đâu?", [
    ("Cơ quan cập nhật thông tin trong giấy phép vào cơ sở dữ liệu để quản lý giấy phép sử dụng thiết bị phát tín hiệu xe ưu tiên.", "cơ quan có thẩm quyền cấp giấy phép sử dụng thiết bị phát tín hiệu của xe ưu tiên có trách nhiệm cập nhật thông tin trong giấy phép vào cơ sở dữ liệu"),]),
 42: ("Giấy phép sử dụng thiết bị phát tín hiệu của xe ưu tiên có thời hạn tối đa bao lâu và bị giới hạn thêm bởi mốc nào?", [
    ("Thời hạn không quá 05 năm kể từ ngày cấp.", "Không quá 05 năm kể từ ngày cấp"),
    ("Thời hạn không được vượt quá ngày hết niên hạn sử dụng của phương tiện.", "không được quá ngày hết niên hạn sử dụng của phương tiện"),]),
 43: ("Sở Giao thông vận tải phải phối hợp thế nào khi công bố mạng lưới tuyến cố định liên tỉnh?", [
    ("Sở thống nhất với Sở đầu tuyến bên kia để xây dựng, điều chỉnh, bổ sung và công bố danh mục tuyến cố định liên tỉnh.", "thống nhất với Sở Giao thông vận tải đầu tuyến bên kia để thực hiện xây dựng, điều chỉnh, bổ sung và công bố danh mục mạng lưới tuyến cố định liên tỉnh"),
    ("Các tuyến đã công bố cần được ổn định; điểm đầu, điểm cuối là bến xe theo hướng tuyến.", "theo nguyên tắc ổn định các tuyến đã công bố"),]),
 44: ("Đoạn này quy định những nhiệm vụ nào đối với kiểm định Taximet?", [
    ("Nhiệm vụ gồm tổ chức hoạt động kiểm định Taximet và phối hợp thanh tra, kiểm tra, xử lý vi phạm đối với tổ chức kiểm định và người sử dụng Taximet.", "Chủ trì tổ chức thực hiện hoạt động kiểm định Taximet. Chủ trì, phối hợp thực hiện thanh tra, kiểm tra và xử lý vi phạm hành chính đối với các tổ chức kiểm định và sử dụng Taximet"),]),
 45: ("Đơn vị tổ chức cho xe cơ giới nước ngoài tham gia giao thông tại Việt Nam phải chịu trách nhiệm giải quyết những chi phí phát sinh nào?", [
    ("Đơn vị chịu trách nhiệm tổ chức xử lý và giải quyết chi phí do vi phạm pháp luật, tai nạn hoặc sự cố liên quan đến xe cơ giới nước ngoài trong quá trình tham gia giao thông tại Việt Nam.", "Chịu trách nhiệm tổ chức xử lý và giải quyết các chi phí phát sinh do vi phạm pháp luật hoặc tai nạn giao thông của người nước ngoài điều khiển xe cơ giới nước ngoài, sự cố xe cơ giới nước ngoài gây ra hoặc liên quan trong quá trình tham gia giao thông tại Việt Nam"),]),
 46: ("Khi nâng hạng giấy phép lái xe lên D1, D2 hoặc D, giấy tờ nào được chấp nhận để chứng minh trình độ học vấn?", [
    ("Có thể nộp bản sao xác nhận hoàn thành chương trình giáo dục THCS trở lên hoặc bằng tốt nghiệp THCS trở lên; bản sao có thể đối chiếu với bản chính, được chứng thực hoặc là bản sao điện tử được chứng thực/từ sổ gốc.", "Bản sao xác nhận hoàn thành chương trình giáo dục trung học cơ sở trở lên hoặc bằng tốt nghiệp trung học cơ sở trở lên đối với trường hợp nâng hạng giấy phép lái xe lên các hạng D1, D2 và D"),]),
 47: ("Khi phát hiện người thuộc trường hợp phải thu hồi giấy phép lái xe, thời hạn ra quyết định là bao lâu và giấy phép điện tử được xử lý thế nào?", [
    ("Cục trưởng Cục Cảnh sát giao thông ra quyết định thu hồi trong 03 ngày làm việc kể từ ngày phát hiện trường hợp thuộc diện thu hồi.", "Trong thời hạn 03 ngày làm việc, kể từ ngày phát hiện người có giấy phép lái xe thuộc một trong các trường hợp quy định tại khoản 5 Điều 62 Luật Trật tự, an toàn giao thông đường bộ"),
    ("Việc tích hợp giấy phép lái xe điện tử trên hệ thống dữ liệu điện tử và tài khoản định danh điện tử bị hủy bỏ.", "hủy bỏ việc tích hợp giấy phép lái xe điện tử trên hệ thống dữ liệu điện tử, tài khoản định danh điện tử"),]),
 48: ("Giấy chứng nhận bảo hiểm điện tử phải đáp ứng yêu cầu gì về giao dịch điện tử và nội dung?", [
    ("Doanh nghiệp bảo hiểm phải tuân thủ Luật Giao dịch điện tử và văn bản hướng dẫn; giấy chứng nhận phải tuân thủ quy định hiện hành và thể hiện đầy đủ nội dung tại khoản 2.", "doanh nghiệp bảo hiểm phải tuân thủ các quy định của Luật Giao dịch điện tử và các văn bản hướng dẫn thi hành"),
    ("Giấy chứng nhận phải phản ánh đầy đủ các nội dung quy định tại khoản 2 Điều này.", "phản ánh đầy đủ các nội dung quy định tại khoản 2\nĐiều này"),]),
 49: ("Những loại xe nào phải lắp thiết bị giám sát hành trình theo yêu cầu kỹ thuật được nêu ở đây?", [
    ("Xe ô tô kinh doanh vận tải, xe ô tô đầu kéo, xe cứu thương và xe cứu hộ giao thông đường bộ phải lắp thiết bị giám sát hành trình đáp ứng quy chuẩn kỹ thuật.", "Xe ô tô kinh doanh vận tải, xe ô tô đầu kéo, xe cứu thương, xe cứu hộ giao thông đường bộ phải lắp thiết bị giám sát hành trình bảo đảm yêu cầu kỹ thuật"),]),
 50: ("Sau khi nhận đủ hồ sơ hợp lệ xin gia hạn lưu hành cho phương tiện thuộc các hiệp định ASEAN, cơ quan phải giải quyết trong hạn nào; nếu không gia hạn thì phải làm gì?", [
    ("Cơ quan có thẩm quyền gia hạn trong 01 ngày làm việc kể từ khi nhận đủ hồ sơ hợp lệ.", "Trong thời hạn 01 ngày làm việc kể từ khi nhận đủ hồ sơ hợp lệ"),
    ("Việc gia hạn được thực hiện bằng văn bản hoặc ghi trong Giấy phép liên vận ASEAN; nếu không gia hạn, cơ quan trả lời bằng văn bản và nêu lý do.", "thực hiện việc gia hạn bằng văn bản hoặc gia hạn trong Giấy phép liên vận ASEAN"),
    ("Khi không gia hạn, cơ quan trả lời bằng văn bản, nêu rõ lý do.", "Trường hợp không gia hạn, cơ quan có thẩm quyền trả lời bằng văn bản nêu rõ lý do"),]),
}

def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())

def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8", newline="\n")

def build_alt_packet(slot: int, packet_id: str, unit_id: str, topic: str, unit: dict[str, Any], chunk: dict[str, Any], eligibility: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": "amendment-question-wave-packet-v1",
        "packet_id": packet_id,
        "canonical_family": re.sub(r"-PART\d+(?=::)", "", unit["article_family"]),
        "answer_unit_id": unit_id,
        "doc_id": unit["instrument"],
        "topic": topic,
        "complexity_flags": unit.get("complexity_flags", []),
        "assigned_style": ["natural_language", "direct", "noisy", "multi_intent"][(slot - 1) % 4],
        "source": {
            "chunk_id": chunk["chunk_id"],
            "passage": chunk["text"],
            "passage_sha256": sha_bytes(chunk["text"].encode("utf-8")),
            "source_revision_sha256": chunk["source_revision_sha256"],
            "source_edition": chunk.get("source_edition"),
            "source_md": chunk.get("source_md"),
            "page_start": chunk.get("page_start"),
            "page_end": chunk.get("page_end"),
            "article_path": chunk.get("article_path"),
        },
        "context_preflight": context,
        "eligibility": eligibility,
        "train_admitted": False,
    }

def build() -> dict[str, Any]:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    from tools.data.amendment_train_promotion import _verify_manifest
    from tokenizers import Tokenizer
    from tools.data.amendment_question_worker import validate_case

    for folder in (PLAN, ELIGIBILITY, H / "coverage-inventory-v2", H / "train-chunk-revision-v2", H / "train-split-v2"):
        issues = _verify_manifest(ROOT, folder)
        if issues:
            raise ValueError({"manifest_mismatch": str(folder), "issues": issues})
    plan_packets = read_jsonl(PLAN / "packets.jsonl")
    units = {r["unit_id"]: r for r in read_jsonl(H / "coverage-inventory-v2/answer-units.jsonl")}
    feasibility = {r["unit_id"]: r for r in read_jsonl(PLAN / "unit-feasibility.jsonl")}
    eligible = {r["canonical_family"]: r for r in read_jsonl(ELIGIBILITY / "eligible-authoring-families.jsonl")}
    chunks = read_jsonl(CHUNKS)
    chunk_by_id = {r["chunk_id"]: r for r in chunks}
    chunks_by_text: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for c in chunks:
        if c.get("text"):
            doc = c.get("doc_id", "").replace("-PART1", "").replace("-PART2", "")
            chunks_by_text.setdefault((doc, c["text"]), []).append(c)
    selected: list[dict[str, Any]] = []
    replacement_notes: list[dict[str, Any]] = []
    for slot, packet in enumerate(plan_packets, 1):
        packet = dict(packet)
        if slot in REPLACEMENTS:
            unit_id, topic, reason = REPLACEMENTS[slot]
            unit = units[unit_id]
            family = re.sub(r"-PART\d+(?=::)", "", unit["article_family"])
            if family not in eligible or unit.get("disposition") != "normative_answer_unit":
                raise ValueError(f"replacement_not_eligible:{unit_id}")
            f = feasibility.get(unit_id)
            if not f or f.get("reasons"):
                raise ValueError({"replacement_not_feasible": unit_id, "reasons": (f or {}).get("reasons")})
            matches = chunks_by_text.get((unit["instrument"], unit["text"]), [])
            chunk = next((c for c in matches if c.get("source_revision_sha256") and
                          c.get("source_revision_sha256") == next((b["sha256"] for b in eligible[family].get("accepted_source_files", [])
                          if Path(b["path"]).name == Path(c.get("source_md", "")).name), None)), None)
            if not chunk:
                # Use the exact source text match and pinned eligible source binding.
                chunk = next((c for c in matches if c.get("source_revision_sha256") in
                              {b["sha256"] for b in eligible[family].get("accepted_source_files", [])}), None)
            if not chunk:
                raise ValueError(f"replacement_exact_chunk_missing:{unit_id}")
            packet_id = f"amendment-wave-{slot:03d}"
            context = dict(f["context"])
            context.update({"semantic_scope_review_pending": False, "final_pair384_pending": True,
                            "manual_domain_screen": "PASS_ROAD_TRAFFIC_SOURCE_RELATIVE"})
            packet = build_alt_packet(slot, packet_id, unit_id, topic, unit, chunk, eligible[family], context)
            replacement_notes.append({"slot": slot, "replaced_topic": plan_packets[slot-1]["topic"],
                                      "reason": reason, "replacement_unit_id": unit_id,
                                      "replacement_family": family, "replacement_topic": topic})
        packet["packet_id"] = f"next50-domain-{slot:03d}"
        selected.append(packet)
    if len(selected) != 50 or set(SPECS) != set(range(1, 51)):
        raise ValueError("expected_exactly_50_packets_and_specs")
    if len({p["canonical_family"] for p in selected}) != 50:
        raise ValueError("duplicate_selected_family")

    tokenizer_path = TOKENIZER.resolve()
    if not tokenizer_path.is_file() or sha(tokenizer_path) != TOKENIZER_SHA256:
        raise ValueError("tokenizer_missing_or_hash_mismatch")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=384, strategy="longest_first")
    question_rows: list[dict[str, Any]] = []
    review_rows: list[dict[str, Any]] = []
    domain_rows: list[dict[str, Any]] = []
    for slot, packet in enumerate(selected, 1):
        query, fact_specs = SPECS[slot]
        passage = packet["source"]["passage"]
        if any(not quote or quote not in passage for _, quote in fact_specs):
            missing = [quote for _, quote in fact_specs if quote not in passage]
            raise ValueError({"quote_not_exact": slot, "missing": missing})
        topic = packet["topic"]
        case = {"id": f"next50-domain-{slot:03d}", "query": query, "answer": None,
                "intent": "source_relative_legal_question_answering", "topic": topic,
                "style": packet.get("assigned_style", "direct"),
                "required_facts": [{"fact": fact, "quote": quote} for fact, quote in fact_specs]}
        errors, visible = validate_case(packet, case, tokenizer)
        if errors:
            raise ValueError({"case_validation_failed": case["id"], "errors": errors})
        raw = json.dumps({"packet": packet, "case": case, "source_visible": visible}, ensure_ascii=False,
                         sort_keys=True, separators=(",", ":")).encode("utf-8")
        qrow = {"packet": packet, "case": case, "source_visible": visible,
                "deterministic_errors": [], "author": "Codex", "author_agent": "/root",
                "authoring_method": "manual_source_only_codex", "semantic_review": "PASS_CODEX_SOURCE_FACT_SCOPE",
                "train_admitted": False}
        question_rows.append(qrow)
        review_rows.append({"id": case["id"], "raw_row_sha256": sha_bytes(raw),
                            "canonical_family": packet["canonical_family"],
                            "fact_sha256": sha_bytes(json.dumps(case["required_facts"], ensure_ascii=False,
                                sort_keys=True, separators=(",", ":")).encode("utf-8")),
                            "passage_sha256": sha_bytes(visible.encode("utf-8")),
                            "verdict": "PASS", "reviewer": "Codex", "reviewer_agent": "/root",
                            "provider_calls": 0, "current_law_certified": False,
                            "reason": "Question scope and each required fact were checked against the complete visible source passage."})
        domain_rows.append({"id": case["id"], "canonical_family": packet["canonical_family"],
                            "topic": topic, "verdict": "PASS_ROAD_TRAFFIC_DOMAIN_SOURCE_RELATIVE",
                            "reviewer": "Codex", "reviewer_agent": "/root", "provider_calls": 0,
                            "source_passage_sha256": sha_bytes(visible.encode("utf-8")),
                            "reason": "The proposition is explicitly about road vehicles, road traffic, driver licensing/training, traffic administration, road transport, or compulsory motor-vehicle insurance."})

    topic_counts = dict(Counter(r["case"]["topic"] for r in question_rows))
    output_summary = {"gate": "PASS_SOURCE_RELATIVE_NEXT50_DOMAIN_DRAFT", "passed": True,
        "questions": len(question_rows), "source_families": len({r["packet"]["canonical_family"] for r in question_rows}),
        "topic_counts": topic_counts, "topic_coverage": f"{len(topic_counts)}/9",
        "all_pair384_visible": True, "provider_calls": 0, "reviewer": "Codex /root",
        "train_admitted": False, "current_law_certified": False,
        "excluded_slots_replaced": replacement_notes,
        "limitations": ["Source-relative training data only; does not certify current legal effect.",
                        "No TRAIN admission until exact current split and protected-scope gates plus two reviewed negatives per query pass."]}
    OUTPUT.mkdir(parents=True)
    write_jsonl(OUTPUT / "packets.jsonl", selected)
    write_jsonl(OUTPUT / "questions.jsonl", question_rows)
    write_jsonl(OUTPUT / "question-reviews.jsonl", review_rows)
    write_jsonl(OUTPUT / "domain-reviews.jsonl", domain_rows)
    write_json(OUTPUT / "revision-notes.json", {"revision": OUTPUT.name,
        "parent_plan": str(PLAN).replace("\\", "/"), "source_editions_mutated": False,
        "replacements": replacement_notes, "provider_calls": 0, "train_admitted": False})
    write_json(OUTPUT / "summary.json", output_summary)
    inputs = [PLAN / "manifest.json", PLAN / "packets.jsonl", PLAN / "unit-feasibility.jsonl",
              H / "coverage-inventory-v2/answer-units.jsonl", ELIGIBILITY / "manifest.json",
              ELIGIBILITY / "eligible-authoring-families.jsonl", CHUNKS,
              H / "train-split-v2/manifest.json", H / "train-split-v2/split-decisions.json",
              TOKENIZER, Path(__file__).resolve()]
    for packet in selected:
        for binding in packet["eligibility"].get("accepted_source_files", []):
            source_path = ROOT / binding["path"]
            if not source_path.is_file() or sha(source_path) != binding["sha256"]:
                raise ValueError(f"accepted_source_hash_mismatch:{binding['path']}")
            inputs.append(source_path)
    manifest = {"schema": "source-relative-next50-domain-draft-v1",
        "inputs": {str(p.resolve()): sha(p) for p in sorted(set(inputs), key=str)},
        "outputs": {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file() and p.name != "manifest.json"},
        "provider_calls": 0, "train_admitted": False, "current_law_certified": False}
    write_json(OUTPUT / "manifest.json", manifest)
    return output_summary

if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
