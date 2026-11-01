from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from tools.data.question_pool_train_v1_rebind import ROOT, sha256_bytes
from tools.data.question_pool_train_v1_split_v4 import verify_output as verify_split


SPLIT = ROOT / "reports/question-pool-train-v1-split-v4"
OUTPUT = ROOT / "reports/question-pool-train-v1-questions-v3"
PART_SIZE = 25
GROUPS = {
    ("ND-166-2024", 13, 4): (5, "Theo Nghị định 166, những trường hợp nào làm giấy chứng nhận kiểm định và tem kiểm định không có hiệu lực?", "inspection_certificate_invalidity", "inspection_procedure"),
    ("ND-166-2024", 13, 5): (5, "Giấy chứng nhận kiểm định và tem kiểm định hết hiệu lực trong những trường hợp nào?", "inspection_certificate_expiry", "inspection_procedure"),
    ("ND-166-2024", 13, 6): (3, "Màu phôi giấy chứng nhận và tem kiểm định được quy định ra sao theo từng loại phương tiện?", "inspection_form_colors", "classification"),
    ("ND-166-2024", 13, 7): (3, "Cơ sở đăng kiểm đề nghị cấp phôi giấy chứng nhận, tem kiểm định theo quy trình và thời hạn nào?", "inspection_form_request_process", "procedure"),
    ("ND-166-2024", 13, 8): (2, "Cơ sở đăng kiểm phải theo dõi và lưu phôi giấy chứng nhận, tem kiểm định bị hỏng như thế nào?", "damaged_inspection_forms_tracking", "procedure"),
    ("ND-166-2024", 13, 9): (2, "Việc kiểm tra và hủy giấy chứng nhận, tem kiểm định bị hỏng được thực hiện theo thời hạn, trình tự nào?", "damaged_inspection_forms_destruction", "procedure"),
    ("ND-166-2024", 3, 8): (2, "Dây chuyền kiểm định loại I và loại II được phân biệt theo khả năng tiếp nhận xe như thế nào?", "inspection_line_vehicle_limits", "classification"),
    ("LAW-DUONGBO-2024", 4, 1): (3, "Luật Đường bộ định hướng phát triển kết cấu hạ tầng đường bộ theo những mục tiêu, ưu tiên nào?", "road_infrastructure_development_policy", "policy"),
    ("LAW-TTATGTDB-2024", 79, 1): (2, "Khi phát hiện nguy cơ mất an toàn hoặc bất hợp lý về tổ chức giao thông tại công trình đường bộ, Cảnh sát giao thông phải xử lý ra sao?", "road_infrastructure_risk_response_police", "responsibility"),
    ("LAW-TTATGTDB-2024", 79, 2): (2, "Cơ quan quản lý đường bộ phải tiếp nhận, khắc phục nguy cơ mất an toàn và phản hồi kiến nghị như thế nào?", "road_infrastructure_risk_response_manager", "responsibility"),
    ("ND-166-2024", 24, 3): (2, "Sở Giao thông vận tải kiểm tra điều kiện hoạt động của hai loại cơ sở đăng kiểm theo những yêu cầu nào?", "inspection_facility_condition_checks", "responsibility"),
}
GROUP_POINTS = {
    ("ND-166-2024", 13, 4): {"diem_a", "diem_b", "diem_c", "diem_d", "diem_dd"},
    ("ND-166-2024", 13, 5): {"diem_a", "diem_b", "diem_c", "diem_d", "diem_dd"},
    ("ND-166-2024", 13, 6): {"diem_a", "diem_b", "diem_c"},
    ("ND-166-2024", 13, 7): {"diem_a", "diem_b", "diem_c"},
    ("ND-166-2024", 13, 8): {"diem_a", "diem_b"},
    ("ND-166-2024", 13, 9): {"diem_a", "diem_b"},
    ("ND-166-2024", 3, 8): {"diem_a", "diem_b"},
    ("LAW-DUONGBO-2024", 4, 1): {"diem_a", "diem_b", "diem_c"},
    ("LAW-TTATGTDB-2024", 79, 1): {"diem_a", "diem_b"},
    ("LAW-TTATGTDB-2024", 79, 2): {"diem_a", "diem_b"},
    ("ND-166-2024", 24, 3): {"diem_a", "diem_b"},
}

# Hand-authored, source-scoped questions for the admitted clauses. These prompts
# ask for the legal rule without copying the answer text into the query.
SINGLE_QUESTIONS = {
    ("ND-166-2024", 3, 1, None): ("Đơn vị nào được coi là cơ sở đăng kiểm và cơ sở này có thể gồm những loại hình nào?", "inspection_facility_definition", "definition"),
    ("ND-166-2024", 3, 2, None): ("Tổ chức nào được gọi là cơ sở đăng kiểm xe cơ giới?", "motor_vehicle_inspection_facility_definition", "definition"),
    ("ND-166-2024", 3, 3, None): ("Tổ chức cần đáp ứng điều kiện gì để được gọi là cơ sở kiểm định khí thải?", "emissions_inspection_facility_definition", "definition"),
    ("ND-166-2024", 3, 4, None): ("Kiểm định xe cơ giới và xe máy chuyên dùng gồm những nội dung đánh giá nào, và loại xe nào không thuộc phạm vi đó?", "vehicle_inspection_definition", "definition"),
    ("ND-166-2024", 3, 5, None): ("Kiểm định khí thải xe mô tô, xe gắn máy đánh giá nội dung gì và thời điểm áp dụng căn cứ vào đâu?", "emissions_inspection_definition", "definition"),
    ("ND-166-2024", 3, 6, None): ("Ai được xem là đăng kiểm viên và được giao thực hiện những công việc gì?", "inspector_definition", "definition"),
    ("ND-166-2024", 3, 7, None): ("Nhân viên nghiệp vụ tại cơ sở đăng kiểm thực hiện những công việc nào?", "inspection_staff_definition", "definition"),
    ("ND-166-2024", 3, 9, None): ("Xưởng kiểm định được bố trí những khu vực hoặc thiết bị nào tùy theo loại cơ sở?", "inspection_workshop_definition", "definition"),
    ("ND-166-2024", 3, 10, None): ("Giấy chứng nhận kiểm định xác nhận những tiêu chuẩn nào và gồm những loại giấy chứng nhận nào?", "inspection_certificate_definition", "definition"),
    ("ND-166-2024", 3, 11, None): ("Tem kiểm định thể hiện điều gì về xe cơ giới hoặc xe máy chuyên dùng?", "inspection_sticker_definition", "definition"),
    ("ND-166-2024", 11, 1, None): ("Cơ sở đăng kiểm phải kiểm định và cấp giấy chứng nhận cho những loại phương tiện nào?", "inspection_facility_inspection_duty", "responsibility"),
    ("ND-166-2024", 11, 2, None): ("Cơ sở đăng kiểm phân công đăng kiểm viên theo căn cứ nào và phải ghi nhận việc phân công ra sao?", "inspector_assignment", "procedure"),
    ("ND-166-2024", 11, 3, None): ("Thiết bị đo dùng trong kiểm định phải đáp ứng và được kiểm định, hiệu chuẩn theo yêu cầu nào?", "inspection_measuring_equipment", "requirement"),
    ("ND-166-2024", 11, 4, None): ("Phương tiện đo được bố trí ở đâu, và thiết bị kiểm định khí thải lưu động có thể lắp đặt như thế nào?", "measuring_equipment_placement", "procedure"),
    ("ND-166-2024", 11, 5, None): ("Việc kiểm định bên ngoài cơ sở đăng kiểm thực hiện theo quy định của cơ quan nào?", "offsite_inspection_authority", "authority"),
    ("ND-166-2024", 11, 6, None): ("Khi phương tiện đo hư hỏng hoặc thay đổi, cơ sở đăng kiểm phải xử lý và thông báo cho cơ quan nào?", "measuring_equipment_incident", "condition"),
    ("ND-166-2024", 11, 7, None): ("Khi thay đổi lãnh đạo, đăng kiểm viên hoặc nhân viên nghiệp vụ, cơ sở đăng kiểm phải thông báo cho ai?", "inspection_staff_change", "condition"),
    ("ND-166-2024", 11, 8, None): ("Trong trường hợp nào cơ sở đăng kiểm phải thu hồi giấy chứng nhận và tem kiểm định đã cấp?", "incorrect_inspection_document_recall", "condition"),
    ("ND-166-2024", 11, 9, None): ("Cơ sở đăng kiểm có được kiểm định phương tiện đang thuộc diện cảnh báo tại Điều 12 không?", "warning_vehicle_inspection_restriction", "cross_reference"),
    ("ND-166-2024", 11, 10, None): ("Khi bị tạm đình chỉ hoặc thu hồi giấy chứng nhận hoạt động, cơ sở đăng kiểm phải dừng hoạt động nào và nộp lại giấy tờ gì?", "inspection_facility_suspension", "condition"),
    ("ND-166-2024", 11, 11, None): ("Ngoài kiểm định, cơ sở đăng kiểm được thực hiện những dịch vụ kỹ thuật nào?", "inspection_facility_technical_services", "scope"),
    ("ND-166-2024", 11, 12, None): ("Cơ sở đăng kiểm phải tổ chức các hoạt động tập huấn, thực tập và đánh giá theo yêu cầu nào?", "inspection_facility_training", "responsibility"),
    ("ND-166-2024", 11, 13, None): ("Khi tạm ngừng hoặc tạm đình chỉ kiểm định, cơ sở đăng kiểm phải duy trì bộ phận nào? Có ngoại lệ gì?", "inspection_facility_pause", "exception"),
    ("ND-166-2024", 11, 14, None): ("Cơ sở đăng kiểm có bao lâu để xây dựng, áp dụng và duy trì hệ thống quản lý chất lượng ISO 9001 sau khi được cấp giấy lần đầu?", "inspection_facility_iso_deadline", "deadline"),
    ("ND-166-2024", 13, 1, None): ("Giấy chứng nhận kiểm định xe cơ giới và xe máy chuyên dùng gồm những phần nào?", "inspection_certificate_parts", "classification"),
    ("ND-166-2024", 13, 2, None): ("Xe tham gia giao thông được cấp giấy chứng nhận kiểm định và tem kiểm định theo cách nào?", "inspection_document_issuance", "procedure"),
    ("ND-166-2024", 13, 3, None): ("Những trường hợp nào xe chỉ được cấp giấy chứng nhận kiểm định mà không cấp tem?", "inspection_certificate_only_cases", "exception"),
    ("ND-166-2024", 22, 1, None): ("Cục Đăng kiểm Việt Nam kiểm tra và xử lý những hoạt động vi phạm nào trên phạm vi cả nước?", "registry_department_inspection", "responsibility"),
    ("ND-166-2024", 22, 2, None): ("Cục Đăng kiểm Việt Nam quản lý phần mềm, chia sẻ dữ liệu và xử lý cảnh báo kiểm định như thế nào?", "registry_department_software_data", "responsibility"),
    ("ND-166-2024", 22, 3, None): ("Tổ chức đang đề nghị cấp mới giấy chứng nhận cho cơ sở đăng kiểm được cấp quyền gì đối với phần mềm?", "inspection_software_trial_access", "procedure"),
    ("ND-166-2024", 22, 4, None): ("Cục Đăng kiểm Việt Nam phải tổ chức những hoạt động hướng dẫn, đào tạo nghiệp vụ nào?", "registry_department_training", "responsibility"),
    ("ND-166-2024", 22, 5, None): ("Cục Đăng kiểm Việt Nam thống nhất quản lý, phát hành và cấp phôi giấy chứng nhận, tem kiểm định ra sao?", "inspection_form_issuance_authority", "responsibility"),
    ("ND-166-2024", 22, 6, None): ("Cục Đăng kiểm Việt Nam phải công bố những danh sách nào trên trang thông tin điện tử?", "registry_department_public_lists", "publication"),
    ("ND-166-2024", 22, 7, None): ("Hằng năm, Cục Đăng kiểm Việt Nam tổng hợp những dữ liệu nào và thông báo cho cơ quan nào?", "registry_department_annual_reporting", "deadline"),
    ("ND-166-2024", 22, 8, None): ("Khi Sở Giao thông vận tải đề nghị, Cục Đăng kiểm Việt Nam tham gia kiểm tra, đánh giá nội dung nào?", "registry_department_assessment_support", "condition"),
    ("ND-166-2024", 22, 9, None): ("Hồ sơ cấp giấy chứng nhận do Cục Đăng kiểm Việt Nam đánh giá được bàn giao cho cơ quan nào?", "registry_department_file_handoff", "procedure"),
    ("ND-166-2024", 22, 10, None): ("Ai chỉ định tổ chức đánh giá sự phù hợp của cơ sở đăng kiểm và nơi nào phải công bố thông tin đó?", "conformity_assessment_designation", "responsibility"),
    ("ND-166-2024", 24, 1, None): ("Sở Giao thông vận tải quản lý, thanh tra và xử lý những hoạt động kiểm định nào tại địa phương?", "transport_department_local_oversight", "responsibility"),
    ("ND-166-2024", 24, 2, None): ("Sở Giao thông vận tải có thẩm quyền cấp mới, cấp lại, tạm đình chỉ và thu hồi những giấy chứng nhận nào?", "transport_department_certificate_authority", "authority"),
    ("ND-166-2024", 24, 4, None): ("Sở Giao thông vận tải kiểm tra việc quản lý phôi và giấy, tem kiểm định bị hỏng theo những quy định nào?", "transport_department_form_audit", "responsibility"),
    ("ND-166-2024", 24, 5, None): ("Khi nhận hồ sơ đề nghị cấp mới hoặc cấp lại giấy chứng nhận, Sở Giao thông vận tải có thể đề nghị Cục Đăng kiểm hỗ trợ việc gì?", "transport_department_assessment_request", "condition"),
    ("ND-166-2024", 24, 6, None): ("Sở Giao thông vận tải cần phổ biến những quy định nào cho tổ chức, cá nhân tại địa phương?", "transport_department_communication", "responsibility"),
    ("ND-166-2024", 24, 7, None): ("Sở Giao thông vận tải thực hiện đăng và gỡ cảnh báo đối với trường hợp nào?", "transport_department_warning_management", "cross_reference"),
    ("ND-166-2024", 24, 8, None): ("Sở Giao thông vận tải phải công bố những danh sách nào thuộc phạm vi quản lý của mình?", "transport_department_public_lists", "publication"),
    ("ND-166-2024", 24, 9, None): ("Sở Giao thông vận tải phải cử người tham gia hoạt động bồi dưỡng nghiệp vụ nào?", "transport_department_training", "responsibility"),
    ("ND-166-2024", 24, 10, None): ("Sở Giao thông vận tải gửi báo cáo kết quả kiểm tra cho Cục Đăng kiểm vào thời điểm nào và theo biểu mẫu nào?", "transport_department_quarterly_report", "deadline"),
    ("ND-166-2024", 26, 1, None): ("Cơ sở đăng kiểm phải xây dựng những quy trình, hướng dẫn nội bộ nào để thực hiện kiểm tra?", "inspection_facility_internal_procedures", "responsibility"),
    ("ND-166-2024", 26, 2, None): ("Cơ sở đăng kiểm phải quản lý, giám sát nội bộ ra sao và chịu trách nhiệm gì khi xảy ra vi phạm?", "inspection_facility_internal_supervision", "responsibility"),
    ("ND-166-2024", 26, 3, None): ("Cơ sở đăng kiểm xử lý phôi, giấy chứng nhận và tem kiểm định thế nào khi xe kiểm định không đạt?", "inspection_facility_failed_vehicle_documents", "procedure"),
    ("ND-166-2024", 26, 4, None): ("Cơ sở đăng kiểm phối hợp với cơ quan nhà nước trong việc thử nghiệm công nghệ, thiết bị kiểm định mới như thế nào?", "inspection_facility_new_technology", "responsibility"),
    ("ND-166-2024", 26, 5, None): ("Cơ sở đăng kiểm phải rà soát và gửi danh sách xe hết niên hạn vào thời điểm nào, cho những cơ quan nào?", "inspection_facility_end_of_life_report", "deadline"),
    ("ND-166-2024", 26, 6, None): ("Khi bị thu hồi giấy chứng nhận hoạt động, cơ sở đăng kiểm phải bàn giao những hồ sơ và phôi chưa dùng cho ai?", "inspection_facility_file_handoff", "condition"),
    ("ND-166-2024", 26, 7, None): ("Cơ sở đăng kiểm phải sử dụng phần mềm do Cục Đăng kiểm cung cấp theo những yêu cầu an toàn nào?", "inspection_facility_software_security", "security"),
    ("ND-166-2024", 26, 8, None): ("Khi giấy chứng nhận hoặc tem kiểm định không có hiệu lực, cơ sở đăng kiểm phải gửi thông báo cho ai và cập nhật ở đâu?", "inspection_document_recall_notice", "condition"),
    ("ND-166-2024", 26, 9, None): ("Cơ sở đăng kiểm thu các khoản dịch vụ, phí, lệ phí và thực hiện nghĩa vụ ngân sách nào?", "inspection_facility_fees", "responsibility"),
    ("ND-166-2024", 26, 10, None): ("Cơ sở đăng kiểm sử dụng kết quả đánh giá sự phù hợp để thực hiện thủ tục nào?", "inspection_facility_renewal_assessment", "procedure"),
    ("ND-166-2024", 26, 11, None): ("Cơ sở đăng kiểm thực hiện đăng, gỡ cảnh báo đối với phương tiện nào?", "inspection_facility_warning_management", "cross_reference"),
    ("ND-166-2024", 27, 1, None): ("Cơ sở đăng kiểm đã được cấp giấy nhưng chưa đáp ứng điều kiện mới được tiếp tục hoạt động đến ngày nào?", "transition_existing_inspection_facility", "transition"),
    ("ND-166-2024", 27, 2, None): ("Cơ sở đăng kiểm đã được cấp giấy nhưng chưa đánh giá phù hợp phải hoàn tất đánh giá trước ngày nào?", "transition_conformity_assessment_deadline", "transition"),
    ("ND-166-2024", 27, 3, None): ("Chứng chỉ đăng kiểm viên cấp trước khi Nghị định có hiệu lực được tính tương đương với hạng nào?", "transition_inspector_grade", "transition"),
    ("ND-166-2024", 27, 4, None): ("Niên hạn sử dụng đã xác định cho phương tiện trước ngày Nghị định có hiệu lực được tiếp tục áp dụng thế nào?", "transition_vehicle_lifespan", "transition"),
    ("ND-166-2024", 27, 5, None): ("Hồ sơ cấp giấy chứng nhận đã nộp trước ngày Nghị định có hiệu lực được giải quyết theo văn bản nào?", "transition_pending_applications", "transition"),
    ("ND-166-2024", 27, 6, None): ("Các phôi giấy chứng nhận và tem kiểm định theo mẫu của những thông tư cũ được tiếp tục sử dụng đến khi nào?", "transition_legacy_inspection_forms", "transition"),
    ("TT-11-2024-BGTVT", 4, 1, None): ("Giá lập hồ sơ cho xe được miễn kiểm định lần đầu và giá in lại giấy chứng nhận, tem kiểm định là bao nhiêu; các mức giá đã gồm khoản nào và chưa gồm thuế gì?", "inspection_service_price", "price"),
    ("TT-11-2024-BGTVT", 4, 2, None): ("Đơn vị đăng kiểm phải sử dụng hóa đơn theo những văn bản nào khi cung ứng dịch vụ?", "inspection_service_invoice", "requirement"),
    ("TT-11-2024-BGTVT", 4, 3, None): ("Đơn vị đăng kiểm phải công khai, niêm yết giá và thực hiện nghĩa vụ thuế như thế nào?", "inspection_service_price_publication", "responsibility"),
    ("TT-11-2024-BGTVT", 4, 4, None): ("Người sử dụng dịch vụ lập hồ sơ miễn kiểm định lần đầu hoặc in lại giấy, tem phải thanh toán cho ai và theo mức nào?", "inspection_service_payment", "price"),
    ("LAW-DUONGBO-2024", 4, 2, None): ("Luật Đường bộ định hướng phát triển loại hình vận tải và giao thông thông minh như thế nào?", "road_transport_policy", "policy"),
    ("LAW-DUONGBO-2024", 4, 3, None): ("Luật Đường bộ khuyến khích những hoạt động đầu tư, nghiên cứu và đào tạo nào?", "road_investment_research_policy", "policy"),
    ("LAW-TTATGTDB-2024", 74, 1, None): ("Chỉ huy giao thông đường bộ được thực hiện thông qua những chủ thể hoặc phương tiện nào?", "traffic_command_definition", "definition"),
    ("LAW-TTATGTDB-2024", 74, 2, None): ("Những hoạt động nào được xem là điều khiển giao thông đường bộ?", "traffic_control_definition", "definition"),
    ("LAW-TTATGTDB-2024", 74, 3, None): ("Cơ quan nào quy định chi tiết về chỉ huy, điều khiển giao thông đường bộ?", "traffic_command_detail_authority", "authority"),
    ("LAW-TTATGTDB-2024", 76, 1, None): ("Những sự việc nào được xếp là tình huống đột xuất gây mất trật tự, an toàn giao thông trên đường bộ?", "unexpected_traffic_incidents", "classification"),
    ("LAW-TTATGTDB-2024", 76, 2, None): ("Người phát hiện sự cố giao thông phải báo cho ai và cảnh báo an toàn trong trường hợp nào?", "unexpected_traffic_incident_reporting", "procedure"),
    ("LAW-TTATGTDB-2024", 76, 3, "diem_a"): ("Khi có tình huống đột xuất, cơ quan Công an và cơ quan quản lý đường bộ phải làm gì tại hiện trường?", "unexpected_incident_dispatch", "responsibility"),
    ("LAW-TTATGTDB-2024", 76, 3, "diem_c"): ("Ai phải khắc phục hư hỏng hạ tầng gây mất an toàn giao thông và trong thời điểm nào?", "unexpected_incident_infrastructure_repair", "responsibility"),
    ("LAW-TTATGTDB-2024", 76, 3, "diem_d"): ("Khi tình huống vượt quá thẩm quyền hoặc khả năng xử lý, cơ quan phát hiện phải làm gì?", "unexpected_incident_escalation", "condition"),
    ("LAW-TTATGTDB-2024", 81, 1, None): ("Người phát hiện tai nạn giao thông phải báo tin cho những cơ quan hoặc đơn vị nào?", "traffic_accident_reporting", "procedure"),
    ("LAW-TTATGTDB-2024", 81, 3, None): ("Cơ sở khám chữa bệnh cấp cứu nạn nhân tai nạn giao thông phải báo tin và xét nghiệm những gì?", "traffic_accident_medical_duties", "responsibility"),
    ("LAW-TTATGTDB-2024", 81, 4, None): ("Ủy ban nhân dân nơi gần nhất phải làm gì khi nhận tin báo tai nạn giao thông?", "traffic_accident_commune_duties", "responsibility"),
    ("LAW-TTATGTDB-2024", 81, 5, None): ("Doanh nghiệp bảo hiểm phải cử người đến hiện trường tai nạn để phối hợp ra sao?", "traffic_accident_insurer_duties", "responsibility"),
    ("LAW-TTATGTDB-2024", 81, 6, None): ("Cơ quan nào quy định chi tiết việc báo tin về tai nạn giao thông đường bộ?", "traffic_accident_detail_authority", "authority"),
}

DEFINITION_HEADING = "Giải thích từ ngữ"
VERB_PREFIXES = (
    "Tổ chức", "Xây dựng", "Cấp", "Thực hiện", "Phối hợp", "Duy trì", "Bảo đảm",
    "Bố trí", "Thu hồi", "Thông báo", "Quản lý", "Bàn giao", "Cử", "Đề nghị",
    "Triển khai", "Biên soạn", "Thống nhất", "Định kỳ", "Công bố", "Ngừng",
    "Được thực hiện", "Ưu tiên", "Phát triển", "Khuyến khích", "Tập trung",
)


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _doc_alias(doc_id: str) -> str:
    return re.sub(r"-(?:P1|P2)$", "", doc_id)


def _locator(unit: dict) -> tuple[str, int | None, int | None, str | None]:
    parts = str(unit.get("chunk_id", "")).split("::")
    doc_id = _doc_alias(str(unit.get("doc_id", "")))
    article = int(parts[1].split("_")[-1]) if len(parts) > 1 and parts[1].startswith("dieu_") else None
    clause = int(parts[2].split("_")[-1]) if len(parts) > 2 and parts[2].startswith("khoan_") else None
    point = parts[3] if len(parts) > 4 and parts[3].startswith("diem_") else None
    return doc_id, article, clause, point


def _strip_item_prefix(text: str) -> str:
    text = re.sub(r"^\s*\d+\.\s*", "", text.strip())
    text = re.sub(r"^đ\)\s*", "điểm đ: ", text, flags=re.IGNORECASE)
    text = re.sub(r"^[a-zđ]\)\s*", "", text, flags=re.IGNORECASE)
    return " ".join(text.split())


def _actor_and_focus(unit: dict) -> tuple[str, str]:
    heading = (unit.get("heading_chain") or [""])[-1]
    text = _strip_item_prefix(unit.get("text", ""))
    actor = "cơ quan có trách nhiệm"
    match = re.search(r"Trách nhiệm của (.+?)(?:\s*$|\s+trong việc)", heading, re.IGNORECASE)
    if match:
        actor = match.group(1).strip()
    elif "Điều 79." in heading:
        actor = "chủ thể được nêu trong quy định về công trình đường bộ"
    elif "Điều 81." in heading:
        actor = "chủ thể tiếp nhận hoặc xử lý tin báo tai nạn"
    elif "Điều 76." in heading:
        actor = "cơ quan, tổ chức hoặc cá nhân phát hiện tình huống"
    elif "Điều 74." in heading:
        actor = "hoạt động chỉ huy, điều khiển giao thông"
    focus = text
    for verb in VERB_PREFIXES:
        if focus.startswith(verb + " "):
            focus = focus[len(verb):].strip()
            break
    focus = re.split(r"[;.]\s|\s+theo quy định", focus, maxsplit=1, flags=re.IGNORECASE)[0].strip(" ,:;.")
    if len(focus) > 92:
        focus = focus[:89].rsplit(" ", 1)[0] + "…"
    return actor, focus


def question_for_unit(unit: dict) -> tuple[str, str, str] | None:
    doc_id, article, clause, point = _locator(unit)
    group = GROUPS.get((doc_id, article, clause))
    if group:
        _, query, intent, style = group
        return query, intent, style
    return SINGLE_QUESTIONS.get((doc_id, article, clause, point))


def _normalize_query(query: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", query.casefold(), flags=re.UNICODE).split())


def topic_for_intent(intent: str) -> str:
    if intent.startswith(("traffic_command", "traffic_control")):
        return "traffic_control"
    if intent.startswith("unexpected_"):
        return "road_incident_response"
    if intent.startswith("road_infrastructure_"):
        return "road_infrastructure_safety"
    if intent.startswith("traffic_accident_"):
        return "traffic_accident_response"
    if intent.startswith("inspection_service_"):
        return "vehicle_inspection_fees"
    if intent.startswith(("transition_", "inspection_facility_iso", "inspection_facility_pause")):
        return "inspection_transition_and_requirements"
    if intent.startswith(("inspection_certificate", "inspection_document", "inspection_form", "damaged_inspection")):
        return "inspection_certificates_and_forms"
    if intent.endswith("_definition") or intent.startswith(("definition_", "inspector_", "emissions_inspection_facility_", "motor_vehicle_inspection_facility_")):
        return "vehicle_inspection_terminology"
    if intent.startswith(("registry_department_", "transport_department_", "conformity_assessment_")):
        return "inspection_regulatory_oversight"
    if intent.startswith(("inspection_facility_", "warning_vehicle_")):
        return "inspection_facility_operations"
    if intent.startswith("road_"):
        return "road_infrastructure_policy"
    if intent.startswith("vehicle_inspection_"):
        return "vehicle_inspection_rules"
    return "road_traffic_law_other"


def validate_question(
    row: dict,
    *,
    seen_queries: set[str] | None = None,
    seen_intents: set[str] | None = None,
) -> list[str]:
    errors = []
    query = row.get("query")
    if not isinstance(query, str) or len(query.strip()) < 25:
        errors.append("query_too_short_or_missing_subject")
    if not isinstance(query, str) or not query.rstrip().endswith("?"):
        errors.append("query_missing_interrogative_form")
    if isinstance(query, str) and seen_queries is not None and _normalize_query(query) in seen_queries:
        errors.append("duplicate_normalized_query")
    intent = row.get("intent")
    if isinstance(intent, str) and seen_intents is not None and intent in seen_intents:
        errors.append("duplicate_canonical_intent")
    facts = row.get("required_facts")
    candidates = row.get("candidates")
    if not isinstance(facts, list) or not facts:
        errors.append("required_facts_missing")
        facts = []
    if not isinstance(candidates, list) or not candidates:
        errors.append("positive_candidates_missing")
        candidates = []
    by_chunk = {c.get("chunk_id"): c for c in candidates if isinstance(c, dict)}
    for fact in facts:
        if not isinstance(fact, dict) or not isinstance(fact.get("quote"), str) or not fact.get("quote"):
            errors.append("required_fact_quote_missing")
            continue
        if fact.get("fact") != fact.get("quote"):
            errors.append("fact_claim_not_verbatim_source_quote")
        supported = fact.get("supported_by")
        if not isinstance(supported, list) or not supported:
            errors.append("required_fact_support_missing")
        for chunk_id in supported or []:
            candidate = by_chunk.get(chunk_id)
            if not candidate or candidate.get("label") != "positive":
                errors.append("required_fact_positive_missing")
            elif fact["quote"] not in candidate.get("passage", ""):
                errors.append("fact_quote_not_exact_substring")
    for candidate in candidates:
        if candidate.get("label") != "positive" or not candidate.get("chunk_id"):
            errors.append("candidate_not_exact_positive")
        if candidate.get("source_review_state") != "verified" or candidate.get("train_admitted") is not True:
            errors.append("candidate_source_not_admitted")
    if row.get("style") == "cross_reference" and isinstance(query, str):
        if re.search(r"những trường hợp nào|các trường hợp nào", query, re.IGNORECASE) and any(
            re.search(r"(?:điểm|khoản)\s+[^.;]+Điều\s+\d+", fact.get("quote", ""), re.IGNORECASE)
            for fact in facts if isinstance(fact, dict)
        ):
            errors.append("cross_reference_not_resolved_for_enumeration")
    if row.get("provider_calls") != 0 or row.get("reviewer") != "Codex /root":
        errors.append("review_provenance_mismatch")
    return sorted(set(errors))


def build_questions(units: list[dict]) -> tuple[list[dict], dict]:
    eligible_units = [
        unit for unit in units
        if unit.get("source_review_state") == "verified" and unit.get("train_admitted") is True
    ]
    rejected_source_count = len(units) - len(eligible_units)
    units = eligible_units
    grouped: dict[tuple[str, int, int], list[dict]] = {}
    singles: list[dict] = []
    for unit in units:
        doc_id, article, clause, _ = _locator(unit)
        key = (doc_id, article or -1, clause or -1)
        if key in GROUPS:
            grouped.setdefault(key, []).append(unit)
        else:
            singles.append(unit)

    author_specs: list[tuple[list[dict], str, str, str]] = []
    grouped_source_ids: set[str] = set()
    grouped_ok = 0
    for key, (expected_count, query, intent, style) in GROUPS.items():
        rows = grouped.get(key, [])
        if rows:
            points = sorted((_locator(row)[3] or "", row) for row in rows)
            point_labels = {point for point, _ in points}
            if len(rows) != expected_count or point_labels != GROUP_POINTS[key]:
                raise ValueError(f"incomplete_or_changed_enumeration:{key}:count={len(rows)}:points={sorted(point_labels)}")
            families = {row.get("canonical_family") for row in rows}
            source_groups = {row.get("source_group_id") for row in rows}
            if len(families) != 1 or len(source_groups) != 1:
                raise ValueError(f"enumeration_crosses_source_group:{key}")
            author_specs.append(([row for _, row in points], query, intent, style))
            grouped_source_ids.update(row["source_unit_id"] for row in rows)
            grouped_ok += 1

    for unit in singles:
        generated = question_for_unit(unit)
        if generated is None:
            continue
        query, intent, style = generated
        author_specs.append(([unit], query, intent, style))

    author_specs.sort(key=lambda spec: min(row["source_unit_id"] for row in spec[0]))
    questions = []
    seen: set[str] = set()
    seen_intents: set[str] = set()
    rejected = Counter()
    for index, (source_rows, query, intent, style) in enumerate(author_specs, 1):
        facts = []
        candidates = []
        for unit in source_rows:
            quote = unit["text"]
            facts.append({
                "fact": quote,
                "quote": quote,
                "supported_by": [unit["chunk_id"]],
                "source_unit_ids": [unit["source_unit_id"]],
            })
            candidates.append({
                "chunk_id": unit["chunk_id"],
                "label": "positive",
                "passage": unit["text"],
                "source_unit_id": unit["source_unit_id"],
                "source_group_id": unit["source_group_id"],
                "canonical_family": unit["canonical_family"],
                "doc_id": unit["doc_id"],
                "official_symbol": unit["official_symbol"],
                "page_start": unit["page_start"],
                "page_end": unit["page_end"],
                "source_md": unit["source_md"],
                "source_content_hash": unit["source_content_hash"],
                "train_admitted": True,
                "source_review_state": "verified",
            })
        row = {
            "schema": "question-pool-train-v1-question-v1",
            "id": f"train_v1_{index:04d}",
            "query": query,
            "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
            "intent": intent,
            "topic": topic_for_intent(intent),
            "style": style,
            "source_group_ids": sorted({unit["source_group_id"] for unit in source_rows}),
            "canonical_families": sorted({unit["canonical_family"] for unit in source_rows}),
            "required_facts": facts,
            "candidates": candidates,
            "answer": " ".join(fact["quote"] for fact in facts),
            "source_scope": "exact admitted source text; current legal validity not certified",
            "dataset_status": "question_authored; negative mining, tokenizer visibility and train dataset gates pending",
            "reviewer": "Codex /root",
            "review_provenance": "Codex authored and checked against hash-pinned admitted source unit; exact quote-substring gate",
            "provider_calls": 0,
            "train_admitted": False,
        }
        errors = validate_question(row, seen_queries=seen, seen_intents=seen_intents)
        if errors:
            rejected.update(errors)
            row["authoring_verdict"] = "rejected"
            row["issues"] = errors
        else:
            seen.add(_normalize_query(query))
            seen_intents.add(intent)
            row["authoring_verdict"] = "pass_source_grounded_question"
            row["issues"] = []
            questions.append(row)

    audit = {
        "schema": "question-pool-train-v1-author-audit-v1",
        "admitted_source_unit_count": len(units),
        "rejected_source_count": rejected_source_count,
        "unmapped_source_unit_count": len(units) - len(grouped_source_ids) - sum(len(spec[0]) for spec in author_specs if len(spec[0]) == 1),
        "grouped_complete_enumerations": grouped_ok,
        "grouped_source_unit_count": len(grouped_source_ids),
        "raw_question_count": len(author_specs),
        "deduplicated_question_count": len(questions),
        "rejected_question_count": sum(rejected.values()) and (len(author_specs) - len(questions)) or 0,
        "rejection_issue_counts": dict(sorted(rejected.items())),
        "question_source_unit_coverage": len({source for row in questions for fact in row["required_facts"] for source in fact["source_unit_ids"]}),
        "provider_calls": 0,
        "reviewer": "Codex /root",
    }
    return questions, audit


def run(output: Path = OUTPUT) -> dict:
    if output.exists():
        raise FileExistsError(f"new immutable authoring revision required:{output}")
    split_verify = verify_split(SPLIT)
    if split_verify.get("gate") != "PASS_SPLIT_VERIFY" or split_verify.get("admission_gate") != "PASS_SPLIT_ADMISSION":
        raise ValueError(f"task2_split_not_admitted:{split_verify}")
    split_manifest = json.loads((SPLIT / "manifest.json").read_text(encoding="utf-8"))
    units_path = SPLIT / "admitted-source-units.jsonl"
    units = _jsonl(units_path)
    if len(units) != split_verify.get("admitted_source_unit_count"):
        raise ValueError("admitted_source_unit_count_mismatch")
    questions, audit = build_questions(units)
    if audit["question_source_unit_coverage"] != len(units):
        raise ValueError("source_unit_question_coverage_incomplete")
    output.mkdir(parents=True, exist_ok=False)
    all_jsonl = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in questions)
    (output / "questions.jsonl").write_text(all_jsonl, encoding="utf-8")
    parts = []
    for start in range(0, len(questions), PART_SIZE):
        rows = questions[start:start + PART_SIZE]
        name = f"part-{len(parts) + 1:02d}.jsonl"
        (output / name).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        parts.append({"name": name, "question_count": len(rows), "first_id": rows[0]["id"], "last_id": rows[-1]["id"], "sha256": sha256_bytes((output / name).read_bytes())})
    summary = {
        **audit,
        "gate": "PASS_QUESTION_POOL" if questions and audit["question_source_unit_coverage"] == len(units) else "STOP_NOT_MET_QUESTION_COVERAGE",
        "parts": parts,
        "positive_count": sum(len(row["candidates"]) for row in questions),
        "semantic_topic_counts": dict(sorted(Counter(row["topic"] for row in questions).items())),
        "all_questions_have_exact_source_quote": all(not validate_question(row) for row in questions),
        "questions_are_not_train_pairs": True,
        "negative_mining_done": False,
        "tokenizer_384_visibility_done": False,
        "legal_validity_certified": False,
        "next_action": "Mine and adjudicate positives/partials/negatives per query; keep all 5 source components in TRAIN only and obtain independent source groups for validation/test before training.",
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = {
        "reports/question-pool-train-v1-split-v4/manifest.json": sha256_bytes((SPLIT / "manifest.json").read_bytes()),
        "reports/question-pool-train-v1-split-v4/admitted-source-units.jsonl": sha256_bytes(units_path.read_bytes()),
        "tools/data/question_pool_train_v1_author.py": sha256_bytes(Path(__file__).read_bytes()),
    }
    outputs = {path.name: sha256_bytes(path.read_bytes()) for path in output.iterdir() if path.is_file()}
    manifest = {
        "schema": "question-pool-train-v1-author-manifest-v1",
        "gate": summary["gate"],
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "input_split_gate": "PASS_SPLIT_ADMISSION",
        "input_split_manifest_sha256": sha256_bytes((SPLIT / "manifest.json").read_bytes()),
        "question_count": len(questions),
        "source_unit_count": len(units),
        "parts": parts,
        "inputs": inputs,
        "outputs": outputs,
        "training_eligibility": False,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(output), "summary": summary, "manifest": manifest}


def verify(output: Path = OUTPUT) -> dict:
    errors = []
    required = ["questions.jsonl", "summary.json", "manifest.json"]
    for name in required:
        if not (output / name).is_file():
            errors.append(f"missing:{name}")
    if errors:
        return {"gate": "FAIL_QUESTION_POOL_VERIFY", "errors": errors}
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    for name, expected in manifest.get("outputs", {}).items():
        path = output / name
        if not path.is_file() or sha256_bytes(path.read_bytes()) != expected:
            errors.append(f"output_hash_mismatch:{name}")
    rows = _jsonl(output / "questions.jsonl")
    seen = set()
    all_intents = [row.get("intent") for row in rows]
    for row in rows:
        duplicate_intents = {intent for intent in all_intents if all_intents.count(intent) > 1}
        errors.extend(f"{row.get('id')}:{issue}" for issue in validate_question(row, seen_queries=seen, seen_intents=duplicate_intents))
        seen.add(_normalize_query(row["query"]))
    if len(rows) != summary.get("deduplicated_question_count") or len(rows) != manifest.get("question_count"):
        errors.append("question_count_mismatch")
    if summary.get("question_source_unit_coverage") != summary.get("admitted_source_unit_count"):
        errors.append("source_unit_question_coverage_mismatch")
    source_units_path = SPLIT / "admitted-source-units.jsonl"
    split_manifest_path = SPLIT / "manifest.json"
    expected_inputs = {
        "reports/question-pool-train-v1-split-v4/manifest.json": split_manifest_path,
        "reports/question-pool-train-v1-split-v4/admitted-source-units.jsonl": source_units_path,
        "tools/data/question_pool_train_v1_author.py": Path(__file__),
    }
    for key, path in expected_inputs.items():
        if manifest.get("inputs", {}).get(key) != sha256_bytes(path.read_bytes()):
            errors.append(f"input_hash_mismatch:{key}")
    source_ids = {unit.get("source_unit_id") for unit in _jsonl(source_units_path)}
    question_source_ids = {
        source_id
        for row in rows
        for fact in row.get("required_facts", [])
        for source_id in fact.get("source_unit_ids", [])
    }
    if question_source_ids != source_ids:
        errors.append("question_source_units_do_not_match_admitted_input")
    for row in rows:
        if row.get("topic") in {candidate.get("doc_id") for candidate in row.get("candidates", [])}:
            errors.append(f"document_id_used_as_semantic_topic:{row.get('id')}")
        if row.get("query_sha256") != hashlib.sha256(row.get("query", "").encode("utf-8")).hexdigest():
            errors.append(f"query_hash_mismatch:{row.get('id')}")
    part_rows = []
    for part in manifest.get("parts", []):
        part_path = output / part["name"]
        if not part_path.is_file() or sha256_bytes(part_path.read_bytes()) != part.get("sha256"):
            errors.append(f"part_hash_mismatch:{part.get('name')}")
            continue
        parsed = _jsonl(part_path)
        if len(parsed) != part.get("question_count"):
            errors.append(f"part_count_mismatch:{part.get('name')}")
        part_rows.extend(parsed)
    if [row.get("id") for row in part_rows] != [row.get("id") for row in rows]:
        errors.append("partitions_do_not_reconstruct_question_pool")
    return {
        "gate": "PASS_QUESTION_POOL_VERIFY" if not errors else "FAIL_QUESTION_POOL_VERIFY",
        "errors": errors,
        "question_count": len(rows),
        "source_unit_count": summary.get("admitted_source_unit_count"),
        "source_unit_coverage": summary.get("question_source_unit_coverage"),
        "part_count": len(manifest.get("parts", [])),
        "provider_calls": manifest.get("provider_calls"),
        "training_eligibility": manifest.get("training_eligibility"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify() if args.verify else run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    gate = result.get("gate") if args.verify else result.get("summary", {}).get("gate")
    return 0 if gate in {"PASS_QUESTION_POOL", "PASS_QUESTION_POOL_VERIFY"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
