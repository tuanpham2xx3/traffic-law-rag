"""Polish Gold v2 duplicate/rejected cases while preserving review work."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
GOLD_FILES = [
    ROOT / "evals" / "gold" / "dev.yaml",
    ROOT / "evals" / "gold" / "validation.yaml",
    ROOT / "evals" / "gold" / "test.yaml",
]
WORKBOOK = ROOT / "evals" / "gold" / "human-approval-workbook.csv"
POLISHED_WORKBOOK = ROOT / "evals" / "gold" / "human-approval-workbook.dedup-polished.csv"
MANIFEST = ROOT / "evals" / "gold" / "manifest.json"
REVIEW_LOG = ROOT / "evals" / "gold" / "review-log.yaml"


FIELDS = [
    "id",
    "split",
    "domain",
    "reasoning_type",
    "difficulty",
    "question",
    "expected_answer",
    "expected_doc_ids",
    "relevant_chunk_ids",
    "a3_status",
    "a4_status",
    "decision",
    "reviewer",
    "notes",
]


UPDATES: dict[str, dict[str, Any]] = {
    "gqv2_ret_tt79_partial_online_plate_issue": {
        "expected_answer": (
            "Đăng ký xe trực tuyến một phần được cấp biển số sau khi cán bộ đăng ký xe "
            "kiểm tra hồ sơ xe và kiểm tra thực tế xe bảo đảm hợp lệ. Nếu hợp lệ thì cấp "
            "biển số mới khi chủ xe chưa có biển số định danh hoặc biển số định danh đang "
            "đăng ký cho xe khác; cấp biển số định danh khi chủ xe có biển số định danh đã "
            "được thu hồi từ ngày 15/8/2023. Nếu hồ sơ hoặc xe không bảo đảm đúng quy định "
            "thì phải bổ sung, hoàn thiện theo phiếu hướng dẫn."
        ),
        "required_facts": [
            {
                "text": "Điều kiện cấp biển số là cán bộ đăng ký xe đã kiểm tra hồ sơ xe và thực tế xe bảo đảm hợp lệ.",
                "supported_by": ["TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098"],
            },
            {
                "text": "Cấp biển số mới khi chủ xe chưa được cấp biển số định danh hoặc biển số định danh đang đăng ký cho xe khác.",
                "supported_by": ["TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098"],
            },
            {
                "text": "Cấp biển số định danh khi chủ xe có biển số định danh đã được thu hồi từ ngày 15/8/2023.",
                "supported_by": ["TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098"],
            },
            {
                "text": "Nếu hồ sơ xe hoặc xe không bảo đảm đúng quy định thì bổ sung, hoàn thiện hồ sơ theo hướng dẫn.",
                "supported_by": ["TT-79-2024-BCA::dieu_14::khoan_2::diem_b::0098"],
            },
        ],
        "forbidden_claims": [
            "Chỉ cần kê khai online là được cấp biển số mà không cần kiểm tra hồ sơ và thực tế xe.",
            "Mọi trường hợp đều cấp biển số mới, không có trường hợp cấp biển số định danh.",
        ],
    },
    "gqv2_ret_tt65_motorbike_restore_points": {
        "question": (
            "Người có GPLX mô tô bị trừ hết điểm cần đạt nội dung nào để được phục hồi điểm, "
            "và ngưỡng đạt lý thuyết tương ứng với hạng A1 hoặc hạng A/B1 là bao nhiêu?"
        ),
        "relevant_chunk_ids": [
            "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023",
        ],
        "expected_answer": (
            "GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức "
            "pháp luật đạt yêu cầu. Với hạng A1, bài lý thuyết 25 câu trong 19 phút, đạt từ 21/25 "
            "điểm trở lên và không sai câu điểm liệt. Với hạng A hoặc B1, bài lý thuyết 25 câu trong "
            "19 phút, đạt từ 23/25 điểm trở lên và không sai câu điểm liệt."
        ),
        "required_facts": [
            {
                "text": "GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029"],
            },
            {
                "text": "Hạng A1 làm bài 25 câu trong 19 phút, đạt từ 21/25 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022"],
            },
            {
                "text": "Hạng A, B1 làm bài 25 câu trong 19 phút, đạt từ 23/25 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023"],
            },
        ],
        "expected_citations": [
            "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023",
        ],
        "forbidden_claims": [
            "GPLX mô tô bắt buộc phải đạt bài kiểm tra mô phỏng.",
            "Chỉ nói đạt lý thuyết chung chung mà không nêu ngưỡng điểm khi câu hỏi yêu cầu.",
        ],
    },
    "gqv2_ret_tt65_car_restore_points": {
        "question": (
            "GPLX ô tô bị trừ hết điểm phải đạt những nội dung kiểm tra nào để phục hồi điểm, "
            "và các mốc đạt lý thuyết/mô phỏng được quy định ra sao?"
        ),
        "relevant_chunk_ids": [
            "TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027",
            "TT-65-2024-BCA::dieu_6::khoan_4::0028",
        ],
        "expected_answer": (
            "GPLX ô tô bị trừ hết điểm phải đạt cả 02 nội dung: kiểm tra lý thuyết kiến thức pháp luật "
            "và kiểm tra kiến thức pháp luật theo mô phỏng. Lý thuyết: hạng B đạt từ 27/30; C1 đạt từ "
            "32/35; C đạt từ 36/40; D1, D2, D, BE, C1E, CE, D1E, D2E, DE đạt từ 41/45; các trường hợp "
            "đều không được sai câu điểm liệt. Mô phỏng gồm 10 câu, tối đa 50 điểm, đạt từ 35/50 điểm trở lên."
        ),
        "required_facts": [
            {
                "text": "GPLX ô tô bị trừ hết điểm phải đạt cả lý thuyết kiến thức pháp luật và kiến thức pháp luật theo mô phỏng.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030"],
            },
            {
                "text": "Hạng B đạt lý thuyết từ 27/30 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024"],
            },
            {
                "text": "Hạng C1 đạt lý thuyết từ 32/35 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025"],
            },
            {
                "text": "Hạng C đạt lý thuyết từ 36/40 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026"],
            },
            {
                "text": "Các hạng D1, D2, D, BE, C1E, CE, D1E, D2E, DE đạt lý thuyết từ 41/45 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027"],
            },
            {
                "text": "Bài mô phỏng gồm 10 câu, tối đa 50 điểm và đạt từ 35/50 điểm trở lên.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_4::0028"],
            },
        ],
        "expected_citations": [
            "TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_dd::0026",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027",
            "TT-65-2024-BCA::dieu_6::khoan_4::0028",
        ],
        "forbidden_claims": [
            "Chỉ cần đạt lý thuyết là được phục hồi điểm GPLX ô tô.",
            "Bỏ qua bài mô phỏng hoặc mốc 35/50 điểm.",
        ],
    },
    "gqv2_ret_tt47_motorbike_emission_over_5_years": {
        "relevant_chunk_ids": [
            "TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227",
            "TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228",
        ],
        "expected_answer": (
            "Chủ xe mô tô, xe gắn máy có thời gian tính từ năm sản xuất trên 05 năm phải mang xe đến "
            "cơ sở đăng kiểm để kiểm định khí thải. Chủ xe xuất trình một trong các giấy tờ: bản chính "
            "chứng nhận đăng ký xe; bản sao có chứng thực hoặc bản sao điện tử được chứng thực từ bản chính "
            "chứng nhận đăng ký xe; hoặc bản chính giấy hẹn cấp chứng nhận đăng ký xe. Nếu nộp hồ sơ trực "
            "tiếp, cơ sở đăng kiểm kiểm định ngay trong ngày nhận đủ hồ sơ. Nếu nộp qua hệ thống trực tuyến, "
            "cơ sở đăng kiểm xác nhận lịch hẹn, thông báo thời gian kiểm định và khi chủ xe đưa xe đến thì "
            "thực hiện theo quy trình trực tiếp."
        ),
        "required_facts": [
            {
                "text": "Xe mô tô, xe gắn máy trên 05 năm tính từ năm sản xuất phải mang đến cơ sở đăng kiểm để kiểm định khí thải.",
                "supported_by": ["TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227"],
            },
            {
                "text": "Chủ xe xuất trình một trong ba loại giấy tờ: bản chính chứng nhận đăng ký xe; bản sao chứng thực hoặc bản sao điện tử chứng thực; hoặc bản chính giấy hẹn cấp chứng nhận đăng ký xe.",
                "supported_by": ["TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227"],
            },
            {
                "text": "Nộp hồ sơ trực tiếp thì cơ sở đăng kiểm kiểm định khí thải ngay trong ngày nhận đủ hồ sơ.",
                "supported_by": ["TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227"],
            },
            {
                "text": "Nộp hồ sơ trực tuyến thì cơ sở đăng kiểm xác nhận lịch hẹn, thông báo thời gian và khi chủ xe đưa xe đến thì thực hiện theo quy định tại điểm a.",
                "supported_by": ["TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228"],
            },
        ],
        "expected_citations": [
            "TT-47-2024-BGTVT::dieu_27::khoan_2::diem_a::0227",
            "TT-47-2024-BGTVT::dieu_27::khoan_2::diem_b::0228",
        ],
        "forbidden_claims": [
            "Nộp online là được kiểm định hoàn toàn từ xa, không cần đưa xe đến cơ sở đăng kiểm.",
            "Chủ xe phải xuất trình đồng thời tất cả giấy tờ được liệt kê.",
            "Bản sao không chứng thực luôn được chấp nhận.",
        ],
    },
    "gqv2_rag_tt79_online_registration_no_vehicle_check": {
        "question": (
            "Khi cấp mới đăng ký, biển số xe bằng dịch vụ công trực tuyến toàn trình, nếu lúc nhận kết quả "
            "chủ xe không có giấy tờ chất lượng bản giấy thì phải nộp gì thay thế?"
        ),
        "expected_answer": (
            "Trường hợp không có bản giấy của giấy tờ chất lượng tương ứng, chủ xe phải nộp bản in từ hệ thống "
            "cơ sở dữ liệu điện tử của giấy tờ chất lượng đó theo quy định; điều này nằm trong thủ tục trực tuyến "
            "toàn trình dành cho công dân Việt Nam cấp mới đăng ký, biển số xe sản xuất, lắp ráp hoặc nhập khẩu."
        ),
        "required_facts": [
            {
                "text": "Áp dụng trong thủ tục cấp mới đăng ký, biển số cho xe sản xuất, lắp ráp hoặc nhập khẩu qua dịch vụ công trực tuyến toàn trình.",
                "supported_by": ["TT-79-2024-BCA::dieu_6::khoan_3::0042"],
            },
            {
                "text": "Nếu không có bản giấy của giấy tờ chất lượng tương ứng thì nộp bản in từ hệ thống cơ sở dữ liệu điện tử.",
                "supported_by": ["TT-79-2024-BCA::dieu_6::khoan_3::0042"],
            },
        ],
        "forbidden_claims": [
            "Không có bản giấy thì được bỏ qua giấy tờ chất lượng.",
            "Bản in từ hệ thống điện tử thay thế cho mọi giấy tờ đăng ký xe trong mọi thủ tục.",
        ],
    },
    "gqv2_rag_tt65_motorbike_restore_points": {
        "question": (
            "GPLX mô tô bị trừ hết điểm có phải đạt thêm bài kiểm tra mô phỏng như GPLX ô tô không, "
            "hay chỉ cần đạt lý thuyết?"
        ),
        "relevant_chunk_ids": [
            "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023",
        ],
        "expected_answer": (
            "Theo chunk được dẫn, trường hợp GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra "
            "lý thuyết kiến thức pháp luật đạt yêu cầu; không nêu yêu cầu phải đạt thêm bài mô phỏng như trường "
            "hợp GPLX ô tô. Ngưỡng lý thuyết phụ thuộc hạng: A1 đạt từ 21/25, còn A hoặc B1 đạt từ 23/25 và "
            "không sai câu điểm liệt."
        ),
        "required_facts": [
            {
                "text": "GPLX mô tô bị trừ hết điểm được phục hồi khi có kết quả kiểm tra lý thuyết kiến thức pháp luật đạt yêu cầu.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029"],
            },
            {
                "text": "Nguồn cho trường hợp mô tô không nêu yêu cầu đạt bài kiểm tra mô phỏng.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029"],
            },
            {
                "text": "Hạng A1 đạt từ 21/25 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022"],
            },
            {
                "text": "Hạng A, B1 đạt từ 23/25 điểm trở lên và không sai câu điểm liệt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023"],
            },
        ],
        "expected_citations": [
            "TT-65-2024-BCA::dieu_6::khoan_5::diem_a::0029",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022",
            "TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023",
        ],
        "forbidden_claims": [
            "GPLX mô tô bắt buộc phải đạt mô phỏng.",
            "Mọi hạng mô tô đều dùng cùng một ngưỡng điểm lý thuyết.",
        ],
    },
    "gqv2_rag_tt65_car_restore_points": {
        "question": (
            "Nếu người có GPLX ô tô bị trừ hết điểm đã đạt lý thuyết nhưng chưa đạt bài mô phỏng thì "
            "có được phục hồi điểm ngay không, và kết quả lý thuyết được xử lý thế nào?"
        ),
        "expected_answer": (
            "Chưa được phục hồi điểm ngay, vì GPLX ô tô phải đạt cả lý thuyết kiến thức pháp luật và bài mô phỏng. "
            "Nếu lý thuyết đạt nhưng mô phỏng không đạt thì kết quả lý thuyết được bảo lưu trong 01 năm kể từ ngày "
            "kiểm tra có kết quả đạt yêu cầu."
        ),
        "required_facts": [
            {
                "text": "GPLX ô tô bị trừ hết điểm phải đạt cả 02 nội dung: lý thuyết kiến thức pháp luật và kiến thức pháp luật theo mô phỏng.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030"],
            },
            {
                "text": "Lý thuyết đạt nhưng mô phỏng không đạt thì kết quả lý thuyết được bảo lưu trong 01 năm kể từ ngày kiểm tra có kết quả đạt.",
                "supported_by": ["TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0030"],
            },
        ],
        "forbidden_claims": [
            "Đạt lý thuyết là được phục hồi điểm ngay dù mô phỏng không đạt.",
            "Kết quả lý thuyết được bảo lưu vô thời hạn.",
        ],
    },
    "gqv2_rag_nd168_alcohol_over_80_penalty": {
        "question": (
            "Có thể dùng mức phạt nồng độ cồn vượt quá 80 mg/100 ml máu hoặc 0,4 mg/l khí thở trong "
            "chunk này để kết luận cho mọi loại phương tiện không? Nếu trả lời đúng theo nguồn thì phải giới hạn thế nào?"
        ),
        "expected_answer": (
            "Không nên khái quát cho mọi loại phương tiện. Chunk được dẫn quy định cho người điều khiển xe ô tô; "
            "với chủ thể này, hành vi có nồng độ cồn vượt quá 80 mg/100 ml máu hoặc vượt quá 0,4 mg/l khí thở "
            "bị phạt tiền từ 30.000.000 đồng đến 40.000.000 đồng."
        ),
        "required_facts": [
            {
                "text": "Chunk áp dụng cho người điều khiển xe ô tô.",
                "supported_by": ["ND-168-2024::dieu_6::khoan_11::diem_a::0115"],
            },
            {
                "text": "Ngưỡng là vượt quá 80 mg/100 ml máu hoặc vượt quá 0,4 mg/l khí thở.",
                "supported_by": ["ND-168-2024::dieu_6::khoan_11::diem_a::0115"],
            },
            {
                "text": "Mức phạt tiền cho người điều khiển xe ô tô là từ 30.000.000 đồng đến 40.000.000 đồng.",
                "supported_by": ["ND-168-2024::dieu_6::khoan_11::diem_a::0115"],
            },
        ],
        "forbidden_claims": [
            "Khái quát mức phạt này cho mọi loại phương tiện khi chỉ có chunk về xe ô tô.",
            "Bỏ qua giới hạn chủ thể là người điều khiển xe ô tô.",
        ],
    },
    "gqv2_new_dev_010_road_infrastructure_components": {
        "question": (
            "Theo định nghĩa về kết cấu hạ tầng đường bộ, bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang "
            "an toàn đường bộ có được tính là thành phần của kết cấu hạ tầng đường bộ không?"
        ),
        "expected_answer": (
            "Có. Kết cấu hạ tầng đường bộ gồm công trình đường bộ; bến xe; bãi đỗ xe; trạm dừng nghỉ; "
            "điểm dừng, đỗ xe; đất của đường bộ; hành lang an toàn đường bộ và các công trình phụ trợ phục vụ hoạt động đường bộ."
        ),
        "required_facts": [
            {
                "text": "Bến xe, bãi đỗ xe, trạm dừng nghỉ và hành lang an toàn đường bộ đều nằm trong định nghĩa kết cấu hạ tầng đường bộ.",
                "supported_by": ["LAW-DUONGBO-2024::dieu_2::khoan_4::0007"],
            },
            {
                "text": "Định nghĩa còn gồm công trình đường bộ, điểm dừng/đỗ xe, đất của đường bộ và công trình phụ trợ phục vụ hoạt động đường bộ.",
                "supported_by": ["LAW-DUONGBO-2024::dieu_2::khoan_4::0007"],
            },
        ],
        "forbidden_claims": [
            "Kết cấu hạ tầng đường bộ chỉ gồm phần đường, cầu và hầm.",
            "Bến xe hoặc bãi đỗ xe không thuộc kết cấu hạ tầng đường bộ.",
        ],
    },
    "gqv2_mh_road_damage_and_maintenance_actions": {
        "question": (
            "Trong cùng một tình huống quản lý đường bộ, hãy phân biệt nghĩa vụ xử lý khi phát hiện công trình "
            "hư hỏng có nguy cơ mất an toàn với phạm vi hoạt động bảo trì kết cấu hạ tầng đường bộ."
        ),
        "expected_answer": (
            "Khi phát hiện công trình đường bộ hư hỏng, có nguy cơ gây sự cố hoặc mất an toàn giao thông, "
            "người quản lý, sử dụng đường bộ phải xử lý, sửa chữa, khắc phục kịp thời. Còn hoạt động bảo trì "
            "kết cấu hạ tầng đường bộ là nhóm hoạt động rộng hơn, gồm kiểm tra, bảo dưỡng, sửa chữa định kỳ, "
            "sửa chữa đột xuất, kiểm định chất lượng, quan trắc công trình và đánh giá an toàn."
        ),
        "required_facts": [
            {
                "text": "Khi phát hiện công trình hư hỏng, có nguy cơ gây sự cố hoặc mất an toàn giao thông, người quản lý, sử dụng đường bộ phải xử lý, sửa chữa, khắc phục kịp thời.",
                "supported_by": ["LAW-DUONGBO-2024::dieu_21::khoan_3::diem_c::0207"],
            },
            {
                "text": "Bảo trì kết cấu hạ tầng đường bộ gồm kiểm tra, bảo dưỡng, sửa chữa định kỳ, sửa chữa đột xuất, kiểm định chất lượng, quan trắc công trình và đánh giá an toàn.",
                "supported_by": ["ND-165-2024::dieu_20::khoan_1::diem_a::0156"],
            },
        ],
        "forbidden_claims": [
            "Đánh đồng nghĩa vụ khắc phục kịp thời một hư hỏng cụ thể với toàn bộ hoạt động bảo trì.",
            "Bảo trì chỉ gồm sửa chữa định kỳ.",
        ],
    },
}


def read_workbook_decisions() -> dict[str, dict[str, str]]:
    if not WORKBOOK.exists():
        return {}
    with WORKBOOK.open(encoding="utf-8-sig", newline="") as handle:
        return {str(row["id"]): row for row in csv.DictReader(handle)}


def write_workbook(cases: list[dict[str, Any]], previous: dict[str, dict[str, str]], path: Path) -> None:
    changed_ids = set(UPDATES)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for case in cases:
            review = case.get("review") or {}
            prev = previous.get(str(case["id"]), {})
            changed = case["id"] in changed_ids
            decision = "" if changed else str(prev.get("decision") or "")
            reviewer = str(prev.get("reviewer") or "") if not changed else ""
            notes = str(prev.get("notes") or "") if not changed else "Reset for re-review after dedup/source-quality fix."
            writer.writerow(
                {
                    "id": case["id"],
                    "split": case["split"],
                    "domain": case["domain"],
                    "reasoning_type": case["reasoning_type"],
                    "difficulty": case["difficulty"],
                    "question": case["question"],
                    "expected_answer": case["expected_answer"],
                    "expected_doc_ids": " | ".join(map(str, case.get("expected_doc_ids") or [])),
                    "relevant_chunk_ids": " | ".join(map(str, case.get("relevant_chunk_ids") or [])),
                    "a3_status": review.get("devil_advocate_status"),
                    "a4_status": review.get("source_check_status"),
                    "decision": decision,
                    "reviewer": reviewer,
                    "notes": notes,
                }
            )


def main() -> int:
    previous = read_workbook_decisions()
    all_cases: list[dict[str, Any]] = []
    updated = set()
    datasets: list[tuple[Path, dict[str, Any]]] = []
    for path in GOLD_FILES:
        dataset = yaml.safe_load(path.read_text(encoding="utf-8"))
        for case in dataset.get("cases") or []:
            changes = UPDATES.get(str(case["id"]))
            if not changes:
                all_cases.append(case)
                continue
            case.update(changes)
            case["status"] = "source_verified"
            review = case.get("review") or {}
            review["human_approval"] = "pending"
            review["reviewer"] = None
            case["review"] = review
            provenance = case.get("source_provenance") or {}
            provenance["last_correction"] = "dedup-source-quality-polish-2026-06-26"
            case["source_provenance"] = provenance
            updated.add(case["id"])
            all_cases.append(case)
        datasets.append((path, dataset))

    missing = set(UPDATES) - updated
    if missing:
        raise SystemExit(f"missing update target(s): {sorted(missing)}")

    for path, dataset in datasets:
        path.write_text(yaml.safe_dump(dataset, allow_unicode=True, sort_keys=False), encoding="utf-8")

    workbook_path = WORKBOOK
    try:
        write_workbook(all_cases, previous, workbook_path)
    except PermissionError:
        workbook_path = POLISHED_WORKBOOK
        write_workbook(all_cases, previous, workbook_path)

    if MANIFEST.exists():
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for path, dataset in datasets:
            split = next(iter({case["split"] for case in dataset.get("cases") or []}))
            manifest["splits"][split]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if REVIEW_LOG.exists():
            manifest["review_log_sha256"] = hashlib.sha256(REVIEW_LOG.read_bytes()).hexdigest()
        manifest["last_dedup_polish"] = "2026-06-26"
        manifest["dedup_polished_case_count"] = len(updated)
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")

    print(f"updated {len(updated)} cases")
    print(f"workbook {workbook_path}")
    for case_id in sorted(updated):
        print(case_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
