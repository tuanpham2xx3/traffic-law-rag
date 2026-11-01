"""Codex-only, source- and split-pinned review of the next twenty questions."""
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
CROSSWALK_PATH = "reports/unified37-question-reconciliation-166-v7/merged100-bounded-unit-crosswalk.jsonl"
CROSSWALK_SHA256 = "d64d32261838663ed1c0581f68aac3209e7846c3734158ca38e4106fd74cf41d"
UNIT_PATH = "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
UNIT_SHA256 = "0d007ff2d3660ed9846b431ec35dc4e887aa479ad860496579bc431fdf3d3b16"
SPLIT_PATH = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json"
SPLIT_SHA256 = "b298cc29624f44037b55321c46cf6da58b17a1ad4f3926de6d324351ddcda93c"
TOKENIZER_SHA256 = "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7"
IMAGE_DIR = "tmp-question-controller-pdf-check/next20-source-pages"
REVIEWER = "Codex /root"

PINS = {
    "unified37-pilot50-028": "a1af2bd3bd362db540a0991c59207dbb9fca71dafc1866d511a08781a2bd3ae5",
    "unified37-pilot50-029": "13b7b0749a1ac524b8c1540a18aecd054ca9cf2947ac8165ad167c03ed84613f",
    "unified37-pilot50-030": "115b7fe47d742d5f3aea3fbac060c9d5cd6a9180faffb7afc86de80ddbce5a22",
    "unified37-pilot50-031": "5e7acc0bf528ea992ff849247d43c66fee24f79cb74bd0392e0750ff956ced85",
    "unified37-pilot50-032": "360d6be4b469897f3d0489b57dca319df5512cb0b3c34d7af1eb0d9402d649b0",
    "unified37-pilot50-033": "af06ec0d490b950ccf3cf4950a822756268c5f4e276ed844f6740c8846eaf963",
    "unified37-pilot50-034": "d7ef5924742953265a415bac5bcef580c2e95e18b383a96187752b13c2c587ff",
    "unified37-pilot50-035": "fb82c2c71ac25334e431dc0e86ba0f8595b11edaa52a9fb348ad3645cdf89370",
    "unified37-pilot50-036": "02dc325213fa346b250523ae1a42abbf2b5e86adb7908ab0c0e1f6ed1548e341",
    "unified37-pilot50-037": "b7e874fc2e308f4e3dc8ab3940df0fe54e140969d030a5fefe45a3997ebd98eb",
    "unified37-pilot50-039": "83993f0194337f0af0eff6751aea62aab5db2cd5ee121cc25da89b61d931b6f4",
    "unified37-pilot50-040": "5c12b257ba1501a8887b552b92591d4d2f8039e0e7f6c1852ca057acef8a889b",
    "unified37-pilot50-041": "a72d7e6913daef44ab45bed934b66c295dfdbb121788df3eae89a0ccaa690a0e",
    "unified37-pilot50-042": "83d54d40b1dce4b3320add2d4b24e79e1d23e748343e9a836168afd09d180636",
    "unified37-pilot50-043": "edcedb973722f00825ee3e1e0449ee2709aa650a6fe24438f3ebcd955f37e016",
    "unified37-pilot50-044": "9c2752765a9cb21391262da50f8ea7957695e818e45e431a3a04c2a6c047999f",
    "unified37-pilot50-045": "54849841cce03900309836f8d3f0b05c3b65ee9ce599d3112931774ed2e90ad8",
    "unified37-pilot50-046": "40b2c0092ef071d556c882911607f0b47d6ea4aa472f2bf8299298b6af3e9264",
    "unified37-pilot50-047": "87c029de6432a9c00495ef5f1dd2a9d35e556b95b9f25c594078acf870464c97",
    "unified37-pilot50-048": "8ff9977a214edba823fc2d75731e40fd07e467eed35455ba42cfa59d7db87b7a",
}

SOURCES = {
    "ND-176-2024": {
        "md": "data/laws/unified37/v1/sources/markdown/ND-176-2024.md",
        "md_sha256": "082ff11ae9bd18fbc98fea95bc9fed038298ff2f53a208bb1392e0fc075112c4",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-176-2024/176-nd.signed.pdf",
        "pdf_sha256": "23705e4c5feac319726879b4a976fcd41b31bb5850ec38594e29735a0e86889b",
    },
    "ND-158-2024-PART1": {
        "md": "data/laws/unified37/v1/sources/markdown/ND-158-2024-PART1.md",
        "md_sha256": "f5f0fd0433d628bb29681df25f02830d5ba350720f491e839b313e2be932d4a4",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-158-2024/158_2024_nd-cp_18122024-signed.pdf",
        "pdf_sha256": "2c9a9e4dbaebf415b33980370b3c184b50d1edc4b220b7f473674527a1c47fe5",
    },
    "ND-67-2023": {
        "md": "data/laws/unified37/v1/sources/markdown/ND-67-2023.md",
        "md_sha256": "4a599e5ee23a4d6d71b74ec435f2b1db1454a61778e34a373268044310817cde",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf",
        "pdf_sha256": "85daf36b0811c11299a0e05b28c4ba2afdd8f9216da1e8652136cf74d00b6933",
    },
    "TT-12-2025-BCA-PART1": {
        "md": "data/laws/unified37/v1/sources/markdown/TT-12-2025-BCA-PART1.md",
        "md_sha256": "3a875fc7a050187535878dd861d640d3ddee9f8f641dac886470949b7553837e",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bca/15-bca.signed.pdf",
        "pdf_sha256": "307f993f81e3949da59812a0cbabef58f6d1c4b62caecf8362b84c65ae949ed3",
    },
    "TT-12-2025-BXD-PART1": {
        # The v1 manifest's relative Markdown target is missing from this checkout.
        # Its original pinned file exists and has exactly the declared manifest hash.
        "md": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents/TT-12-2025-BXD-PART1.md",
        "md_sha256": "d9e3e12a030139037eaefd044efb53ef8f08e196de9ce606fbab5131781cdadb",
        "manifest_md_path": "sources/markdown/TT-12-2025-BXD-PART1.md",
        "pdf": "C:/PROJECT/GP/reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-12-2025-bxd/12-bxd.signed.pdf",
        "pdf_sha256": "ea40774c976769242dcd77f32dbac46dfcfd5c05e6f77c2565ac11f136947564",
    },
}

DOC_BY_ID = {
    **{f"unified37-pilot50-{n:03d}": "ND-158-2024-PART1" for n in range(29, 37)},
    "unified37-pilot50-028": "ND-176-2024",
    "unified37-pilot50-037": "ND-67-2023",
    **{f"unified37-pilot50-{n:03d}": "ND-67-2023" for n in range(39, 44)},
    "unified37-pilot50-044": "TT-12-2025-BCA-PART1",
    "unified37-pilot50-045": "TT-12-2025-BCA-PART1",
    "unified37-pilot50-046": "TT-12-2025-BXD-PART1",
    "unified37-pilot50-047": "TT-12-2025-BXD-PART1",
    "unified37-pilot50-048": "TT-12-2025-BXD-PART1",
}

PAGES_BY_ID = {
    "unified37-pilot50-028": [5],
    **{f"unified37-pilot50-{n:03d}": [59] for n in range(29, 34)},
    "unified37-pilot50-034": [74], "unified37-pilot50-035": [74],
    "unified37-pilot50-036": [75], "unified37-pilot50-037": [5],
    "unified37-pilot50-039": [6, 7], "unified37-pilot50-040": [8],
    "unified37-pilot50-041": [8, 9], "unified37-pilot50-042": [9],
    "unified37-pilot50-043": [10], "unified37-pilot50-044": [12],
    "unified37-pilot50-045": [17], "unified37-pilot50-046": [8],
    "unified37-pilot50-047": [9], "unified37-pilot50-048": [10],
}

IMAGE_NAME_BY_PAGE = {
    ("ND-176-2024", 5): "ND176-p5.png",
    **{("ND-158-2024-PART1", page): f"ND158-p{page}.png" for page in (59, 74, 75)},
    **{("ND-67-2023", page): f"ND67-p{page}.png" for page in (5, 6, 7, 8, 9, 10)},
    ("TT-12-2025-BCA-PART1", 12): "TT12BCA-p12.png",
    ("TT-12-2025-BCA-PART1", 17): "TT12BCA-p17.png",
    **{("TT-12-2025-BXD-PART1", page): f"TT12BXD-p{page}.png" for page in (8, 9, 10)},
}

IMAGE_HASHES = {
    "ND176-p5.png": "4604904a89b9be90baa0bd75e06a97df60edf2ed5fc5774fe00a1488253d50c0",
    "ND158-p59.png": "e8f65fd6377fb8a591a164f47e6bd6346d30583984490e141ef516924984da28",
    "ND158-p74.png": "f4f0b04db970b9543f4e9a3c8a632649812ba3a314263c1c89293ba039c66e89",
    "ND158-p75.png": "048069cef0fcaae616c8a6f896ddd75f4fcfc5746a5496384265ef0d335702f2",
    "ND67-p5.png": "03d31af5d4932d0e0f733cd0e00cd9ffc348f9149f24964219e624ef238c3064",
    "ND67-p6.png": "d76272cc45ce902b6877382f40c05b02b16d9a42020adf8757e071a2f11c0cf9",
    "ND67-p7.png": "6e78a91350d02c4024b20800629b9329e742e35d7ac1f10b43e298a1e68cd458",
    "ND67-p8.png": "e5df9a79a0030a468c4dccebabef46c0a230ffd4eacfb59cf90a5ca644f52c89",
    "ND67-p9.png": "24a4417446fb41f592f3e0829cdbe4a415c8124db4d4b9479240106705c1abfd",
    "ND67-p10.png": "ab5d65bf21eb61f7f50f1f8d692d887f976b1f94a2808c337ed992ca1fdcd09a",
    "TT12BCA-p12.png": "d7ef4b63d608dd4eb567fbacf69417c696bcaad3fb85e3f56dd3563ad5c78f2a",
    "TT12BCA-p17.png": "818aa8afe0f2ae9776b66dc2d2e511520f5cbfc28f1754bf871792c93996db8a",
    "TT12BXD-p8.png": "965d792ecdcb3d50b1056c04c9ec6bb45665525ba2f9544ec1b381dda41dcb1c",
    "TT12BXD-p9.png": "5412e1341fa6190197c84cf3b8b1c8d7cbc6b349038d156373d2da6d7e013c16",
    "TT12BXD-p10.png": "55f02988d72e5befb841791d4efba595a728338f4c4a8a3a6afc76fa26ce1841",
}

FACT_GROUPS = {
    "unified37-pilot50-028": [
        "Mức hỗ trợ không quá 10% số tiền xử phạt vi phạm hành chính.",
        "Số tiền hỗ trợ tối đa là 5.000.000 đồng cho một vụ, việc.",
    ],
    "unified37-pilot50-029": [
        "Giấy phép loại B dành cho vận tải hành khách không định kỳ, gồm cả khách du lịch.",
        "Loại B áp dụng trên các tuyến giữa khu vực biên giới của hai nước.",
        "Loại B áp dụng cho xe công vụ.",
        "Giấy phép có hiệu lực cho một lần đi và về trong năm.",
    ],
    "unified37-pilot50-030": [
        "Giấy phép loại C cấp cho phương tiện vận tải hàng hóa.",
        "Loại C áp dụng trên các tuyến giữa khu vực biên giới của hai nước.",
        "Giấy phép có hiệu lực cho một lần đi và về trong năm.",
    ],
    "unified37-pilot50-031": [
        "Giấy phép loại D cấp cho phương tiện vận tải hàng nguy hiểm và hàng siêu trường, siêu trọng.",
        "Giấy phép có hiệu lực cho một lần đi và về trong năm.",
    ],
    "unified37-pilot50-032": [
        "Giấy phép loại F cấp cho vận tải hành khách không định kỳ, gồm cả khách du lịch.",
        "Loại F áp dụng trên các tuyến vào sâu trong lãnh thổ hai nước.",
        "Loại F áp dụng cho xe công vụ.",
        "Giấy phép có hiệu lực cho một lần đi và về trong năm.",
    ],
    "unified37-pilot50-033": [
        "Giấy phép loại G cấp cho phương tiện vận tải hàng hóa.",
        "Loại G áp dụng trên các tuyến vào sâu trong lãnh thổ hai nước.",
        "Giấy phép có hiệu lực cho một lần đi và về trong năm.",
    ],
    "unified37-pilot50-035": [
        "Tuyến vận tải hành khách cố định Việt Nam–Lào phải xuất phát và kết thúc trên lãnh thổ Việt Nam.",
        "Tuyến sử dụng bến xe khách loại 01–04 hoặc bến loại 05 tại địa bàn huyện nghèo theo quy định của Chính phủ.",
    ],
    "unified37-pilot50-036": [
        "Nếu chuyến xe thực hiện trong nhiều ngày, lệnh vận chuyển được cấp cho từng chuyến lượt đi và lượt về.",
        "Nếu trong ngày thực hiện nhiều chuyến, lệnh vận chuyển được cấp hàng ngày.",
        "Đơn vị kinh doanh vận tải ban hành lệnh theo Mẫu số 11 Phụ lục XI và đánh số thứ tự theo năm.",
    ],
    "unified37-pilot50-037": [
        "Mức giới hạn áp dụng cho xe mô tô hai bánh, mô tô ba bánh, xe gắn máy kể cả xe máy điện và xe tương tự.",
        "Giới hạn trách nhiệm đối với thiệt hại tài sản là 50 triệu đồng trong một vụ tai nạn.",
    ],
    "unified37-pilot50-040": [
        "Trong vòng 1 giờ từ khi nhận thông báo tai nạn, doanh nghiệp bảo hiểm phải hướng dẫn biện pháp an toàn, hạn chế thiệt hại và hồ sơ, thủ tục bồi thường.",
        "Trong vòng 24 giờ, doanh nghiệp bảo hiểm phối hợp tổ chức giám định để xác định nguyên nhân và mức độ tổn thất.",
    ],
    "unified37-pilot50-041": [
        "Trong vòng 3 ngày làm việc kể từ khi nhận thông báo tai nạn, doanh nghiệp bảo hiểm phải tạm ứng bồi thường.",
        "Nếu tai nạn thuộc phạm vi bồi thường, mức tạm ứng cho trường hợp tử vong là 70% mức bồi thường ước tính cho một người trong một vụ tai nạn.",
        "Nếu tai nạn thuộc phạm vi bồi thường, mức tạm ứng cho trường hợp tổn thương bộ phận là 50% mức bồi thường ước tính cho một người trong một vụ tai nạn.",
    ],
    "unified37-pilot50-042": [
        "Bên mua bảo hiểm hoặc người được bảo hiểm phải thông báo tai nạn trong 5 ngày làm việc kể từ ngày xảy ra tai nạn.",
        "Thông báo gửi cho doanh nghiệp bảo hiểm bằng văn bản hoặc hình thức điện tử.",
        "Ngoại lệ áp dụng khi có bất khả kháng hoặc trở ngại khách quan.",
        "Doanh nghiệp bảo hiểm là bên nhận thông báo tai nạn.",
    ],
    "unified37-pilot50-043": [
        "Khi có nhiều hợp đồng bắt buộc trách nhiệm dân sự cho cùng một xe, việc bồi thường chỉ giải quyết theo hợp đồng được giao kết đầu tiên.",
        "Doanh nghiệp bảo hiểm phải hoàn lại 100% phí đã đóng của các hợp đồng còn lại.",
    ],
    "unified37-pilot50-044": [
        "Sau mỗi kỳ sát hạch, hồ sơ phải lưu gồm quyết định tổ chức kỳ sát hạch lái xe.",
    ],
    "unified37-pilot50-045": [
        "Người đổi giấy phép lái xe xuống hạng thấp hơn phải khai rõ tại Phụ lục XII.",
        "Người khai phải chịu trách nhiệm về nội dung đã kê khai.",
    ],
    "unified37-pilot50-046": [
        "Quy định đang hỏi là cụm trục ba với khoảng cách hai tâm trục liền kề không quá 1,3 mét.",
        "Tải trọng tối đa của cụm trục ba trong trường hợp đó là 21 tấn.",
    ],
    "unified37-pilot50-047": [
        "Trường hợp đang hỏi là ô tô đầu kéo kéo sơ mi rơ moóc có tổng số trục bằng ba.",
        "Khối lượng toàn bộ tối đa của tổ hợp đó là 26 tấn.",
    ],
    "unified37-pilot50-048": [
        "Quy tắc áp dụng cho xe tải thùng hở có mui.",
        "Chiều cao xếp hàng cho phép không vượt chiều cao giới hạn theo thiết kế trong phạm vi thùng xe.",
        "Chiều cao thiết kế được ghi trong giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường của xe.",
    ],
}

PARTIALS = {
    "unified37-pilot50-029": {
        "ND-158-2024-PART1::dieu_44::khoan_6::0484": ([0, 2, 3], "Loại F có cùng nhóm phương tiện hành khách, xe công vụ và thời hạn một lần đi-về, nhưng tuyến vào sâu trong lãnh thổ không phải tuyến giữa khu vực biên giới mà câu hỏi hỏi cho loại B."),
        "ND-158-2024-PART1::dieu_44::khoan_3::0481": ([1, 3], "Loại C có cùng phạm vi tuyến biên giới và thời hạn một lần đi-về, nhưng là giấy phép chở hàng hóa, không phải giấy phép loại B cho hành khách."),
    },
    "unified37-pilot50-030": {
        "ND-158-2024-PART1::dieu_44::khoan_2::0480": ([1, 2], "Loại B có cùng tuyến biên giới và thời hạn một lần đi-về, nhưng dành cho hành khách chứ không phải hàng hóa như loại C."),
        "ND-158-2024-PART1::dieu_44::khoan_7::0485": ([0, 2], "Loại G cùng dành cho hàng hóa và có thời hạn một lần đi-về, nhưng tuyến vào sâu trong lãnh thổ khác tuyến biên giới mà câu hỏi hỏi cho loại C."),
    },
    "unified37-pilot50-031": {
        "ND-158-2024-PART1::dieu_44::khoan_3::0481": ([1], "Loại C có cùng thời hạn một lần đi-về, nhưng áp dụng cho hàng hóa thông thường trên tuyến biên giới, không nêu nhóm hàng nguy hiểm hoặc siêu trường, siêu trọng của loại D."),
        "ND-158-2024-PART1::dieu_44::khoan_7::0485": ([1], "Loại G có cùng thời hạn một lần đi-về, nhưng dành cho hàng hóa trên tuyến vào sâu, không nêu nhóm phương tiện hàng nguy hiểm và siêu trường, siêu trọng của loại D."),
    },
    "unified37-pilot50-032": {
        "ND-158-2024-PART1::dieu_44::khoan_2::0480": ([0, 2, 3], "Loại B cùng dành cho hành khách không định kỳ, khách du lịch, xe công vụ và có thời hạn một lần đi-về; nhưng tuyến biên giới khác tuyến vào sâu trong lãnh thổ mà câu hỏi hỏi cho loại F."),
        "ND-158-2024-PART1::dieu_44::khoan_7::0485": ([1, 3], "Loại G có cùng tuyến vào sâu trong lãnh thổ và thời hạn một lần đi-về, nhưng dành cho hàng hóa thay vì hành khách không định kỳ như loại F."),
    },
    "unified37-pilot50-033": {
        "ND-158-2024-PART1::dieu_44::khoan_3::0481": ([0, 2], "Loại C cùng dành cho hàng hóa và có thời hạn một lần đi-về, nhưng tuyến biên giới khác tuyến vào sâu trong lãnh thổ mà câu hỏi hỏi cho loại G."),
        "ND-158-2024-PART1::dieu_44::khoan_6::0484": ([1, 2], "Loại F có cùng tuyến vào sâu trong lãnh thổ và thời hạn một lần đi-về, nhưng dành cho hành khách thay vì hàng hóa như loại G."),
    },
    "unified37-pilot50-042": {
        "ND-67-2023::dieu_12::khoan_1::diem_a::0077": ([3], "Khoản này xác nhận bên mua/người được bảo hiểm thông báo cho doanh nghiệp bảo hiểm, nhưng nói việc báo ngay qua đường dây nóng; không hỗ trợ thời hạn 5 ngày, hình thức văn bản/điện tử hay ngoại lệ trong câu hỏi."),
    },
    "unified37-pilot50-048": {
        "TT-12-2025-BXD-PART1::dieu_16::khoan_2::diem_a::0100": ([2], "Đoạn này cũng viện dẫn chiều cao thiết kế trong giấy chứng nhận, nhưng áp dụng cho xe thùng hở không mui và quy tắc cho phép điều kiện vượt chiều cao thiết kế; nó không chứng minh giới hạn áp dụng cho xe có mui."),
    },
}

NEGATIVE_REASON_BY_QUESTION = {
    "unified37-pilot50-028": "Mức chi bồi dưỡng cho lực lượng bảo đảm giao thông hoặc giới hạn bảo hiểm không phải mức hỗ trợ người cung cấp tin được hỏi.",
    "unified37-pilot50-029": "Đoạn ứng viên nói về một mức chi, tải trọng xe hoặc giấy phép loại khác; sau khi tách bốn thuộc tính của loại B, đoạn này không hỗ trợ thuộc tính nào còn thiếu để trả lời loại B.",
    "unified37-pilot50-030": "Đoạn ứng viên nói về mức chi, tải trọng hoặc loại giấy phép khác; nó không hỗ trợ thuộc tính chưa được các ứng viên partial của loại C bao phủ.",
    "unified37-pilot50-031": "Đoạn ứng viên không nêu nhóm phương tiện hàng nguy hiểm/siêu trường-siêu trọng hoặc thời hạn của giấy phép loại D.",
    "unified37-pilot50-032": "Đoạn ứng viên không hỗ trợ nhóm hành khách, tuyến vào sâu và xe công vụ của loại F sau khi loại partial của loại B/G được tách riêng.",
    "unified37-pilot50-033": "Đoạn ứng viên không hỗ trợ nhóm hàng hóa, tuyến vào sâu và thời hạn của loại G sau khi loại partial của loại C/F được tách riêng.",
    "unified37-pilot50-034": "Đoạn ứng viên nói về thủ tục ngừng tuyến hoặc lệnh vận chuyển; không nêu mốc 60 ngày làm văn bản thông báo khai thác tuyến hết hiệu lực.",
    "unified37-pilot50-035": "Đoạn ứng viên nói về đối tượng đăng ký hoặc thành phần hồ sơ tuyến Việt Nam–Lào; không nêu nơi xuất phát/kết thúc hoặc nhóm bến xe được phép.",
    "unified37-pilot50-036": "Đoạn ứng viên nói về hồ sơ đăng ký hoặc mốc báo điều chỉnh tần suất; không nêu cách cấp lệnh cho chuyến nhiều ngày/nhiều chuyến trong ngày hay mẫu và cách đánh số lệnh.",
    "unified37-pilot50-037": "Đoạn ứng viên nói về mức bồi thường sức khỏe/tính mạng hoặc giới hạn bảo hiểm cho nhóm xe khác; không nêu giới hạn thiệt hại tài sản 50 triệu đồng cho nhóm xe trong câu hỏi.",
    "unified37-pilot50-039": "Đoạn ứng viên nói về gộp thời điểm bảo hiểm cho nhiều xe hoặc chấm dứt hợp đồng khi chuyển quyền sở hữu; không xác nhận xe nước ngoài tạm nhập, tái xuất dưới một năm thuộc trường hợp ngoại lệ đang hỏi.",
    "unified37-pilot50-040": "Đoạn ứng viên nói về nghĩa vụ thông báo của bên được bảo hiểm hoặc tạm ứng bồi thường; không nêu nghĩa vụ doanh nghiệp bảo hiểm phải hướng dẫn trong 1 giờ và tổ chức giám định trong 24 giờ.",
    "unified37-pilot50-041": "Đoạn ứng viên nói về thông báo tai nạn, giám định theo mốc khác hoặc tải trọng; không nêu thời hạn tạm ứng ba ngày cùng tỷ lệ 70%/50% cho hai trường hợp được hỏi.",
    "unified37-pilot50-042": "Đoạn ứng viên nói về báo ngay qua hotline, thời hạn tạm ứng bồi thường hoặc vấn đề khác; không xác lập đủ hạn năm ngày, hình thức văn bản/điện tử và ngoại lệ đang hỏi.",
    "unified37-pilot50-043": "Đoạn ứng viên nói về điều chỉnh phí theo lịch sử bồi thường hoặc gộp thời hạn bảo hiểm; không quy định chọn hợp đồng bồi thường đầu tiên và hoàn phí các hợp đồng còn lại.",
    "unified37-pilot50-044": "Đoạn ứng viên liệt kê dữ liệu sát hạch hoặc thời hạn lưu trữ của đơn vị khác; không xác nhận quyết định tổ chức kỳ sát hạch có trong hồ sơ phải lưu.",
    "unified37-pilot50-045": "Đoạn ứng viên nói về điều kiện đổi giấy phép nói chung hoặc trường hợp giấy phép bị hỏng; không nêu khai tại Phụ lục XII khi đổi xuống hạng và trách nhiệm về nội dung khai.",
    "unified37-pilot50-046": "Đoạn ứng viên nêu giới hạn bảo hiểm, giấy phép vận tải hoặc nhóm trục/tổ hợp xe khác; không nêu điều kiện cụm trục ba d ≤ 1,3 m với giới hạn 21 tấn.",
    "unified37-pilot50-047": "Đoạn ứng viên nêu giới hạn bảo hiểm hoặc khối lượng của xe/tổ hợp với kiểu và số trục khác; không nêu tổ hợp đầu kéo–sơ mi rơ moóc ba trục giới hạn 26 tấn.",
    "unified37-pilot50-048": "Đoạn ứng viên nói về bảo hiểm, giấy phép vận tải hoặc giới hạn chiều dài hàng; không hỗ trợ chiều cao xếp hàng cho xe tải thùng hở có mui.",
}


class NextTwentyReviewError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(row: dict[str, Any]) -> str:
    return _sha(json.dumps(row, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def _norm(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[\s\S]*?-->", " ", text, flags=re.IGNORECASE)
    return " ".join(text.split())


def select_next20_ids(parent_rows: list[dict[str, Any]], already_admitted: set[str]) -> list[str]:
    """Select the next twenty eligible merged100 rows in immutable parent order."""
    if len(parent_rows) != 100 or len({row.get("id") for row in parent_rows}) != 100:
        raise NextTwentyReviewError("merged100_parent_count_or_ids_invalid")
    chosen = [row["id"] for row in parent_rows
              if str(row.get("id", "")).startswith("unified37-pilot50-")
              and row["id"] not in already_admitted]
    if len(chosen) < 20:
        raise NextTwentyReviewError("fewer_than_twenty_unreviewed_pilot50_rows")
    selected = chosen[:20]
    if selected != list(PINS):
        raise NextTwentyReviewError(f"next20_selection_does_not_match_pinned_checkpoint:{selected}")
    return selected


def _source_path(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _fact_texts(parent: dict[str, Any], question_id: str, quote: str) -> list[str]:
    required_facts = parent.get("required_facts")
    singular_fact = parent.get("required_fact")
    if required_facts is not None and (not isinstance(required_facts, list) or not required_facts):
        raise NextTwentyReviewError(f"required_facts_schema_invalid:{question_id}")
    if singular_fact is not None and not isinstance(singular_fact, dict):
        raise NextTwentyReviewError(f"required_fact_schema_invalid:{question_id}")
    if isinstance(required_facts, list) and singular_fact is not None:
        if len(required_facts) != 1 or required_facts[0] != singular_fact:
            raise NextTwentyReviewError(f"singular_plural_fact_conflict:{question_id}")
    original = ((required_facts or [singular_fact])[0] if required_facts or singular_fact else None)
    if not isinstance(original, dict):
        raise NextTwentyReviewError(f"required_fact_missing:{question_id}")
    if original.get("source_quote") != quote:
        raise NextTwentyReviewError(f"required_fact_quote_unstable:{question_id}")
    return FACT_GROUPS.get(question_id, [original.get("text") or quote])


def _manual_unit_review(question_id: str, expected_hash: str, mapping: dict[str, Any],
                        positive: dict[str, Any], quote: str, source: dict[str, Any],
                        pages: list[int], unit_ids: list[str], unit_rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": "question-controller-manual-unit-crosswalk-review-v1",
        "question_id": question_id,
        "question_sha256": expected_hash,
        "parent_crosswalk_sha256": _canonical_hash(mapping),
        "parent_unit_ledger_sha256": UNIT_SHA256,
        "positive_chunk_id": positive["chunk_id"],
        "required_quote_sha256": _sha(quote.encode("utf-8")),
        "unit_ids": unit_ids,
        "unit_hashes": {unit_id: _canonical_hash(unit_rows[unit_id]) for unit_id in unit_ids},
        "decision": "REVIEWED_EXISTING_UNITS_SUPPORT_REQUIRED_FACT_SCOPE",
        "rationale": "Codex rechecked the exact positive chunk, quote, family and source record against the hash-pinned existing bounded unit(s). Duplicate unit IDs with identical normalized body, family and chunk binding were collapsed by content; the base crosswalk and Silver ledger remain unchanged.",
        "duplicate_unit_ids_collapsed": len(mapping.get("exact_quote_unit_ids", [])) - len(unit_ids),
        "reviewer": REVIEWER,
        "source_markdown_path": source["md"],
        "source_markdown_sha256": source["md_sha256"],
        "source_pdf_sha256": source["pdf_sha256"],
        "source_pages": pages,
        "unit_ledger_mutated": False,
        "provider_calls": 0,
    }


def build_next20_rows(root: Path, *, tokenizer_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    root = root.resolve()
    parent_path = root / PARENT_QUESTIONS
    parent_bytes = parent_path.read_bytes()
    if _sha(parent_bytes) != PARENT_SHA256:
        raise NextTwentyReviewError("merged100_parent_hash_mismatch")
    for relative, expected, name in (
        (CROSSWALK_PATH, CROSSWALK_SHA256, "crosswalk"),
        (UNIT_PATH, UNIT_SHA256, "unit_ledger"),
        (SPLIT_PATH, SPLIT_SHA256, "split_registry"),
    ):
        if _sha((root / relative).read_bytes()) != expected:
            raise NextTwentyReviewError(f"{name}_parent_hash_mismatch")
    if _sha(tokenizer_path.read_bytes()) != TOKENIZER_SHA256:
        raise NextTwentyReviewError("tokenizer_hash_mismatch")

    source_bytes: dict[str, bytes] = {}
    normalized_sources: dict[str, str] = {}
    for doc_id, source in SOURCES.items():
        md_bytes = _source_path(root, source["md"]).read_bytes()
        pdf_bytes = Path(source["pdf"]).read_bytes()
        if _sha(md_bytes) != source["md_sha256"]:
            raise NextTwentyReviewError(f"source_markdown_hash_mismatch:{doc_id}")
        if _sha(pdf_bytes) != source["pdf_sha256"]:
            raise NextTwentyReviewError(f"source_pdf_hash_mismatch:{doc_id}")
        source_bytes[doc_id] = md_bytes
        normalized_sources[doc_id] = _norm(md_bytes.decode("utf-8-sig"))

    image_hashes: dict[str, str] = {}
    for filename, expected in IMAGE_HASHES.items():
        image_path = root / IMAGE_DIR / filename
        if not image_path.is_file() or _sha(image_path.read_bytes()) != expected:
            raise NextTwentyReviewError(f"source_page_image_hash_mismatch:{filename}")
        image_hashes[filename] = expected

    parent_rows = _read_jsonl(parent_path)
    parent_by_id = {row["id"]: row for row in parent_rows}
    if len(parent_by_id) != 100 or len(PINS) != 20:
        raise NextTwentyReviewError("parent_question_count_or_selected_batch_invalid")
    crosswalk_by_id = {row["question_id"]: row for row in _read_jsonl(root / CROSSWALK_PATH)
                       if row.get("question_id") in PINS}
    if len(crosswalk_by_id) != 20:
        raise NextTwentyReviewError("next20_crosswalk_rows_missing")
    ledger_rows = _read_jsonl(root / UNIT_PATH)
    ledger = {row["stable_unit_id"]: row for row in ledger_rows}
    split_rows = json.loads((root / SPLIT_PATH).read_text(encoding="utf-8"))
    split_by_chunk = {row["chunk_id"]: row for row in split_rows}
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    output: list[dict[str, Any]] = []
    unit_reviews: list[dict[str, Any]] = []

    for question_id, expected_hash in PINS.items():
        parent = parent_by_id.get(question_id)
        if not isinstance(parent, dict) or _canonical_hash(parent) != expected_hash:
            raise NextTwentyReviewError(f"question_parent_hash_mismatch:{question_id}")
        source_doc = DOC_BY_ID[question_id]
        source = SOURCES[source_doc]
        pages = PAGES_BY_ID[question_id]
        mapping = crosswalk_by_id[question_id]
        candidates_parent = parent.get("candidates")
        if not isinstance(candidates_parent, list) or not candidates_parent:
            raise NextTwentyReviewError(f"candidate_pool_missing:{question_id}")
        positives = [c for c in candidates_parent if c.get("label") == "positive"]
        if len(positives) != 1:
            raise NextTwentyReviewError(f"positive_candidate_count_invalid:{question_id}")
        positive_parent = positives[0]
        quote = ((parent.get("required_facts") or [parent.get("required_fact")])[0] or {}).get("source_quote")
        if not isinstance(quote, str) or not quote.strip() or _norm(quote) not in normalized_sources[source_doc]:
            raise NextTwentyReviewError(f"source_quote_not_in_pinned_markdown:{question_id}")
        source_text = source_bytes[source_doc].decode("utf-8-sig")
        for page in pages:
            if not re.search(rf"<!--\s*tc_page:\s*{page}(?:\s|-->)", source_text, flags=re.IGNORECASE):
                raise NextTwentyReviewError(f"source_page_marker_missing:{question_id}:{page}")
        for page in pages:
            filename = IMAGE_NAME_BY_PAGE[(source_doc, page)]
            if filename not in image_hashes:
                raise NextTwentyReviewError(f"source_page_image_not_reviewed:{question_id}:{page}")

        if mapping.get("global_train_admitted") is not False:
            raise NextTwentyReviewError(f"crosswalk_global_train_admission_not_false:{question_id}")
        listed_unit_ids = mapping.get("exact_quote_unit_ids")
        if not isinstance(listed_unit_ids, list) or not listed_unit_ids:
            raise NextTwentyReviewError(f"crosswalk_unit_ids_missing:{question_id}")
        split_positive = split_by_chunk.get(positive_parent.get("chunk_id"))
        if not isinstance(split_positive, dict):
            raise NextTwentyReviewError(f"positive_exact_split_witness_missing:{question_id}")

        # Validate every listed row before deduplicating by content. A repeated
        # row is not extra coverage; it is one evidence unit.
        unique_ids: list[str] = []
        seen_body_keys: dict[tuple[str, str, str], str] = {}
        for unit_id in listed_unit_ids:
            unit = ledger.get(unit_id)
            if not isinstance(unit, dict):
                raise NextTwentyReviewError(f"bounded_unit_missing:{question_id}:{unit_id}")
            if (unit.get("body_sha256_verified") is not True
                    or unit.get("canonical_family") != split_positive.get("canonical_family")
                    or _norm(quote) not in _norm(str(unit.get("text", "")))
                    or not any(record.get("chunk_id") == positive_parent.get("chunk_id")
                               for record in unit.get("source_records", []) if isinstance(record, dict))):
                raise NextTwentyReviewError(f"bounded_unit_positive_binding_invalid:{question_id}:{unit_id}")
            body_key = (unit["canonical_family"], _norm(str(unit.get("text", ""))).casefold(),
                        str(positive_parent["chunk_id"]))
            if body_key in seen_body_keys:
                continue
            seen_body_keys[body_key] = unit_id
            unique_ids.append(unit_id)
        if not unique_ids:
            raise NextTwentyReviewError(f"deduplicated_bounded_units_empty:{question_id}")
        unit_review = _manual_unit_review(question_id, expected_hash, mapping, positive_parent,
                                          quote, source, pages, unique_ids, ledger)
        unit_reviews.append(unit_review)

        facts = []
        family = positive_parent.get("canonical_family")
        if split_positive.get("canonical_family") != family:
            raise NextTwentyReviewError(f"positive_candidate_family_mismatch:{question_id}")
        for fact_text in _fact_texts(parent, question_id, quote):
            facts.append({
                "text": fact_text,
                "quote": quote,
                "source_quote_sha256": _sha(quote.encode("utf-8")),
                "bounded_unit_ids": unique_ids,
                "bounded_unit_scope": "Codex-reviewed question-scoped facts supported by exact source quote; no whole-unit coverage or current-law claim.",
                "canonical_family": family,
                "source_markdown_path": source["md"],
                "source_markdown_sha256": source["md_sha256"],
                "source_image_verification": {
                    "verified": True,
                    "method": "PDF_PAGE_IMAGE_REVIEW",
                    "physical_page": pages[0],
                    "physical_pages": pages,
                    "image_paths": [f"{IMAGE_DIR}/{IMAGE_NAME_BY_PAGE[(source_doc, page)]}" for page in pages],
                    "image_sha256": [image_hashes[IMAGE_NAME_BY_PAGE[(source_doc, page)]] for page in pages],
                    "pdf_path": source["pdf"],
                    "pdf_sha256": source["pdf_sha256"],
                    "reviewer": REVIEWER,
                },
                "crosswalk_row_sha256": _canonical_hash(unit_review),
            })

        row = copy.deepcopy(parent)
        row["revision"] = "question-controller-next20-r1"
        row["parent_question_sha256"] = expected_hash
        row["required_facts"] = facts
        row["fact_revision_sha256"] = fact_revision(facts)
        row["candidate_verdicts_invalidated"] = True
        row["reviewer"] = REVIEWER
        row["review_provenance"] = "Codex independently rejudged each fact/candidate against hash-pinned source Markdown, visually reviewed cited PDF pages, exact split rows, and current bounded-unit crosswalk; provider calls 0."
        row["source_validity_scope"] = "Only the cited physical PDF pages were visually checked; this does not certify the whole OCR edition or current legal validity."
        row["provider_calls"] = 0

        candidates = []
        for old in candidates_parent:
            candidate = copy.deepcopy(old)
            chunk_id = candidate.get("chunk_id")
            split = split_by_chunk.get(chunk_id)
            if not isinstance(split, dict):
                raise NextTwentyReviewError(f"exact_split_row_missing:{question_id}:{chunk_id}")
            if (split.get("canonical_family") != candidate.get("canonical_family")
                    or split.get("split") != "train" or split.get("train_admitted") is not True):
                raise NextTwentyReviewError(f"candidate_exact_train_witness_invalid:{question_id}:{chunk_id}")
            candidate["source_group_id"] = split.get("source_group_id")
            candidate["source_revision_sha256"] = split.get("selected37_markdown_sha256") or source["md_sha256"]

            partial = PARTIALS.get(question_id, {}).get(chunk_id)
            if candidate.get("label") == "positive":
                label, supported, reason = "positive", list(range(len(facts))), None
            elif partial:
                label, supported, reason = "partial", partial[0], partial[1]
            else:
                label, supported = "negative", []
                reason = NEGATIVE_REASON_BY_QUESTION[question_id]
            candidate.update({
                "label": label,
                "verified": True,
                "uncertain": False,
                "supported_fact_indexes": supported,
                "supported_fact_indices": supported,
                "reason": reason,
                "reviewer": REVIEWER,
                "review_provenance": "Codex compared the whole query and revised fact list with this exact candidate passage; partial overlaps are excluded from negative pairs.",
                "fact_revision_sha256": row["fact_revision_sha256"],
                "passage_sha256": _sha(candidate["passage"].encode("utf-8")),
                "source_passage_sha256": _sha(str(candidate.get("source_passage") or candidate["passage"]).encode("utf-8")),
            })
            visible_quotes = [fact["quote"] for fact in facts] if label == "positive" else []
            audit = audit_pair(tokenizer, row["query"], candidate["passage"], visible_quotes, max_length=384)
            if audit["encoded_pair_tokens"] > 384 or audit["passage_visible_char_end"] < len(candidate["passage"]):
                raise NextTwentyReviewError(f"candidate_pair_truncated:{question_id}:{chunk_id}")
            if label == "positive" and not audit["all_evidence_visible"]:
                raise NextTwentyReviewError(f"positive_quote_not_visible:{question_id}:{chunk_id}")
            candidate["merge_runtime_pair384"] = {
                "tokens": audit["encoded_pair_tokens"], "max_length": 384,
                "tokenizer_sha256": TOKENIZER_SHA256, "entire_passage_visible": True,
                "quote_checks": audit["quote_checks"],
            }
            candidate["runtime_pair384"] = candidate["merge_runtime_pair384"]
            candidates.append(candidate)

        counts = validate_candidate_labels([{
            "label": candidate["label"],
            "supported_fact_indices": candidate["supported_fact_indices"],
            "passage": candidate["passage"],
            "reason": candidate.get("reason"),
            "verified": candidate["verified"],
            "uncertain": candidate["uncertain"],
        } for candidate in candidates], fact_count=len(facts))
        if counts.get("positive") != 1 or counts.get("negative", 0) < 2:
            raise NextTwentyReviewError(f"candidate_label_counts_not_trainable:{question_id}:{counts}")
        positive = next(candidate for candidate in candidates if candidate["label"] == "positive")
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
            "source": True, "unit": True, "labels": True,
            "pair384": row["pair384_audit"]["passed"],
            "split_witness": False, "protected_scope": False,
            "controller_admission": False,
        }
        row["gate_valid"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["assessment_status"] = "source_and_semantic_gates_verified"
        row["blockers"] = ["pending_exact_split_and_protected_scope_review"]
        if not row["pair384_audit"]["passed"]:
            raise NextTwentyReviewError(f"positive_pair384_failed:{question_id}")
        output.append(row)

    if [row["id"] for row in output] != list(PINS):
        raise NextTwentyReviewError("output_order_does_not_match_pinned_next20")
    if parent_path.read_bytes() != parent_bytes:
        raise NextTwentyReviewError("parent_questions_mutated")
    receipt = {
        "schema": "question-controller-next20-review-v1",
        "question_ids": list(PINS), "question_count": len(output),
        "source_markdown_hashes": {doc: source["md_sha256"] for doc, source in SOURCES.items()},
        "source_markdown_paths": {doc: source["md"] for doc, source in SOURCES.items()},
        "source_pdf_hashes": {doc: source["pdf_sha256"] for doc, source in SOURCES.items()},
        "source_page_image_hashes": image_hashes,
        "tokenizer_sha256": TOKENIZER_SHA256,
        "provider_calls": 0, "reviewer": REVIEWER,
        "gold_test_text_opened": False,
        "source_pages_visually_reviewed": sorted({f"{DOC_BY_ID[qid]}:{page}"
                                                   for qid, pages in PAGES_BY_ID.items() for page in pages}),
        "manual_unit_crosswalk_reviews": unit_reviews,
        "source_editions_promoted": False,
        "limitations": ["Only the cited PDF pages were checked visually.",
                        "This derivative does not certify current legal validity or the whole source editions."],
    }
    return output, receipt
