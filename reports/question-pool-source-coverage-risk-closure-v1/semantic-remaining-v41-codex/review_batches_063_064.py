from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PACKETS = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/packets.jsonl"
BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/units.silver.jsonl"
SCOPE_BINDINGS = ROOT / "reports/question-pool-coverage-receipt-ledger-v1/source-bindings.jsonl"
SOURCE_ROOT = Path(r"C:\PROJECT\GP-corpus-clean-v2")
OUT = Path(__file__).resolve().parent
BASE_PROGRESS = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v40-codex/root-progress-audit-v1.json"
V40_REVIEW = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v40-codex/batches-061-062-review.json"
V40_MANIFEST = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v40-codex/manifest.json"
BATCHES = [63, 64]
UNSUPPORTED_UNITS: set[str] = set()
EMPTY_DEPENDENCY_BODY = "ND-151-2024::dieu_11::coverage_batch_1|sourcebody:7323357c87fe9548401461de"
EMPTY_GAP_BODY = "LAW-TTATGTDB-2024::dieu_83::coverage_batch_2|sourcebody:039cd98659a7535b396666c0"
ND176_ART7_4_DEP = "ND-176-2024::dieu_7::coverage_batch_1|sourcebody:864551ccd77dcc169ee22484"
ND184_ART27_4C_DEP = "ND-184-2025::dieu_27::coverage_batch_1|sourcebody:a4d84e984aa0d5779e1aef97"
ND156_ART22_GAP = "ND-156-2024::dieu_22::coverage_batch_1|sourcebody:fd701086302f46ed558b5144"
ND156_ART8_2_GAP = "ND-156-2024::dieu_8::coverage_batch_1|sourcebody:55cc82bf2b89cc6e80102ec5"
ND158_ART44_INTRO_GAP = "ND-158-2024::dieu_44::coverage_batch_1|sourcebody:b61e05c7be144756419ea4aa"
ND67_ART12_INTRO_GAP = "ND-67-2023::dieu_12::coverage_batch_1|sourcebody:13699b2f4eb9e8cdd37b75ab"
EMPTY_GAP_BODIES = {EMPTY_GAP_BODY, ND156_ART22_GAP, ND156_ART8_2_GAP, ND158_ART44_INTRO_GAP, ND67_ART12_INTRO_GAP}
EMPTY_GAP_REASONS = {
    EMPTY_GAP_BODY: "The clause is a normative catch-all ('other activities' under laws and treaties) but has no atomic fact unit in this bounded packet. Keep as an authoring/coverage gap; do not silently claim the body is represented.",
    ND156_ART22_GAP: "The clause requires vehicle-registration procedures under external vehicle-registration law, but this bounded packet supplies no atomic fact or resolved target chunks for those procedures. Keep it as a coverage gap.",
    ND156_ART8_2_GAP: "This clause assigns duties for collecting, managing, and using auction-dossier proceeds by reference to clauses of the 2016 Property Auction Law as amended in 2024. The bounded packet contains no atomic fact or resolved target chunks for those incorporated rules; keep this as a dependency gap rather than infer the external rules.",
    ND158_ART44_INTRO_GAP: "This body contains an introductory definition/reference to the Vietnam-China protocol and introduces the permit categories, but the packet has no atomic fact for that content. Keep it as a coverage gap instead of treating the prose as already covered by the seven type-specific facts.",
    ND67_ART12_INTRO_GAP: "Article 12 introduces the insurer's duty to review and settle compensation under insurance law and the listed principles. The bounded packet has facts for the four insured-party duties but no fact for this introductory proposition; retain a coverage gap rather than count an empty-unit body as covered.",
}
EMPTY_GAP_PDF_PAGES = {ND156_ART22_GAP: 10, ND156_ART8_2_GAP: 3, ND158_ART44_INTRO_GAP: 59, ND67_ART12_INTRO_GAP: 8}
ND156_ART9_3_LOCATOR = "ND-156-2024::dieu_9::coverage_batch_1|sourcebody:230ade5868a66ff90520966a"
ND158_ART29_HEADING = "ND-158-2024::dieu_29::coverage_batch_1|sourcebody:dae9ff900ac62d46aa76a1ad"
ND184_ART27_HEADING = "ND-184-2025::dieu_27::coverage_batch_1|sourcebody:f6b21cd703f82af008eb90fd"
ND176_ART7_HEADING = "ND-176-2024::dieu_7::coverage_batch_1|sourcebody:973372215003982a7b6b5280"
LOCATOR_REASONS = {
    ND156_ART9_3_LOCATOR: "This clause only locates the selection notice/result templates in Appendices III and IV. Those forms are not an independent procedure fact in this packet; keep the locator out of atomic-fact coverage.",
    ND158_ART29_HEADING: "This is the Article 29 heading only and contains no standalone normative proposition; exclude it as a locator, not as a missing fact.",
    ND184_ART27_HEADING: "This Article heading identifies the Ngh? ??nh 151/2024 provisions being amended; it locates the amendment clauses but is not an independently answerable rule.",
    ND176_ART7_4_DEP: "This sentence says rates for other spending items follow applicable law but names no target rule or rate in this bounded packet. Keep it as a source-backed dependency, not a standalone amount fact.",
    ND184_ART27_4C_DEP: "This amended point c refers to the databases defined at points a and đ of clause 1 of Article 12 in Decree 151/2024. The signed Decree 184 and Decree 151 PDFs confirm that the targets are the national population database and other databases relevant to road traffic safety. The current candidate chunk catalog has no canonical Decree 151 Article 12 target chunks, so retain this as a source-backed dependency; do not create a standalone fact or admit it to TRAIN.",
    ND176_ART7_HEADING: "This is the Article 7 heading and introductory sentence that introduces the following rates; it is a locator/context, not an independently answerable rate fact.",
}
EMPTY_DEPENDENCY_CHUNK = "ND-151-2024-PART1::dieu_11::khoan_2::diem_a::0085"
CHUNK_CATALOG = SOURCE_ROOT / "data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl"
ND151_PDF = SOURCE_ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-151-2024.pdf"
ND156_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-156-2024/156-nd.signed.pdf"
ND158_PDF = ROOT / "data/laws/raw/LAW-DUONGBO-2024_bundle/ND-158-2024.pdf"
ND166_PDF = ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-166-2024.pdf"
ND176_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-176-2024/176-nd.signed.pdf"
ND184_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-184-2025/184-nd.signed.pdf"
ND218_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-218-2026/218-ndcp.signed.pdf"
ND236_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-236-2026/236-ndcp.signed.pdf"
ND67_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-67-2023/67-cp.signed.pdf"
EMPTY_GAP_PDFS = {ND156_ART22_GAP: ND156_PDF, ND156_ART8_2_GAP: ND156_PDF, ND158_ART44_INTRO_GAP: ND158_PDF, ND67_ART12_INTRO_GAP: ND67_PDF}
ND151_REVIEW_SOURCE = ROOT / "reports/reranker-balanced-v1/remaining-source-drafts-v5/ND-151-2024-PART1/review-draft.md"
PDF_PAGE_SPANS = {"96caa3fc55a7f453a74f300a737e56fe6efbdfda": [2, 3], "f1bf99a1df457d9ab6965f2f5c74c6c6d1fbc6ec": [4, 5], "a20d5f556055939e9dfe21a8506ff04628ed813f": [28, 29]}
PDF_EVIDENCE = {
    "33c24d2a71a122a407b7c147cfe573dd663e04fd": (ND151_PDF, 23, "2. Đối với xe thô sơ quy định tại điểm d, điểm đ khoản 2 Điều 34 Luật Trật tự, an toàn giao thông đường bộ có tấm phản quang hoặc thiết bị phát sáng vào ban đêm để nhận biết."),
    "655f22c79a6b8d939aad6d325380963f81b8bfbf": (ND151_PDF, 33, "2. Kể từ ngày Nghị định này có hiệu lực thi hành, bãi bỏ các văn bản, điều, khoản trong các văn bản và các quy định sau đây:"),
    "82d81dc2998fd03729e218b2e5261c61a3a608b7": (ND156_PDF, 1, "Nghị định này quy định chi tiết Điều 37 và Điều 38 của Luật Trật tự, an toàn giao thông đường bộ năm 2024 về đấu giá biển số xe, bao gồm biển số xe đưa ra đấu giá, giá khởi điểm, tiền đặt trước, bước giá, tiền bán hồ sơ, hình thức, phương thức, trình tự, thủ tục đấu giá biển số xe, quyền và nghĩa vụ của người trúng đấu giá biển số xe, thu, nộp, xử lý tiền đặt trước, hoàn tiền trúng đấu giá."),
    "447778ef435dcd1051aeab6166eb8cc739397e5e": (ND156_PDF, 4, "Bộ Công an ký hợp đồng dịch vụ đấu giá biển số xe với tổ chức hành nghề đấu giá tài sản để thực hiện đấu giá biển số xe. Hợp đồng dịch vụ đấu giá biển số xe phải được lập thành văn bản, được thực hiện theo quy định của pháp luật dân sự và pháp luật về đấu giá tài sản."),
    "6f95ee90dee3f07d6836ec1c47f1c75501f4da9e": (ND156_PDF, 5, "Đối với mỗi biển số xe đấu giá thành, giá dịch vụ đấu giá thanh toán cho tổ chức hành nghề đấu giá tài sản được tính bằng 8% giá khởi điểm quy định tại khoản 1 và khoản 2 Điều 6 Nghị định này, chưa bao gồm thuế giá trị gia tăng và chi phí đấu giá;"),
    "e08d70ca8e623d795a0a7253f3bff1f234e1fb8c": (ND156_PDF, 5, "Chi phí đấu giá thanh toán cho tổ chức hành nghề đấu giá tài sản là 10 (mười) nghìn đồng trên một biển số xe ô tô đưa ra đấu giá và 2 (hai) nghìn đồng trên một biển số xe mô tô, xe gắn máy đưa ra đấu giá."),
    "d9771bb46ba91c219909be44e90b6317c9786d98": (ND156_PDF, 5, "Bộ trưởng Bộ Công an phê duyệt kế hoạch tổ chức đấu giá biển số xe cho từng phiên đấu giá."),
    "fefae34088ae831fb9282dee543bb64c37dfcbb6": (ND156_PDF, 5, "Kế hoạch tổ chức đấu giá bao gồm các nội dung chính sau đây: a) Danh sách biển số xe đưa ra đấu giá;"),
    "4aaf642b77a768fbe4159b056ce8d23ebc8cde89": (ND156_PDF, 5, "b) Giá khởi điểm, bước giá và tiền đặt trước;"),
    "30504db2193ccb3ef1f746f2414cd696cf9f35c6": (ND156_PDF, 5, "c) Hình thức, phương thức tổ chức đấu giá;"),
    "a4b3b0c2acfc9139c47ddc2966823aedad66b214": (ND156_PDF, 5, "d) Thời gian tổ chức đấu giá;"),
    "a8ddce444d419eaa5791ee6a142bcf9216a405a2": (ND156_PDF, 5, "đ) Các nội dung khác có liên quan."),
    "8b2455ebc367d6bc456d70685597aba89787d80c": (ND156_PDF, 5, "Kế hoạch tổ chức đấu giá phải được thông báo công khai trên Cổng thông tin điện tử của Bộ Công an, Trang thông tin điện tử Cục Cảnh sát giao thông có đường dẫn đến Trang thông tin đấu giá trực tuyến của tổ chức hành nghề đấu giá tài sản trong thời hạn 05 ngày làm việc kể từ ngày phê duyệt."),
    "d7a240bb6c7b9793735739fd0ec585847873bc55": (ND156_PDF, 5, "Căn cứ kế hoạch tổ chức đấu giá, tổ chức hành nghề đấu giá tài sản ban hành Quy chế đấu giá, gồm các nội dung sau: Danh sách biển số xe đưa ra đấu giá; thời gian đấu giá; giá khởi điểm, bước giá; tài khoản thanh toán tiền đặt trước tham gia đấu giá; cách thức tham gia đấu giá."),
    "1690c3c3c508f00eeafb5bb8ea6a66685e259de5": (ND156_PDF, 5, "Bộ Công an chuyển danh sách biển số xe đưa ra đấu giá cho tổ chức hành nghề đấu giá tài sản, đồng thời thông báo công khai kế hoạch tổ chức đấu giá biển số xe trên Cổng thông tin điện tử Bộ Công an, Trang thông tin điện tử Cục Cảnh sát giao thông, có đường dẫn đến Trang thông tin đấu giá trực tuyến của tổ chức hành nghề đấu giá tài sản."),
    "a3608e98f086ac6b45dbfafb0e8edd0cc37f9cf6": (ND156_PDF, 5, "Tổ chức hành nghề đấu giá tài sản thông báo công khai thông tin kế hoạch tổ chức đấu giá tài sản, danh sách biển số xe đưa ra đấu giá trên Cổng Đấu giá tài sản quốc gia hoặc Trang thông tin đấu giá trực tuyến của tổ chức hành nghề đấu giá tài sản và niêm yết tại trụ sở."),
    "9093fe132633f63d3413dcccaaa909bf82968dc5": (ND156_PDF, 5, "Quy chế đấu giá được niêm yết, thông báo công khai trên Trang thông tin đấu giá trực tuyến và trụ sở của tổ chức hành nghề đấu giá tài sản."),
    "75aac4ce1033ff3f2a4308bc2e68ec52a98778ef": (ND156_PDF, 6, "Thời gian thông báo công khai, niêm yết Quy chế đấu giá, danh sách biển số xe đưa ra đấu giá ít nhất 30 ngày trước ngày tổ chức phiên đấu giá."),
    "6004b5d46b3474946d2084fe3b91d40f07dbaf53": (ND156_PDF, 6, "Tổ chức hành nghề đấu giá tài sản công khai số lượng người đăng ký tham gia đấu giá của từng biển số đang niêm yết."),
    "2f63ff4c278e75c09b5c05c0c2ae8269a310d0cb": (ND156_PDF, 6, "Việc đăng ký tham gia đấu giá được thực hiện hoàn toàn trên môi trường mạng tại Trang thông tin đấu giá trực tuyến của tổ chức hành nghề đấu giá tài sản; người tham gia đấu giá đăng ký tham gia đấu giá, nộp hồ sơ đăng ký tham gia đấu giá trên Trang thông tin đấu giá trực tuyến; người tham gia đấu giá tự chịu trách nhiệm về tính chính xác, tính trung thực việc kê khai thông tin để đăng ký tham gia đấu giá."),
    "6d450860487dc80055036ed7c464c1932e70aeec": (ND156_PDF, 6, "Người tham gia đấu giá được cấp một tài khoản truy cập, được hướng dẫn về cách sử dụng tài khoản, cách trả giá và các nội dung khác trên Trang thông tin đấu giá trực tuyến để thực hiện việc đấu giá;"),
    "b99844d8b2a8136252f9a79df4956964f59f69ec": (ND156_PDF, 6, "Người tham gia đấu giá được lựa chọn biển số xe theo nhu cầu trong danh sách biển số xe đưa ra đấu giá của tất cả các tỉnh, thành phố trực thuộc trung ương trên toàn quốc để tham gia đấu giá;"),
    "3125d1fc27ed5354165ab570882809805dd08617": (ND156_PDF, 6, "Người tham gia đấu giá nộp tiền hồ sơ, tiền đặt trước của biển số xe đã lựa chọn tham gia đấu giá vào tài khoản của tổ chức hành nghề đấu giá tài sản theo quy định tại khoản 1 Điều 7 và khoản 1 Điều 8 Nghị định này và được cấp mã đấu giá của cuộc đấu giá biển số xe đó;"),
    "0c809f2e3f3cb6101b22437ce761a4827fe34070": (ND156_PDF, 6, "Tổ chức hành nghề đấu giá tài sản bán hồ sơ tham gia đấu giá, tiếp nhận hồ sơ tham gia đấu giá kể từ ngày niêm yết việc đấu giá tài sản cho đến trước ngày mở cuộc đấu giá 02 ngày."),
    "f5b5e9d5f1be9a220d7ed60beccdf19ffe3c9f2c": (ND156_PDF, 6, "Người tham gia đấu giá truy cập vào Trang thông tin đấu giá trực tuyến bằng tài khoản truy cập của mình và thực hiện thủ tục đấu giá theo Quy chế đấu giá."),
    "2fad1485c6016f514da100f0398891804848249f": (ND156_PDF, 6, "Tại thời điểm kết thúc cuộc đấu giá trực tuyến, Trang thông tin đấu giá trực tuyến xác định người trúng đấu giá, thông báo kết quả cuộc đấu giá, hiển thị biên bản đấu giá để người trúng đấu giá xác nhận, gửi thông báo vào địa chỉ thư điện tử của người tham gia đấu giá đã đăng ký với tổ chức hành nghề đấu giá tài sản."),
    "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37": (ND156_PDF, 6, "Khi hết thời hạn đăng ký tham gia đấu giá mà chỉ có một người đăng ký tham gia đấu giá thì người đó được xác định là người trúng đấu giá biển số xe, người trúng đấu giá sẽ nhận được thông báo và biên bản trúng đấu giá của biển số đó trước thời điểm tổ chức cuộc đấu giá."),
    "5ced58edbbc3348a186cafb175074333e7b065ca": (ND156_PDF, 7, "Tổ chức hành nghề đấu giá tài sản chịu trách nhiệm xét duyệt hồ sơ, đối chiếu thông tin của người tham gia đấu giá, phân công đấu giá viên điều hành cuộc đấu giá trực tuyến trên Trang thông tin đấu giá trực tuyến, xác thực vào biên bản đấu giá bằng chữ ký số để gửi cho người trúng đấu giá."),
    "ad27ee7de9b40e5bd09bc631d8b27cbc972d1aa6": (ND156_PDF, 7, "Bộ Công an giám sát quá trình tổ chức đấu giá, kết quả đấu giá, xác thực vào biên bản đấu giá bằng chữ ký số và các nội dung khác có liên quan."),
    "8cf0f363dbc863b4e977b1f48bfd7aae1b3e61e0": (ND156_PDF, 7, "Bộ Công an yêu cầu tổ chức hành nghề đấu giá tài sản dừng việc tổ chức đấu giá khi có căn cứ cho rằng tổ chức hành nghề đấu giá tài sản hoặc đấu giá viên có hành vi vi phạm chuẩn mực đạo đức nghề nghiệp đấu giá viên và các quy định khác trong Quy chế đấu giá;"),
    "82cd3868a1bd7f43a1cd2f8d5b79074fb12da34f": (ND156_PDF, 7, "Sự kiện bất khả kháng."),
    "e111b53020b845bb12f9f93fa7c48f320825bf35": (ND156_PDF, 7, "Bộ Công an quyết định việc thực hiện tổ chức đấu giá lại sau khi đáp ứng đủ điều kiện tổ chức đấu giá theo quy định tại khoản 2 Điều 9 Nghị định này và quy định khác của pháp luật có liên quan."),
    "f50e1775f14406a1cf3557a545984901810be215": (ND156_PDF, 7, "Cung cấp thông tin, tài liệu sai sự thật; sử dụng giấy tờ giả mạo để đăng ký tham gia đấu giá, tham gia cuộc đấu giá;"),
    "c4c27168902930451902f134bb6634d3bc995b1b": (ND156_PDF, 7, "3. C\u00e1c tr\u01b0\u1eddng h\u1ee3p b\u1ecb tru\u1ea5t quy\u1ec1n tham gia \u0111\u1ea5u gi\u00e1:\n\nb) Th\u00f4ng \u0111\u1ed3ng, m\u00f3c n\u1ed1i v\u1edbi \u0111\u1ea5u gi\u00e1 vi\u00ean, t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n, ng\u01b0\u1eddi c\u00f3 t\u00e0i s\u1ea3n \u0111\u1ea5u gi\u00e1, ng\u01b0\u1eddi tham gia \u0111\u1ea5u gi\u00e1 kh\u00e1c, c\u00e1 nh\u00e2n, t\u1ed5 ch\u1ee9c kh\u00e1c \u0111\u1ec3 d\u00ecm gi\u00e1, l\u00e0m sai l\u1ec7ch k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n;"),
    "56e6e4bbabd65d0005e19253ec6ee70f8b1e4967": (ND156_PDF, 7, "3. C\u00e1c tr\u01b0\u1eddng h\u1ee3p b\u1ecb tru\u1ea5t quy\u1ec1n tham gia \u0111\u1ea5u gi\u00e1:\n\nc) C\u1ea3n tr\u1edf ho\u1ea1t \u0111\u1ed9ng \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n, c\u00f3 h\u00e0nh vi s\u1eed d\u1ee5ng ph\u1ea7n m\u1ec1m t\u00e1c \u0111\u1ed9ng \u0111\u1ebfn qu\u00e1 tr\u00ecnh \u0111\u1ea5u gi\u00e1 ho\u1eb7c k\u1ebft qu\u1ea3 cu\u1ed9c \u0111\u1ea5u gi\u00e1; g\u00e2y nhi\u1ec5u lo\u1ea1n cu\u1ed9c \u0111\u1ea5u gi\u00e1;"),
    "c2ddd202b7494185b2238ea9434caed67adabc27": (ND156_PDF, 7, "3. C\u00e1c tr\u01b0\u1eddng h\u1ee3p b\u1ecb tru\u1ea5t quy\u1ec1n tham gia \u0111\u1ea5u gi\u00e1:\n\nd) \u0110e d\u1ecda, c\u01b0\u1ee1ng \u00e9p \u0111\u1ea5u gi\u00e1 vi\u00ean, ng\u01b0\u1eddi tham gia \u0111\u1ea5u gi\u00e1 kh\u00e1c nh\u1eb1m l\u00e0m sai l\u1ec7ch k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n;"),
    "020319a5fc285c471b4c27cd84c0dc233d80fa7e": (ND156_PDF, 7, "3. C\u00e1c tr\u01b0\u1eddng h\u1ee3p b\u1ecb tru\u1ea5t quy\u1ec1n tham gia \u0111\u1ea5u gi\u00e1:\n\n\u0111) C\u00e1c h\u00e0nh vi b\u1ecb nghi\u00eam c\u1ea5m kh\u00e1c theo quy \u0111\u1ecbnh c\u1ee7a ph\u00e1p lu\u1eadt."),
    "35dfc45590a8d24b85e13eec524529fe6a70d543": (ND156_PDF, 7, "4. Tr\u01b0\u1eddng h\u1ee3p vi ph\u1ea1m quy \u0111\u1ecbnh t\u1ea1i kho\u1ea3n 3 \u0110i\u1ec1u n\u00e0y, t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n b\u00e1o c\u00e1o B\u1ed9 C\u00f4ng an d\u1eebng c\u00f4ng nh\u1eadn ho\u1eb7c h\u1ee7y k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1, chuy\u1ec3n c\u01a1 quan c\u00f3 th\u1ea9m quy\u1ec1n x\u1eed l\u00fd theo quy \u0111\u1ecbnh."),
    "960e984d299357f78a4a2d4a516963d65488f2e9": (ND156_PDF, 7, "1. Trong th\u1eddi h\u1ea1n 01 ng\u00e0y l\u00e0m vi\u1ec7c k\u1ec3 t\u1eeb ng\u00e0y k\u1ebft th\u00fac \u0111\u1ea5u gi\u00e1, t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n ph\u1ea3i c\u00f4ng khai ni\u00eam y\u1ebft tr\u00ean Trang th\u00f4ng tin \u0111\u1ea5u gi\u00e1 tr\u1ef1c tuy\u1ebfn k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe."),
    "8284b7189a8ee75e139dbe62de699e6c8f1d0e95": (ND156_PDF, 8, "2. Trong th\u1eddi h\u1ea1n 03 ng\u00e0y l\u00e0m vi\u1ec7c k\u1ec3 t\u1eeb ng\u00e0y k\u1ebft th\u00fac \u0111\u1ea5u gi\u00e1, t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n ph\u1ea3i chuy\u1ec3n k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1, bi\u00ean b\u1ea3n \u0111\u1ea5u gi\u00e1, danh s\u00e1ch ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 b\u1eb1ng v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed \u0111\u1ed3ng th\u1eddi chuy\u1ec3n ti\u1ec1n \u0111\u1eb7t tr\u01b0\u1edbc cho B\u1ed9 C\u00f4ng an \u0111\u1ec3 ph\u00ea duy\u1ec7t k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 v\u00e0 ho\u00e0n thi\u1ec7n c\u00e1c th\u1ee7 t\u1ee5c li\u00ean quan."),
    "973698ba4d609c25787de424534f5ad781e89c4a": (ND156_PDF, 8, "\u0110i\u1ec1u 17. Ph\u00ea duy\u1ec7t k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1\n\nTrong th\u1eddi h\u1ea1n 07 ng\u00e0y l\u00e0m vi\u1ec7c k\u1ec3 t\u1eeb ng\u00e0y nh\u1eadn \u0111\u01b0\u1ee3c k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1,\nbi\u00ean b\u1ea3n \u0111\u1ea5u gi\u00e1, danh s\u00e1ch ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 b\u1eb1ng v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed t\u1eeb t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n, B\u1ed9 C\u00f4ng an ban h\u00e0nh Quy\u1ebft \u0111\u1ecbnh ph\u00ea duy\u1ec7t k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1."),
    "3595c4b90e6e8c76a491566eaac45f0f4cba0a45": (ND156_PDF, 8, "1. B\u1ed9 C\u00f4ng an g\u1eedi v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe v\u00e0o \u0111\u1ecba ch\u1ec9 th\u01b0 \u0111i\u1ec7n t\u1eed v\u00e0 g\u1eedi tin nh\u1eafn th\u00f4ng b\u00e1o t\u1edbi s\u1ed1 \u0111i\u1ec7n tho\u1ea1i \u0111\u00e3 \u0111\u0103ng k\u00fd t\u1ea1i t\u00e0i kho\u1ea3n truy c\u1eadp cho ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 trong v\u00f2ng 07 ng\u00e0y l\u00e0m vi\u1ec7c sau khi ph\u00ea duy\u1ec7t k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1; v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe thay th\u1ebf h\u1ee3p \u0111\u1ed3ng mua b\u00e1n t\u00e0i s\u1ea3n \u0111\u1ea5u gi\u00e1 ho\u1eb7c h\u1ee3p \u0111\u1ed3ng b\u00e1n t\u00e0i s\u1ea3n nh\u00e0 n\u01b0\u1edbc."),
    "2ada27c463ee712d7550f74b76863bba1ea832fe": (ND156_PDF, 8, "1. B\u1ed9 C\u00f4ng an g\u1eedi v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe v\u00e0o \u0111\u1ecba ch\u1ec9 th\u01b0 \u0111i\u1ec7n t\u1eed v\u00e0 g\u1eedi tin nh\u1eafn th\u00f4ng b\u00e1o t\u1edbi s\u1ed1 \u0111i\u1ec7n tho\u1ea1i \u0111\u00e3 \u0111\u0103ng k\u00fd t\u1ea1i t\u00e0i kho\u1ea3n truy c\u1eadp cho ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 trong v\u00f2ng 07 ng\u00e0y l\u00e0m vi\u1ec7c sau khi ph\u00ea duy\u1ec7t k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1; v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe thay th\u1ebf h\u1ee3p \u0111\u1ed3ng mua b\u00e1n t\u00e0i s\u1ea3n \u0111\u1ea5u gi\u00e1 ho\u1eb7c h\u1ee3p \u0111\u1ed3ng b\u00e1n t\u00e0i s\u1ea3n nh\u00e0 n\u01b0\u1edbc."),
    "842cd9029739d79bff10538eaf80a584c3c8f665": (ND156_PDF, 8, "2. N\u1ed9i dung Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 g\u1ed3m: Bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1, t\u00ean, m\u00e3 \u0111\u1ecbnh danh c\u1ee7a c\u00e1 nh\u00e2n, t\u1ed5 ch\u1ee9c (tr\u01b0\u1eddng h\u1ee3p t\u1ed5 ch\u1ee9c ch\u01b0a \u0111\u01b0\u1ee3c c\u1ea5p m\u00e3 \u0111\u1ecbnh danh th\u00ec ghi m\u00e3 s\u1ed1 thu\u1ebf ho\u1eb7c s\u1ed1 quy\u1ebft \u0111\u1ecbnh th\u00e0nh l\u1eadp t\u1ed5 ch\u1ee9c), \u0111\u1ecba ch\u1ec9 ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1, gi\u00e1 tr\u00fang \u0111\u1ea5u gi\u00e1, s\u1ed1 ti\u1ec1n ph\u1ea3i n\u1ed9p, s\u1ed1 t\u00e0i kho\u1ea3n chuy\u00ean thu do B\u1ed9 C\u00f4ng an m\u1edf t\u1ea1i ng\u00e2n h\u00e0ng, ch\u1ec9 nh\u00e1nh ng\u00e2n h\u00e0ng n\u01b0\u1edbc ngo\u00e0i \u0111\u1ec3 n\u1ed9p ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1, th\u1eddi h\u1ea1n n\u1ed9p ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1, vi\u1ec7c hu\u1ef7 k\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 n\u1ebfu kh\u00f4ng n\u1ed9p \u0111\u1ee7 s\u1ed1 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 theo quy \u0111\u1ecbnh."),
    "b97c26c2e7b518f321765b6c6ea2afce6bcf0675": (ND156_PDF, 8, "\u0110i\u1ec1u 19. N\u1ed9p ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1\n\nTrong th\u1eddi h\u1ea1n 30 ng\u00e0y k\u1ec3 t\u1eeb ng\u00e0y c\u00f3 v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1, ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 ph\u1ea3i n\u1ed9p to\u00e0n b\u1ed9 s\u1ed1 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 sau khi \u0111\u00e3 tr\u1eeb s\u1ed1 ti\u1ec1n \u0111\u1eb7t tr\u01b0\u1edbc v\u00e0o t\u00e0i kho\u1ea3n chuy\u00ean thu c\u1ee7a B\u1ed9 C\u00f4ng an m\u1edf t\u1ea1i ng\u00e2n h\u00e0ng, chi nh\u00e1nh ng\u00e2n h\u00e0ng n\u01b0\u1edbc ngo\u00e0i. Ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 kh\u00f4ng bao g\u1ed3m l\u1ec7 ph\u00ed \u0111\u0103ng k\u00fd xe."),
    "1dbd036750be6970697e71b6d01ba19c02f83d9d": (ND156_PDF, 2, "\u0110i\u1ec1u 2. \u0110\u1ed1i t\u01b0\u1ee3ng \u00e1p d\u1ee5ng\n1. B\u1ed9 C\u00f4ng an."),
    "a852fa1323014c2180cc194bc19733e90c574a34": (ND156_PDF, 2, "2. T\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n, \u0111\u1ea5u gi\u00e1 vi\u00ean \u0111\u01b0\u1ee3c l\u1ef1a ch\u1ecdn \u0111\u1ec3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe."),
    "b30c23d798c55e693b3ff64ebc204cee7b0b5b63": (ND156_PDF, 2, "3. T\u1ed5 ch\u1ee9c, c\u00e1 nh\u00e2n tham gia \u0111\u1ea5u gi\u00e1."),
    "2b1de159f6a5dd7842e02d6537dd41de82118c11": (ND156_PDF, 2, "4. C\u01a1 quan, t\u1ed5 ch\u1ee9c, c\u00e1 nh\u00e2n kh\u00e1c c\u00f3 li\u00ean quan."),
    "1638f1802ea2a42663b6a8261182cf4e1344196b": (ND156_PDF, 8, "\u0110i\u1ec1u 20. C\u1ea5p Quy\u1ebft \u0111\u1ecbnh x\u00e1c nh\u1eadn bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1\n\nNgay sau khi nh\u1eadn \u0111\u1ee7 s\u1ed1 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1, B\u1ed9 C\u00f4ng an c\u1ea5p ho\u00e1 \u0111\u01a1n \u0111i\u1ec7n t\u1eed b\u00e1n t\u00e0i s\u1ea3n c\u00f4ng v\u00e0 v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed Quy\u1ebft \u0111\u1ecbnh x\u00e1c nh\u1eadn bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 g\u1eedi v\u00e0o \u0111\u1ecba ch\u1ec9 th\u01b0 \u0111i\u1ec7n t\u1eed cho ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 \u0111\u1ec3 l\u00e0m th\u1ee7 t\u1ee5c \u0111\u0103ng k\u00fd xe."),
    "5a30d2f345839f20bb127f14ba624d281391068b": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\na) Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1, t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n c\u00f3 \u0111\u1ec1 ngh\u1ecb v\u00e0\n\u0111\u01b0\u1ee3c s\u1ef1 ch\u1ea5p thu\u1eadn b\u1eb1ng v\u0103n b\u1ea3n c\u1ee7a B\u1ed9 C\u00f4ng an."),
    "43f6079fdf59c1fc957f2768c33c07b345cf9441": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\nb) H\u1ee3p \u0111\u1ed3ng d\u1ecbch v\u1ee5 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n, Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1,\nQuy\u1ebft \u0111\u1ecbnh x\u00e1c nh\u1eadn bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 b\u1ecb T\u00f2a \u00e1n tuy\u00ean b\u1ed1 v\u00f4 hi\u1ec7u \u0111\u01b0\u1ee3c x\u00e1c \u0111\u1ecbnh kh\u00f4ng ph\u1ea3i do vi ph\u1ea1m c\u1ee7a ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 theo quy \u0111\u1ecbnh c\u1ee7a ph\u00e1p lu\u1eadt v\u1ec1 d\u00e2n s\u1ef1."),
    "21bc2c5f688f04f4611cefef21ac0e68b6b021d0": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\nc) Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 ch\u1ebft trong th\u1eddi h\u1ea1n 30 ng\u00e0y k\u1ec3 t\u1eeb ng\u00e0y c\u00f3 Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 nh\u01b0ng ch\u01b0a \u0111\u01b0\u1ee3c c\u1ea5p Quy\u1ebft \u0111\u1ecbnh x\u00e1c nh\u1eadn bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1;"),
    "a9bf836ce6d5232092d778005cf8bb3cf6d8d444": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\nd) Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 ch\u1ebft trong th\u1eddi h\u1ea1n 12 th\u00e1ng k\u1ec3 t\u1eeb ng\u00e0y \u0111\u01b0\u1ee3c c\u1ea5p Quy\u1ebft \u0111\u1ecbnh x\u00e1c nh\u1eadn bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 ho\u1eb7c trong th\u1eddi gian \u0111\u01b0\u1ee3c B\u1ed9 C\u00f4ng an ph\u00ea duy\u1ec7t gia h\u1ea1n th\u1eddi h\u1ea1n \u0111\u0103ng k\u00fd bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 nh\u01b0ng ch\u01b0a th\u1ef1c hi\u1ec7n th\u1ee7 t\u1ee5c \u0111\u0103ng k\u00fd xe;"),
    "73d7706d7248b7f21cd0326c21c28fb02a7fc675": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\n\u0111) Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 kh\u00f4ng n\u1ed9p ti\u1ec1n ho\u1eb7c kh\u00f4ng n\u1ed9p \u0111\u1ee7 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 trong th\u1eddi h\u1ea1n quy \u0111\u1ecbnh t\u1ea1i \u0110i\u1ec1u 19 Ngh\u1ecb \u0111\u1ecbnh n\u00e0y. B\u1ed9 C\u00f4ng an s\u1ebd g\u1eedi th\u00f4ng b\u00e1o b\u1eb1ng v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed v\u1ec1 vi\u1ec7c kh\u00f4ng \u0111\u01b0\u1ee3c tham gia \u0111\u1ea5u gi\u00e1 trong th\u1eddi h\u1ea1n 12 th\u00e1ng k\u1ec3 t\u1eeb ng\u00e0y c\u00f3 Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 theo quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m a kho\u1ea3n 2 \u0110i\u1ec1u 38 Lu\u1eadt Tr\u1eadt t\u1ef1, an to\u00e0n giao th\u00f4ng \u0111\u01b0\u1eddng b\u1ed9 n\u0103m 2024;"),
    "3afb21fa3f402336f29c2574ef09792ba524052d": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\n\u0111) Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 kh\u00f4ng n\u1ed9p ti\u1ec1n ho\u1eb7c kh\u00f4ng n\u1ed9p \u0111\u1ee7 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 trong th\u1eddi h\u1ea1n quy \u0111\u1ecbnh t\u1ea1i \u0110i\u1ec1u 19 Ngh\u1ecb \u0111\u1ecbnh n\u00e0y. B\u1ed9 C\u00f4ng an s\u1ebd g\u1eedi th\u00f4ng b\u00e1o b\u1eb1ng v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed v\u1ec1 vi\u1ec7c kh\u00f4ng \u0111\u01b0\u1ee3c tham gia \u0111\u1ea5u gi\u00e1 trong th\u1eddi h\u1ea1n 12 th\u00e1ng k\u1ec3 t\u1eeb ng\u00e0y c\u00f3 Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 theo quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m a kho\u1ea3n 2 \u0110i\u1ec1u 38 Lu\u1eadt Tr\u1eadt t\u1ef1, an to\u00e0n giao th\u00f4ng \u0111\u01b0\u1eddng b\u1ed9 n\u0103m 2024;"),
    "7ce98ab9aeeb1f634b664783e2199e901db964b8": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\ne) Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 kh\u00f4ng l\u00e0m th\u1ee7 t\u1ee5c \u0111\u0103ng k\u00fd bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 theo quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m b kho\u1ea3n 2 \u0110i\u1ec1u 38 Lu\u1eadt Tr\u1eadt t\u1ef1, an to\u00e0n giao th\u00f4ng \u0111\u01b0\u1eddng b\u1ed9 n\u0103m 2024;"),
    "8670d46d83ead4efdb90b24f955f641e86309d9f": (ND156_PDF, 9, "1. K\u1ebft qu\u1ea3 \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe b\u1ecb h\u1ee7y trong c\u00e1c tr\u01b0\u1eddng h\u1ee3p sau:\n\ng) C\u00e1c tr\u01b0\u1eddng h\u1ee3p b\u1ecb tru\u1ea5t quy\u1ec1n tham gia \u0111\u1ea5u gi\u00e1 theo quy \u0111\u1ecbnh t\u1ea1i kho\u1ea3n 3\n\u0110i\u1ec1u 15 Ngh\u1ecb \u0111\u1ecbnh n\u00e0y."),
    "2806e5259343cc64771597eb128748544dcae8fd": (ND156_PDF, 9, "2. Ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 kh\u00f4ng x\u00e1c nh\u1eadn bi\u00ean b\u1ea3n \u0111\u1ea5u gi\u00e1, B\u1ed9 C\u00f4ng an s\u1ebd kh\u00f4ng ban h\u00e0nh Th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 tr\u00fang \u0111\u1ea5u gi\u00e1 trong tr\u01b0\u1eddng h\u1ee3p n\u00e0y."),
    "8c60ccd1aee0cd192464e1012a3d0544cda1c2e6": (ND156_PDF, 9, "3. Bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 \u0111\u01b0\u1ee3c \u0111\u01b0a ra \u0111\u1ea5u gi\u00e1 l\u1ea1i ho\u1eb7c chuy\u1ec3n v\u1ec1 H\u1ec7 th\u1ed1ng \u0111\u0103ng k\u00fd, qu\u1ea3n l\u00fd xe; s\u1ed1 ti\u1ec1n \u0111\u1eb7t tr\u01b0\u1edbc, s\u1ed1 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 m\u00e0 ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 \u0111\u00e3 n\u1ed9p kh\u00f4ng \u0111\u01b0\u1ee3c ho\u00e0n tr\u1ea3 l\u1ea1i v\u00e0 \u0111\u01b0\u1ee3c n\u1ed9p v\u00e0o ng\u00e2n s\u00e1ch nh\u00e0 n\u01b0\u1edbc tr\u1eeb c\u00e1c tr\u01b0\u1eddng h\u1ee3p quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m a, b, c, d kho\u1ea3n 1 \u0110i\u1ec1u n\u00e0y."),
    "a0dcb46ea6b09e2406c2a1c8204f4322803158f9": (ND156_PDF, 9, "3. Bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 \u0111\u01b0\u1ee3c \u0111\u01b0a ra \u0111\u1ea5u gi\u00e1 l\u1ea1i ho\u1eb7c chuy\u1ec3n v\u1ec1 H\u1ec7 th\u1ed1ng \u0111\u0103ng k\u00fd, qu\u1ea3n l\u00fd xe; s\u1ed1 ti\u1ec1n \u0111\u1eb7t tr\u01b0\u1edbc, s\u1ed1 ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1 m\u00e0 ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 \u0111\u00e3 n\u1ed9p kh\u00f4ng \u0111\u01b0\u1ee3c ho\u00e0n tr\u1ea3 l\u1ea1i v\u00e0 \u0111\u01b0\u1ee3c n\u1ed9p v\u00e0o ng\u00e2n s\u00e1ch nh\u00e0 n\u01b0\u1edbc tr\u1eeb c\u00e1c tr\u01b0\u1eddng h\u1ee3p quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m a, b, c, d kho\u1ea3n 1 \u0110i\u1ec1u n\u00e0y."),
    "68122d24daf363779af2375f654fbd7294a60830": (ND156_PDF, 9, "1. Bi\u1ec3n s\u1ed1 xe tr\u00fang \u0111\u1ea5u gi\u00e1 ch\u1ec9 \u0111\u01b0\u1ee3c c\u1ea5p cho ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 tr\u1eeb tr\u01b0\u1eddng h\u1ee3p quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m c kho\u1ea3n 1 \u0110i\u1ec1u 38 Lu\u1eadt Tr\u1eadt t\u1ef1, an to\u00e0n giao th\u00f4ng \u0111\u01b0\u1eddng b\u1ed9 n\u0103m 2024."),
    "3f5f23d532a5d9f9ef1fc70b5f6414454de95d87": (ND156_PDF, 9, "1. Tr\u01b0\u1eddng h\u1ee3p x\u1ea3y ra s\u1ef1 ki\u1ec7n b\u1ea5t kh\u1ea3 kh\u00e1ng ho\u1eb7c tr\u1edf ng\u1ea1i kh\u00e1ch quan, ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 ch\u01b0a th\u1ef1c hi\u1ec7n th\u1ee7 t\u1ee5c \u0111\u0103ng k\u00fd xe \u0111\u1ec3 g\u1eafn bi\u1ec3n s\u1ed1 tr\u00fang \u0111\u1ea5u gi\u00e1 th\u00ec ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 ph\u1ea3i g\u1eedi \u0110\u01a1n \u0111\u1ec1 ngh\u1ecb gia h\u1ea1n th\u1eddi h\u1ea1n \u0111\u0103ng k\u00fd xe (theo M\u1eabu s\u1ed1 01 ban h\u00e0nh k\u00e8m theo Ngh\u1ecb \u0111\u1ecbnh n\u00e0y) qua H\u1ec7 th\u1ed1ng qu\u1ea3n l\u00fd \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe c\u1ee7a B\u1ed9 C\u00f4ng an v\u00e0 g\u1eedi t\u00e0i li\u1ec7u ch\u1ee9ng minh (b\u1ea3n ch\u00ednh) v\u1ec1 B\u1ed9\nC\u00f4ng an qua C\u1ee5c C\u1ea3nh s\u00e1t giao th\u00f4ng \u0111\u1ec3 xem x\u00e9t gi\u1ea3i quy\u1ebft."),
    "e83a2f5cc5740eff23b612907eb254595c3d96f0": (ND156_PDF, 9, "2. B\u1ed9 C\u00f4ng an xem x\u00e9t, gi\u1ea3i quy\u1ebft v\u00e0 th\u00f4ng b\u00e1o k\u1ebft qu\u1ea3 gia h\u1ea1n cho ng\u01b0\u1eddi tr\u00fang \u0111\u1ea5u gi\u00e1 b\u1eb1ng v\u0103n b\u1ea3n \u0111i\u1ec7n t\u1eed."),
    "b0edfb658f8f9bba216039fb5753dcd5faff923f": (ND156_PDF, 9, "3. Th\u1eddi gian gia h\u1ea1n kh\u00f4ng qu\u00e1 06 th\u00e1ng theo quy \u0111\u1ecbnh t\u1ea1i \u0111i\u1ec3m b kho\u1ea3n 2,\n\u0110i\u1ec1u 38 Lu\u1eadt Tr\u1eadt t\u1ef1, an to\u00e0n giao th\u00f4ng \u0111\u01b0\u1eddng b\u1ed9 n\u0103m 2024.\n\nTHU, N\u1ed8P, X\u1eec L\u00dd TI\u1ec0N \u0110\u1eb6T TR\u01af\u1edaC,\nHO\u00c0N TI\u1ec0N TR\u00daNG \u0110\u1ea4U GI\u00c1"),
    "3025cfa3b75c4a8b1c4a8e3f825d062de81ecf5e": (ND156_PDF, 10, "1. Giao B\u1ed9 C\u00f4ng an m\u1edf t\u00e0i kho\u1ea3n chuy\u00ean thu t\u1ea1i ng\u00e2n h\u00e0ng, chi nh\u00e1nh ng\u00e2n h\u00e0ng n\u01b0\u1edbc ngo\u00e0i \u0111\u1ec3 thu ti\u1ec1n tr\u00fang \u0111\u1ea5u gi\u00e1."),
    "3e5608bbfcd4e349a1739a412eaa9e7b6fcbc84c": (ND156_PDF, 10, "2. N\u1ed9i dung chi ph\u1ee5c v\u1ee5 ho\u1ea1t \u0111\u1ed9ng \u0111\u1ea5u gi\u00e1 tr\u01b0\u1edbc khi n\u1ed9p v\u00e0o ng\u00e2n s\u00e1ch nh\u00e0 n\u01b0\u1edbc g\u1ed3m:\n\na) C\u00e1c kho\u1ea3n chi ph\u00ed t\u1ed5 ch\u1ee9c \u0111\u1ea5u gi\u00e1 (gi\u00e1 d\u1ecbch v\u1ee5 \u0111\u1ea5u gi\u00e1, chi ph\u00ed \u0111\u1ea5u gi\u00e1 thanh to\u00e1n cho t\u1ed5 ch\u1ee9c h\u00e0nh ngh\u1ec1 \u0111\u1ea5u gi\u00e1 t\u00e0i s\u1ea3n theo quy \u0111\u1ecbnh t\u1ea1i kho\u1ea3n 2 \u0110i\u1ec1u 10\nNgh\u1ecb \u0111\u1ecbnh n\u00e0y, chi ph\u00ed g\u1eedi tin nh\u1eafn, chi ph\u00ed h\u00f3a \u0111\u01a1n, chi ph\u00ed gi\u1ea3i \u0111\u00e1p th\u1eafc m\u1eafc trong qu\u00e1 tr\u00ecnh t\u1ed5 ch\u1ee9c \u0111\u1ea5u gi\u00e1 v\u00e0 c\u00e1c chi ph\u00ed h\u1ee3p l\u1ec7 kh\u00e1c);"),
    "e25e41d7d835019fa1383bcd8519ae08cf10baf4": (ND156_PDF, 10, "2. N\u1ed9i dung chi ph\u1ee5c v\u1ee5 ho\u1ea1t \u0111\u1ed9ng \u0111\u1ea5u gi\u00e1 tr\u01b0\u1edbc khi n\u1ed9p v\u00e0o ng\u00e2n s\u00e1ch nh\u00e0 n\u01b0\u1edbc g\u1ed3m:\n\nb) Chi ph\u00ed qu\u1ea3ng c\u00e1o;"),
    "54ed89c17adbe164651783fab790fc65687708d9": (ND156_PDF, 10, "2. N\u1ed9i dung chi ph\u1ee5c v\u1ee5 ho\u1ea1t \u0111\u1ed9ng \u0111\u1ea5u gi\u00e1 tr\u01b0\u1edbc khi n\u1ed9p v\u00e0o ng\u00e2n s\u00e1ch nh\u00e0 n\u01b0\u1edbc g\u1ed3m:\n\nc) Chi ph\u00ed qu\u1ea3n tr\u1ecb H\u1ec7 th\u1ed1ng qu\u1ea3n l\u00fd \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe."),
    "479048ab8166df08c56054fac5591aa91c78a623": (ND156_PDF, 10, "3. S\u1ed1 ti\u1ec1n thu \u0111\u01b0\u1ee3c t\u1eeb \u0111\u1ea5u gi\u00e1 bi\u1ec3n s\u1ed1 xe sau khi tr\u1eeb c\u00e1c kho\u1ea3n chi ph\u1ee5c v\u1ee5 ho\u1ea1t \u0111\u1ed9ng \u0111\u1ea5u gi\u00e1 (sau \u0111\u00e2y vi\u1ebft g\u1ecdn l\u00e0 ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1) v\u00e0 ti\u1ec1n l\u00e3i ph\u00e1t sinh (n\u1ebfu c\u00f3) tr\u00ean s\u1ed1 d\u01b0 t\u00e0i kho\u1ea3n chuy\u00ean thu c\u1ee7a B\u1ed9 C\u00f4ng an th\u1ef1c hi\u1ec7n k\u00ea khai, n\u1ed9p, quy\u1ebft to\u00e1n v\u1edbi c\u01a1 quan thu\u1ebf. C\u01a1 quan thu\u1ebf qu\u1ea3n l\u00fd k\u00ea khai, n\u1ed9p, quy\u1ebft to\u00e1n kho\u1ea3n thu n\u00e0y theo quy \u0111\u1ecbnh ph\u00e1p lu\u1eadt v\u1ec1 qu\u1ea3n l\u00fd thu\u1ebf."),
    "78a64b915c67c81eb9c5c824968e627f89907491": (ND156_PDF, 11, "a) Ch\u1eadm nh\u1ea5t ng\u00e0y 20 h\u00e0ng th\u00e1ng, B\u1ed9 C\u00f4ng an (ho\u1eb7c c\u01a1 quan \u0111\u01b0\u1ee3c B\u1ed9\nC\u00f4ng an giao qu\u1ea3n l\u00fd thu, n\u1ed9p ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1) k\u00ea khai, n\u1ed9p ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1 thu \u0111\u01b0\u1ee3c th\u00e1ng tr\u01b0\u1edbc v\u1edbi c\u01a1 quan thu\u1ebf (theo M\u1eabu s\u1ed1 02 ban h\u00e0nh k\u00e8m theo\nNgh\u1ecb \u0111\u1ecbnh n\u00e0y). B\u1ed9 C\u00f4ng an (ho\u1eb7c c\u01a1 quan \u0111\u01b0\u1ee3c B\u1ed9 C\u00f4ng an giao qu\u1ea3n l\u00fd thu, n\u1ed9p ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1) th\u1ef1c hi\u1ec7n quy\u1ebft to\u00e1n ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1 theo n\u0103m (theo M\u1eabu s\u1ed1 03 ban h\u00e0nh k\u00e8m theo Ngh\u1ecb \u0111\u1ecbnh n\u00e0y) theo quy \u0111\u1ecbnh ph\u00e1p lu\u1eadt qu\u1ea3n l\u00fd thu\u1ebf;"),
    "7dbe19c9fb9269ede72cc97252d0be55d35fed84": (ND156_PDF, 11, "a) Ch\u1eadm nh\u1ea5t ng\u00e0y 20 h\u00e0ng th\u00e1ng, B\u1ed9 C\u00f4ng an (ho\u1eb7c c\u01a1 quan \u0111\u01b0\u1ee3c B\u1ed9\nC\u00f4ng an giao qu\u1ea3n l\u00fd thu, n\u1ed9p ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1) k\u00ea khai, n\u1ed9p ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1 thu \u0111\u01b0\u1ee3c th\u00e1ng tr\u01b0\u1edbc v\u1edbi c\u01a1 quan thu\u1ebf (theo M\u1eabu s\u1ed1 02 ban h\u00e0nh k\u00e8m theo\nNgh\u1ecb \u0111\u1ecbnh n\u00e0y). B\u1ed9 C\u00f4ng an (ho\u1eb7c c\u01a1 quan \u0111\u01b0\u1ee3c B\u1ed9 C\u00f4ng an giao qu\u1ea3n l\u00fd thu, n\u1ed9p ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1) th\u1ef1c hi\u1ec7n quy\u1ebft to\u00e1n ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1 theo n\u0103m (theo M\u1eabu s\u1ed1 03 ban h\u00e0nh k\u00e8m theo Ngh\u1ecb \u0111\u1ecbnh n\u00e0y) theo quy \u0111\u1ecbnh ph\u00e1p lu\u1eadt qu\u1ea3n l\u00fd thu\u1ebf;"),
    "dccc0dd91bb87083ee61472996f55a3a366e6cd6": (ND156_PDF, 11, "b) S\u1ed1 ti\u1ec1n b\u00e1n \u0111\u1ea5u gi\u00e1 n\u1ed9p to\u00e0n b\u1ed9 v\u00e0o ng\u00e2n s\u00e1ch trung \u01b0\u01a1ng;"),
    "906136f73404a77d6f2e5e87a6b53e1f0d24fce6": (ND156_PDF, 11, None),
    "430ce1c67f821692c17b599fb41c60eb2b4d34d4": (ND156_PDF, 11, None),
    "c83c70766dd7f7ee294280b6ed0961ebca78459b": (ND156_PDF, 11, None),
    "1483f81393fd454f5cf4b1f5ca8b992d63c39f02": (ND156_PDF, 11, None),
    "a6830a6ae09d6f5f4c43f861e0da725f3cd1fbef": (ND156_PDF, 11, None),
    "a78fe4900bca57e4fb45e8bd1ca91f00ad695714": (ND156_PDF, 11, None),
    "124d62b10bb82a84afe5c2aa483104a37f690790": (ND156_PDF, 12, None),
    "6eceb9b944df551b3cbe01489295087d43555f70": (ND156_PDF, 12, None),
    "6d3691095d336bd0ec4caeeaf2f241b52f8ecde3": (ND156_PDF, 12, None),
    "52efa3d42380a76c5739001cfae40ea3ad7b4924": (ND156_PDF, 12, None),
    "0425c358abae5c6491f4cebc286d0dc1b54e1b3f": (ND156_PDF, 12, None),
    "5733e613c74b3be08152a10bee7a507674d9a908": (ND156_PDF, 12, None),
    "2e2b9dfc1f7e41d8e8cb1a6c686f0c05a5fb7105": (ND156_PDF, 12, None),
    "e60207b25bd7b0338b2ec7aa72e95f12b33edc0f": (ND156_PDF, 12, None),
    "0b6ddbd1c04d22d7a8da72b232cac26f2162f340": (ND156_PDF, 13, None),
    "908aeebc0568b60607b4f7306b304c015443140e": (ND156_PDF, 2, None),
    "697258992c78c108ce56fa3fa35755c5ff24c6e5": (ND156_PDF, 2, None),
    "5b3989aa7e0c9bd1c736d89f77b2667fbf9238ba": (ND156_PDF, 2, None),
    "9a7c38f1a9e5ec4584dbd6fc16ce37a338a79723": (ND156_PDF, 2, None),
    "267bd7b4d84ed7c643be512f687e8ea9f4027631": (ND156_PDF, 2, None),
    "5630d68feea6812ae789780ec05b86d20a81d326": (ND156_PDF, 2, None),
    "4c37bc3570f3c758b71200405b51fe687791ca83": (ND156_PDF, 2, None),
    "45649f186a257fa7aba10ba5bf3219f49634359b": (ND156_PDF, 2, None),
    "ee6d093dc586f309ef4b9993c8a0c910686dddfc": (ND156_PDF, 2, None),
    "0e94e18acab3623a744c1eef5c52e31320d320dc": (ND156_PDF, 3, None),
    "099db8cac706a4cdf7a58d1b42a8a8c004056cd0": (ND156_PDF, 3, None),
    "341f36aee9ef2c638b7211421631278ed4bdd7ac": (ND156_PDF, 3, None),
    "48a92ddde63b2674c60d16f6046511ef170df3b4": (ND156_PDF, 3, None),
    "de335d8dcce6c1028d1c777ab4607b8dc25f1d2d": (ND156_PDF, 3, None),
    "e9c3dc031d641b494d69bf8397fbe97a35bdbfb5": (ND156_PDF, 3, None),
    "906ba8ba03bb9cf3b816801b7c256a532ff90d04": (ND156_PDF, 3, None),
    "2a8d4a2881c2a3681188f03cf149d2c10d199935": (ND156_PDF, 3, None),
    "670745851cc4a57bfe4071f7013bed5ac517f4ab": (ND156_PDF, 3, None),
    "0dea6d2ff3325680ab6c16c85c2c658e7cc4b820": (ND156_PDF, 3, None),
    "19e77d3e779bafc50945a72278749829c8364df7": (ND156_PDF, 3, None),
    "284cd2e18b3c5c3968a818101c1d353d2ed75b12": (ND156_PDF, 3, None),
    "51b368fe04109ea399889059c2199c9ed03b52b5": (ND156_PDF, 3, None),
    "c4d9d497d176118d724a32c6326aeb30a783f631": (ND156_PDF, 4, None),
    "fd7c907118c839fe68edc44800679e0bae3a3032": (ND156_PDF, 4, None),
    "1816b70d8040fe14464a9a349a29c33ebe537456": (ND156_PDF, 3, None),
    "0abbe0f1444fc70fe1e681a0c6d4a97ff2575b9a": (ND156_PDF, 3, None),
    "9f6145c3e7b5c07e2e118312dd67a473b245fa7c": (ND156_PDF, 3, None),
    "1fb3c9d7815add425cf903f68656790f7dd9c524": (ND156_PDF, 3, None),
    "5e7da68e9942eabb8b23b79e1f50e251562a69f2": (ND158_PDF, 40, None),
    "f9951ddabe79c5be38ab94cc0986729b025e1780": (ND158_PDF, 40, None),
    "40f0438b1a811d07b8e013c0219a127212c666cb": (ND158_PDF, 41, None),
    "5d73ba83d05123013b73cea6df5be7b92400180f": (ND158_PDF, 41, None),
    "7466a1fc5a2cffc532646fda8abeeae2ae42aaa6": (ND158_PDF, 41, None),
    "245622186f690b38cbdf6dd332cbe1637a8ccfd8": (ND158_PDF, 41, None),
    "4a67976ff71049a9f83eb496947a9c1f87a49107": (ND158_PDF, 41, None),
    "84ac01169ad83b270e1e78ba9d4c02ce0ea91417": (ND158_PDF, 41, None),
    "3d6405ee4ad3835e89559a160dba8bc5c41af124": (ND158_PDF, 41, None),
    "7f2b59227e98dba5e551d5f7d90b11619352a56b": (ND158_PDF, 41, None),
    "1b5253f2a996302ae5ee59bee45ba9de97f3d2b0": (ND158_PDF, 59, None),
    "4af69cc1d9d128f0a2dd1c168087bf071c6c4d42": (ND158_PDF, 59, None),
    "df3038366bd723470b63443d60334ddd22857775": (ND158_PDF, 59, None),
    "0c2ed7a3054552cb193671a8f4787c6462a38991": (ND158_PDF, 59, None),
    "3971a5bda43e07435e53debfd9cf42abd45f734e": (ND158_PDF, 59, None),
    "e7cf07d58f4fa07ff3359940b3c03672cb770e77": (ND158_PDF, 59, None),
    "abcdc5a26ea5dcb96388ca6945877c24ac9108b8": (ND158_PDF, 59, None),
    "6093e13b8322105d3c64367e6a716485f021107a": (ND158_PDF, 73, None),
    "d55bcc4189313c0d90bb0752e2c3d82c02100903": (ND158_PDF, 74, None),
    "706c5d9ac90153880eb3ab785c43b9b00c11a671": (ND158_PDF, 74, None),
    "1f5dfb0794c04a881ba803a490d255a1c157e036": (ND158_PDF, 74, None),
    "fc30169f3fed2f64c11c9657aae49e923df17da3": (ND158_PDF, 74, None),
    "b8f17a4e458ed357bc9dcada27943152cf25876e": (ND158_PDF, 74, None),
    "0207bfcde1d017a3c5c5702f5655585785530e8b": (ND158_PDF, 74, None),
    "598fa5d6bde82652addc2eac564b5905c4347bef": (ND158_PDF, 74, None),
    "dcc6560f18652e7e67f056d1b12c02f49d160052": (ND158_PDF, 74, None),
    "3bc3404d1d1ec97731e541c972e1abdabdb209f4": (ND158_PDF, 74, None),
    "9b873cd2e461ab4547967c617f814b9ee4e0f9ad": (ND158_PDF, 74, None),
    "323a6a0fcb7a29733482fce2060d50abda12a1cf": (ND158_PDF, 74, None),
    "7f07e3e2380c478e16007dc126edfa6e0f47cac0": (ND158_PDF, 74, None),
    "7f8583d25f5ea03b8d93f85cc9ee99a3d01e30f9": (ND158_PDF, 75, None),
    "a749f491f88f7a7aba906f1aa5cf748aa46e64ff": (ND158_PDF, 75, None),
    "5579dc0f5e343206b78fc253e583ed247909c214": (ND158_PDF, 75, None),
    "834c307a8f627f4f99168eef59f25ca74a7738cf": (ND158_PDF, 75, None),
    "dfdd115be7bf8c11308ebf37bbbec207c557001c": (ND158_PDF, 75, None),
    "de6fa72d1189b366f103bbfa06f6ccd0e03dded8": (ND158_PDF, 75, None),
    "af767c5d0e72db6518628ddec95c2872acea9406": (ND158_PDF, 75, None),
    "d049a1fed863a0c72ddafc7dc17c524d70b33a76": (ND158_PDF, 75, None),
    "0fb86b7989c2c7934132138dc31b98238fad2e44": (ND158_PDF, 75, None),
    "4e32a571992a2ae7c2aa96557e2ceb52ec096b6a": (ND158_PDF, 91, None),
    "a3f3176e553f1405111df8cd7041d32a2005efa7": (ND158_PDF, 91, None),
    "d1428442461305b7dda0f378a138b0fc31d5d707": (ND158_PDF, 91, None),
    "6e03db5ee4e0d2a67b0e2c7675ef8710b39d5671": (ND158_PDF, 91, None),
    "27ff30d6d1471bfff2c0a3618768e4854f9df040": (ND158_PDF, 91, None),
    "8cc1195ced916efa953844cdb67fa7196465e2c9": (ND158_PDF, 91, None),
    "9d2a395443eb8261ab958f4b5a491fc987fbc270": (ND158_PDF, 92, None),
    "7a53b328523b7b2cb9868ac8d9436af925610246": (ND158_PDF, 92, None),
    "24677502d2e496c1c7aa2401340eace4730974ac": (ND158_PDF, 92, None),
    "4d91bdd646b227b65f3069186319a050ae7ff1ab": (ND158_PDF, 92, None),
    "1130bc8419507fc3fae2e74ec0aa702b901d0833": (ND158_PDF, 92, None),
    "9aa098575bd052ef179972e61e1b5be4b5b914e5": (ND166_PDF, 5, None),
    "673f52f68507ff8ec4f4bf3df343ef8aac225d02": (ND166_PDF, 5, None),
    "d73ee30848d2effa654918cb115985df22edfafb": (ND166_PDF, 5, None),
    "69cf537aae664231e4ae2d0715ae1e5228286558": (ND166_PDF, 5, None),
    "a21e6f6206cf3142412217f428dbd07ec0910dee": (ND176_PDF, 1, None),
    "6d71bcf4e9ba7ddac24ec0b94a4508146206569b": (ND176_PDF, 1, None),
    "f0260268d1c86f90d1cf21c18d8b4012178b8587": (ND176_PDF, 1, None),
    "fdb6bc8ae5cb0872b6170c26ed038870a91d06a7": (ND176_PDF, 1, None),
    "04738415e6106da2c17aa6740408127c16d8cc57": (ND176_PDF, 2, None),
    "f0e9f3086302e4d8aabb1b2edeee3d002419534a": (ND176_PDF, 2, None),
    "64e0690f38dc4c89ae7a17e8e9cae95fc573e8c3": (ND176_PDF, 2, None),
    "91b3e4ff1963f1cbc4e4ab99efd070d1e47b949f": (ND176_PDF, 2, None),
    "0666cef4c19df3cd0ad67a7eb8074aa19ef3d3c8": (ND176_PDF, 2, None),
    "96caa3fc55a7f453a74f300a737e56fe6efbdfda": (ND176_PDF, 2, None),
    "3baa9e02cf1cebfcae5a2bed3cdac27420aaeab9": (ND176_PDF, 3, None),
    "a320544bce08a8b1185f33a5cfe88cc87a9b551b": (ND176_PDF, 3, None),
    "a41430f390ff08e51c99fc247eaf8b30996e7ebe": (ND176_PDF, 3, None),
    "9253ca11ec4e98bb1001ac0cdbc70c604b4bf258": (ND176_PDF, 3, None),
    "33c7e6f9f8b42457839080de532450d94d55acd8": (ND176_PDF, 3, None),
    "0501c76119430bb8f4b0ef477586d2d73692200c": (ND176_PDF, 3, None),
    "af50dfcb51955cd216dfe0179d0254b09ecc1c08": (ND176_PDF, 3, None),
    "aa63e2509ed7038ccc31340abcf0c1b257d52594": (ND176_PDF, 3, None),
    "b5f7f84decc84ffcd38a2bbedd898e37b03031e0": (ND176_PDF, 3, None),
    "46520f089393ada5add13e93a1af79c42235c14d": (ND176_PDF, 3, None),
    "52f4e42b9b4da30f5999ac3c935fa627eb7513cc": (ND176_PDF, 4, None),
    "790a4c4fe95c4ab1e6ce816043c350fff17a9305": (ND176_PDF, 4, None),
    "f1bf99a1df457d9ab6965f2f5c74c6c6d1fbc6ec": (ND176_PDF, 4, None),
    "9ecc318dbc8f5a89c11923f7031f13803f4b7864": (ND176_PDF, 5, None),
    "70d9b554cad1369781f63969286aefb5aec46cc5": (ND176_PDF, 5, None),
    "4c505adc16fa48d99b8382c5d5b1d531b00f1092": (ND176_PDF, 5, None),
    "feb3b461f967c29aa601a97a620ace3734df7dec": (ND176_PDF, 5, None),
    "9777a3464467fc3c6d687dc199c330851cf1322f": (ND176_PDF, 5, None),
    "843e9d6d830aefae414de5cdb1b566351622f149": (ND176_PDF, 5, None),
    "b8d94310e5f1ba2813a3480813a22b915eb9e89d": (ND176_PDF, 5, None),
    "7f0324512f80896ab310445bf4dda56ebf61a2dc": (ND176_PDF, 5, None),
    "1a377f6728b3c3802aceef410dfa7ee13942f126": (ND176_PDF, 5, None),
    "1223dca84b9f3c75ac9d0ecd30b313f23f22f814": (ND176_PDF, 5, None),
    "1e704b7cbfcb73bd06dc1138e97288347e5bcdf0": (ND176_PDF, 5, None),
    "980d91faee505cadf36c721aed68269d00aceed4": (ND176_PDF, 6, None),
    "ea4fc8606d76091ae32f842fe2b35c29d1cdcdfe": (ND176_PDF, 6, None),
    "b45d0eb5f5ddda5841416bfa709f739419ce3533": (ND176_PDF, 6, None),
    "5541e8e15750979bda07a0739403354b325ca484": (ND176_PDF, 6, None),
    "5d8756e54d5be8f18a8e7d1d0320bc75d068b9f3": (ND184_PDF, 45, None),
    "1049f9d7cca9b9beffd8cdb1c8483af5fcfa534d": (ND184_PDF, 45, None),
    "7ff69676425f370583dcb991da6c198532486eb3": (ND184_PDF, 45, None),
    "8c2b8b8616e3f3ccc44c154a51d8cb3f0c88d3a1": (ND184_PDF, 45, None),
    "532097255d0f5f5eadaf4e0a081689a11e4c39ee": (ND184_PDF, 45, None),
    "461998f343c82b23afea2b2dc79347986208ea53": (ND176_PDF, 4, None),
    "e8ebfa0c3b49401c46b69c1cbd97ed2d13e0dbf1": (ND176_PDF, 4, None),
    "2d8d758dc1114fe81385dab8117138340e5d9d36": (ND176_PDF, 4, None),
    "011d5f6ff85630fe3426b5a990764321df8328bf": (ND176_PDF, 4, None),
    "974eea4f426f81a9de55dbd1f0f541b9c093e85a": (ND176_PDF, 4, None),
    "2df7fda10fffef9a17b1406e34fd044e5a212651": (ND176_PDF, 4, None),
    "13a9445d3e8a9ae3cac2eaa05b2a16c6f477b0c9": (ND176_PDF, 4, None),
    "37654bec4db3b689344bb5f38f0161eead304830": (ND176_PDF, 4, None),
    "dab636c06ae31498f626283c59a39fd35fe6f8d7": (ND176_PDF, 4, None),
    "6588958d81811f314ab9c3f4aca17b4d0e2cf5b7": (ND176_PDF, 4, None),
    "8c387158457db579a01a34f3a21d7fd1678412de": (ND176_PDF, 4, None),
    "66d1d67194ebce770294304c418c2866df4dfc01": (ND176_PDF, 4, None),
    "e1fb024afecd0fba91861a7371f8c335d23cffd2": (ND184_PDF, 46, "b) Cơ sở dữ liệu về sát hạch cấp giấy phép lái xe;"),
    "fa92797652ebbb50aefc1f4065cac229be469a2f": (ND184_PDF, 46, "xe cứu hộ giao thông đường bộ phục vụ công tác bảo đảm an ninh, trật tự, an toàn giao thông đường bộ và xử lý hành vi vi phạm pháp luật, quản lý nhà nước về vận tải đường bộ"),
    "77d94703dc8cd95809fde520ed3396e91e7232f2": (ND184_PDF, 46, "Thay thế cụm từ “Bộ Giao thông vận tải” bằng cụm từ “Bộ Xây dựng” tại điểm g khoản 8 Điều 11"),
    "354a8762330465e6ce4df90c859eaf77fb4a8b41": (ND184_PDF, 46, "Thay thế cụm từ “Bộ trưởng Bộ Giao thông vận tải” bằng cụm từ “Bộ trưởng Bộ Xây dựng” tại khoản 1 Điều 25;"),
    "6e727aa64cc3932a5c28ccc1d9fbd3e5f403cc11": (ND184_PDF, 46, "Bãi bỏ cụm từ “, Bộ Lao động - Thương binh và Xã hội” tại khoản 1 Điều 6;"),
    "ccf590581940840f0599ff442f2713913d72261a": (ND184_PDF, 46, "Bãi bỏ khoản 3 Điều 6 và Điều 8."),
    "ee92ab277ef9c1123d294cb7e09ecc975c1a4ced": (ND184_PDF, 46, "Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025."),
    "2d50cf7f575a148004792c16c841f731c03700b8": (ND184_PDF, 46, "Điều 2 của Nghị định này hết hiệu lực kể từ ngày 01 tháng 3 năm 2027 trừ các trường hợp sau:"),
    "78b498e734a570a0f182059b18c8947e7d92ab95": (ND184_PDF, 46, "Luật có quy định về thẩm quyền quy định tại Điều 2 của Nghị định này được thông qua kể từ ngày 01 tháng 7 năm 2025 và có hiệu lực trước ngày 01 tháng 3 năm 2027 thì quy định tương ứng trong Nghị định này hết hiệu lực tại thời điểm Luật đó có hiệu lực."),
    "548472072ed0d4f40b4b7e28807cce5e1cbc3b9f": (ND184_PDF, 46, "Trong thời gian các quy định của Nghị định này có hiệu lực, nếu quy định về thẩm quyền trong Nghị định này khác với các văn bản quy phạm pháp luật có liên quan thì thực hiện theo quy định tại Nghị định này."),
    "f8bcd8c94d2364a79f5e748086668ad8b5b75d51": (ND184_PDF, 47, "Các bộ, cơ quan trung ương, Ủy ban nhân dân, Hội đồng nhân dân cấp tỉnh có trách nhiệm tổ chức triển khai Nghị định này."),
    "cacf6f6dd1d20f3711597034be5ac6e3fb62cfb7": (ND218_PDF, 17, "Đối tượng: phương tiện của các nước thực hiện Hiệp định GMS quá thời gian lưu hành tại Việt Nam quy định tại sổ TAD trong trường hợp bất khả kháng."),
    "feaf1316bb6cc5f5d5109edf3195866f958b639a": (ND218_PDF, 17, "b) Sổ TAD (bản chính)."),
    "cffca459f24b0d050308d372a33c1aeec2fb8970": (ND218_PDF, 18, "Trong thời hạn 01 ngày làm việc kể từ khi nhận đủ hồ sơ hợp lệ theo quy định, cơ quan có thẩm quyền thực hiện gia hạn thời gian lưu hành cho phương tiện của các nước thực hiện Hiệp định GMS."),
    "32a623c8ccbadc63c93aae74d299be5a22500dd9": (ND218_PDF, 18, "Trường hợp không gia hạn, cơ quan có thẩm quyền trả lời bằng văn bản nêu rõ lý do;"),
    "6a77189f31dd71cc27fe6794d5e9e3379b67792e": (ND218_PDF, 18, "Trả kết quả gia hạn thời gian lưu hành cho phương tiện của đơn vị kinh doanh vận tải trên VNeID hoặc Cổng dịch vụ công quốc gia"),
}
PDF_EVIDENCE.update({
    "ae2cbbd1130e221cc7452d59f7644aafbdc42796": (ND218_PDF, 25, None),
    "17b4a50e857e530d2c2bfa37bce72d4ebe784358": (ND218_PDF, 25, None),
    "58611b8a567521bd22ea5d0a457320016223f6f5": (ND218_PDF, 25, None),
    "de17eadfdd8acdfa7e30010a1c3b83802b65f0e8": (ND218_PDF, 25, None),
    "0c0537eb511e826575811c4c236b21e303279fff": (ND218_PDF, 28, None),
    "9fd2353f081e3d901700cc22d6d3b862024a4628": (ND218_PDF, 28, None),
    "bdbf4699338240224602967b7a624444edfe6b78": (ND218_PDF, 28, None),
    "a34606f8710330fe40ef68a27a0ff0c8c43c8598": (ND218_PDF, 28, None),
    "21071ef49ffa5f51c50267af204efbeadd16f0f1": (ND218_PDF, 28, None),
    "bb9433e36055b673ed91336586425dbff77aefe8": (ND218_PDF, 28, None),
    "07eae1826f3b907188d7821922c31cf7b9078985": (ND218_PDF, 28, None),
    "a20d5f556055939e9dfe21a8506ff04628ed813f": (ND218_PDF, 28, None),
    "e969ca643243e6452e2c42f39984389aac933599": (ND218_PDF, 29, None),
    "a3e2c9f20f2214f4f4b948cd0a0920b44221184a": (ND218_PDF, 29, None),
    "545300aff480f098b7fa81e056cac47d8ac95afc": (ND218_PDF, 29, None),
    "953341ea0f9b0a19df43c1ad5fddabd25a76da18": (ND218_PDF, 33, None),
    "db8d42ebc6d536ca9ae479e0097d2c9dd621558a": (ND218_PDF, 33, None),
})
PDF_EVIDENCE.update({
    "a96813f24ffa4b915e5c9a204d3a806e1c7a09b7": (ND218_PDF, 33, None),
    "486fd5f2b3be21bb6c3fe6ed47483c9e124556b2": (ND236_PDF, 14, None),
    "eb1c8283fbfd76df9746a7f548159f735ae70c9b": (ND236_PDF, 14, None),
    "d72ac273cc8f4b65b9c1c7c045be1338d4fc5a64": (ND236_PDF, 14, None),
    "2e9a4c401785ebb06f33d5559318497e634ab2df": (ND236_PDF, 14, None),
    "58c8a1fd6e25cd0f5b71d1e59196991b8b41d3bc": (ND236_PDF, 14, None),
    "66b186ea8876302a897036f8ff7c37cc832ef3ce": (ND236_PDF, 14, None),
    "5f426e8e83768fb2f10ccff9738e672076502c95": (ND67_PDF, 8, None),
    "2b8fff2dad3236908f31e5ca41c538d186fe5e1e": (ND67_PDF, 8, None),
    "b5465e53c36e96a9adee370e669b8b84f3dc7575": (ND67_PDF, 8, None),
    "ba94c828597d2ea8fb830eff5a225e3c1738e0bf": (ND67_PDF, 8, None),
})
ND151_SOURCE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents/ND-151-2024-PART1.md"
MANUAL_DEPENDENCY_UNIT = "ef4f70d60ae84a77a166bb09228a7ce0dc46d6e1"

# Dependencies are exact, source-bound chunk IDs in the same legal article.
DEPENDENCIES = {
    "f0260268d1c86f90d1cf21c18d8b4012178b8587": ["ND-176-2024::dieu_2::khoan_1::diem_a::0004"],
    "0666cef4c19df3cd0ad67a7eb8074aa19ef3d3c8": ["ND-176-2024::dieu_2::khoan_1::diem_b::0005"],
    "0e94e18acab3623a744c1eef5c52e31320d320dc": ["LAW-TTATGTDB-2024-P2::dieu_36::khoan_2::diem_c::0117", "LAW-TTATGTDB-2024-P2::dieu_36::khoan_2::diem_d::0118"],
    "e60207b25bd7b0338b2ec7aa72e95f12b33edc0f": ["LAW-TTATGTDB-2024-P2::dieu_38::khoan_1::diem_d::0140"],
    "6f95ee90dee3f07d6836ec1c47f1c75501f4da9e": [
        "ND-156-2024::dieu_6::khoan_1::0023",
        "ND-156-2024::dieu_6::khoan_2::0024",
    ],
    "3125d1fc27ed5354165ab570882809805dd08617": [
        "ND-156-2024::dieu_7::khoan_1::0027",
        "ND-156-2024::dieu_8::khoan_1::0030",
    ],
    "e111b53020b845bb12f9f93fa7c48f320825bf35": [
        "ND-156-2024::dieu_9::khoan_2::0034",
    ],
    "3afb21fa3f402336f29c2574ef09792ba524052d": [
        "LAW-TTATGTDB-2024-P2::dieu_38::khoan_2::diem_a::0142",
    ],
    "68122d24daf363779af2375f654fbd7294a60830": [
        "LAW-TTATGTDB-2024-P2::dieu_38::khoan_1::diem_c::0139",
    ],
    "b0edfb658f8f9bba216039fb5753dcd5faff923f": [
        "LAW-TTATGTDB-2024-P2::dieu_38::khoan_2::diem_b::0143",
    ],
    "33c24d2a71a122a407b7c147cfe573dd663e04fd": [
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_d::0093",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_dd::0094",
    ],
    "56bac36914dd1f889ac46525ffa29d2c1255e947": [
        "LAW-DUONGBO-2024::dieu_54::khoan_3::diem_a::0523",
    ],
    "74dc22747d4193a29e1ebc7f85d552f7cc03739a": [
        "LAW-DUONGBO-2024::dieu_54::khoan_2::0522",
        "LAW-DUONGBO-2024::dieu_54::khoan_3::diem_a::0523",
        "LAW-DUONGBO-2024::dieu_54::khoan_3::diem_b::0524",
        "LAW-DUONGBO-2024::dieu_54::khoan_3::diem_c::0525",
    ],
    "c951072047288f008aa4c1a64793d313bef68a52": [
        "LAW-DUONGBO-2024::dieu_54::khoan_4::diem_a::0527",
    ],
    "090a69393e491968b12a0545c3b4bbd63d334e6e": [
        "LAW-DUONGBO-2024::dieu_54::khoan_5::diem_a::0531",
        "LAW-DUONGBO-2024::dieu_54::khoan_5::diem_b::0532",
        "LAW-DUONGBO-2024::dieu_54::khoan_5::diem_c::0533",
    ],
    "082e7f0a4f0e3c7a5c85e9f44c6d66b0447f145f": [
        "LAW-DUONGBO-2024::dieu_83::0738",
    ],
    "1a93478ce01071ee0448cc3991a4c9e998846975": [
        "LAW-DUONGBO-2024::dieu_83::0738",
    ],
    "31bd01b1bd083504b9f084639dad9fda433e8f78": [
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_3::diem_a::0377",
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_3::diem_b::0378",
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_3::diem_c::0379",
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_3::diem_d::0380",
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_3::diem_dd::0381",
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_3::diem_e::0382",
        "LAW-TTATGTDB-2024-P2::dieu_60::khoan_4::0383",
    ],
    "18ecb3bb38bb7de3a2617c43bf1f42ce63003a1d": ["LAW-TTATGTDB-2024-P2::dieu_60::khoan_2::0376"],
    "d6f5308c41a8f916048cbd150987fb6f50ce45d9": ["LAW-TTATGTDB-2024-P2::dieu_60::khoan_4::0383"],
    "71c216a4e32d47a6af1aa3527bbc28b0775a4ad3": ["LAW-TTATGTDB-2024-P2::dieu_68::khoan_1::0463"],
    "da828548a71dc2e0f1abbb05fc752fd117372c40": ["LAW-TTATGTDB-2024-P2::dieu_68::khoan_1::0463"],
    "bcd9d74ed82ab9d24580ad6f775e32c2225c1d97": [
        "LAW-TTATGTDB-2024-P2::dieu_80::khoan_1::diem_a::0539",
        "LAW-TTATGTDB-2024-P2::dieu_80::khoan_2::diem_a::0542",
    ],
    "a3253d55637fd128e590b8c138452dd6a695b315": [
        "LAW-TTATGTDB-2024-P2::dieu_80::khoan_1::diem_a::0539",
        "LAW-TTATGTDB-2024-P2::dieu_80::khoan_2::diem_a::0542",
    ],
    "025c0ed63a0de5d9fe3aff5df0ba1a394dddd3ac": [
        "ND-151-2024-PART1::dieu_11::khoan_1::diem_a::0082",
        "ND-151-2024-PART1::dieu_11::khoan_2::diem_a::0085",
    ],
    "4a8d2626114e1ec3bf48f75f51c4081b42e56136": ["ND-151-2024-PART1::dieu_11::khoan_2::diem_a::0085"],
    "31612787712e03a5174edb4670b905d128f1d132": [
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_a::0090",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_b::0091",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_c::0092",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_e::0095",
    ],
    "e5583f0d35f662888a61454f09aff081e09a4783": [
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_a::0090",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_b::0091",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_c::0092",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_e::0095",
    ],
    "b83ae657195935cef875e1ca1f2373f1751ec29a": [
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_a::0090",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_b::0091",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_c::0092",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_e::0095",
    ],
    "644e2b2505e9d6d073add452731f129029a2ce90": [
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_a::0090",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_b::0091",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_c::0092",
        "LAW-TTATGTDB-2024-P2::dieu_34::khoan_2::diem_e::0095",
    ],
 
}
DEPENDENCIES.update({
    "58611b8a567521bd22ea5d0a457320016223f6f5": ["ND-218-2026-PART1::dieu_23::khoan_1::0165"],
    "de17eadfdd8acdfa7e30010a1c3b83802b65f0e8": ["ND-218-2026-PART1::dieu_23::khoan_1::0165"],
})
LOCATOR_BODIES = {
    "LAW-DUONGBO-2024::dieu_83::coverage_batch_1|sourcebody:b0bb1c0ffa147a041c79298b",
    "ND-156-2024::dieu_10::coverage_batch_1|sourcebody:49aeac8247b97d05b1e46ea4",
    ND156_ART9_3_LOCATOR,
    ND158_ART29_HEADING,
    ND184_ART27_HEADING,
    ND176_ART7_HEADING,
}
DEPENDENCY_BODY = "LAW-DUONGBO-2024::dieu_83::coverage_batch_1|sourcebody:998707cd7748cba27789c760"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(text: str) -> str:
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    return re.sub(r"\s+", " ", text).strip()


def evidence_quotes(text: str, source_text: str, label: str) -> list[str]:
    """Return exact contiguous source fragments; never bridge omitted source text."""
    source_norm = normalize(source_text)
    pieces = [piece.strip() for piece in re.split(r"\n\s*\n", text) if normalize(piece)]
    quotes = []
    for piece in pieces:
        cleaned = re.sub(r"<!--.*?-->", " ", piece, flags=re.S).strip()
        if normalize(cleaned) in source_norm:
            quotes.append(cleaned)
            continue
        # A page marker can split a source passage inside one packet paragraph.
        fragments = [part.strip() for part in re.split(r"<!--.*?-->", piece, flags=re.S) if normalize(part)]
        if fragments and all(normalize(part) in source_norm for part in fragments):
            quotes.extend(fragments)
            continue
        raise AssertionError((label, "no exact source match", cleaned[:180]))
    assert quotes, (label, "empty evidence")
    return quotes


def verdict_reason(unit_id: str) -> str:
    reasons = {
        "d9a271385a81d893ab285c605ac9951cc5026f44": "The fact attaches the phrase 'according to law' to the beneficiary entitlement, but the source attaches it to the authority's duty to resolve compensation. Unsupported as phrased; keep the body in gap status for a separate fact revision.",
        "d6b759833ce131085769861f282624486ae2cda3": "The source applies database-wide requirements to all information, then lists the violator fields. This fact narrows that rule to only the violator-information item. Unsupported until a fact revision restores the source scope.",
        "5e83adc94567f33a4214001daa1e259765923fbf": "The source applies database-wide requirements to all information, then lists vehicle fields. This fact attaches that general rule only to the vehicle-information item. Unsupported until a fact revision restores the source scope.",
        "7ce98ab9aeeb1f634b664783e2199e901db964b8": "This unit is attached to Article 21(1)(e), whose source concerns failure to register under point b clause 2 Article 38. The fact instead describes cancellation for disqualification under clause 3 Article 15, matching the separate Article 21(1)(g) body/unit 8670d46d83ead4efdb90b24f955f641e86309d9f. Unsupported for this body mapping; keep the point (e) body as a gap rather than borrow adjacent evidence.",
        "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37": "The fact adds 'at the same time' between identifying the sole registrant as winner and sending the notice. The source says the winner is identified and receives the notice before the auction time; it does not assert simultaneity. Unsupported as phrased; revise the fact to preserve only the sequence and deadline stated in the source.",
        "17b4a50e857e530d2c2bfa37bce72d4ebe784358": "The source gives a one-working-day deadline for extending the permit, but the separate refusal sentence only requires a written, reasoned reply and states no deadline. Unsupported as phrased.",
        "db8d42ebc6d536ca9ae479e0097d2c9dd621558a": "The source gives a one-day deadline for carrying out the extension, but the separate refusal sentence only requires a written, reasoned reply and states no deadline. Unsupported as phrased.",
    }
    return reasons.get(unit_id, "The proposition matches the source clause. Referenced content was checked against exact source passages. This is source-relative only, not current-law or TRAIN approval.")


def resolve_source(source_md: str) -> Path:
    raw = Path(source_md)
    candidates = [raw] if raw.is_absolute() else [SOURCE_ROOT / raw, ROOT / raw]
    return next((path for path in candidates if path.is_file()), candidates[0])


def main() -> None:
    all_packets = [json.loads(line) for line in PACKETS.read_text(encoding="utf-8").splitlines() if line.strip()]
    packets = [item for item in all_packets if item["batch"] in BATCHES]
    bindings = [json.loads(line) for line in BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    scope_bindings = [json.loads(line) for line in SCOPE_BINDINGS.read_text(encoding="utf-8").splitlines() if line.strip()]
    chunk_text = {}
    chunk_source = {}
    source_paths = {}
    used_source_paths = set()
    all_bindings = [*bindings, *scope_bindings]
    for row in all_bindings:
        for record in row.get("source_records", []):
            cid = record.get("chunk_id")
            if cid:
                chunk_text[cid] = row.get("quote") or row.get("text", "")
                source_path = resolve_source(record["source_md"])
                chunk_source[cid] = source_path
                if source_path.is_file():
                    source_paths[str(source_path)] = source_path
    for line in CHUNK_CATALOG.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        cid = record.get("chunk_id")
        if cid and cid not in chunk_text:
            chunk_text[cid] = record.get("text") or record.get("enriched_text", "")
            if record.get("source_md"):
                source_path = resolve_source(record["source_md"])
                chunk_source[cid] = source_path
                if source_path.is_file():
                    source_paths[str(source_path)] = source_path

    decisions, body_decisions = [], []
    for packet in packets:
      for body in packet["bodies"]:
        assert hashlib.sha256(body["body"].encode("utf-8")).hexdigest() == body["body_sha256"]
        paragraph = body["body"]
        if "|sourcebody:" in body["id"]:
            source_unit_id = "sourcebody:" + body["id"].split("|sourcebody:", 1)[1]
        else:
            source_unit_id = body["id"].split("|", 1)[1]
        binding = next((row for row in all_bindings if (row.get("canonical_family") == body["canonical_family"] or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == body["canonical_family"]) and row.get("source_unit_id") == source_unit_id), None)
        direct_record = binding["source_records"][0] if binding and binding.get("source_records") else None
        direct_chunk = direct_record.get("chunk_id") if direct_record else None
        direct_source = chunk_source[direct_chunk] if direct_chunk else (resolve_source(direct_record["source_md"]) if direct_record and direct_record.get("source_md") else None)
        source_span_evidence = None
        if direct_source and direct_record and direct_record.get("span_start") is not None:
            direct_text = direct_source.read_text(encoding="utf-8")
            assert sha(direct_source) == direct_record.get("source_file_sha256"), body["id"]
            span = direct_text[direct_record["span_start"]:direct_record["span_end"]]
            assert hashlib.sha256(span.encode("utf-8")).hexdigest() == direct_record.get("exact_source_span_sha256"), body["id"]
            source_span_evidence = {"source_md": str(direct_source), "source_file_sha256": direct_record["source_file_sha256"], "span_start": direct_record["span_start"], "span_end": direct_record["span_end"], "exact_source_span_sha256": direct_record["exact_source_span_sha256"]}
        source_norm = normalize(direct_source.read_text(encoding="utf-8")) if direct_source else ""
        if direct_source:
            used_source_paths.add(direct_source)
        direct_quotes = evidence_quotes(paragraph, direct_source.read_text(encoding="utf-8"), body["id"]) if direct_source and body["id"] not in LOCATOR_BODIES else []
        if body["id"] in LOCATOR_BODIES | {DEPENDENCY_BODY, ND176_ART7_4_DEP}:
            body_decisions.append({
                "body_id": body["id"], "body_sha256": body["body_sha256"],
                "verdict": "excluded_locator" if body["id"] in LOCATOR_BODIES else "excluded_dependency",
                "reviewer": "Codex /root (manual source-grounded review)",
                "reason": LOCATOR_REASONS.get(body["id"], "Residual duty points to other inspection law without identifying the incorporated rules; retain as a dependency, not a standalone trainable fact."),
                **({"official_pdf_evidence": {"source_pdf": str(ND176_PDF if body["id"] in {ND176_ART7_4_DEP, ND176_ART7_HEADING} else ND184_PDF), "pdf_sha256": sha(ND176_PDF if body["id"] in {ND176_ART7_4_DEP, ND176_ART7_HEADING} else ND184_PDF), "page": 5 if body["id"] in {ND176_ART7_4_DEP, ND176_ART7_HEADING} else 45, "quote": re.sub(r"^##\s+", "", paragraph) if body["id"] == ND176_ART7_HEADING else paragraph.split("\n\n# ", 1)[0] if body["id"] == ND176_ART7_4_DEP else paragraph, "review_method": "Codex visual check of rendered source PDF page"}} if body["id"] in {ND176_ART7_4_DEP, ND176_ART7_HEADING, ND184_ART27_HEADING} else {}),
                **({"dependency_evidence": [{"chunk_id": None, "source_locator": "ND-176-2024 Article 7 clause 4; generic legal reference, no specific incorporated provision identified in this packet", "quote": paragraph.split("\n\n# ", 1)[0], "source_md": str(direct_source)}]} if body["id"] == ND176_ART7_4_DEP else {}),
                "train_admitted": False,
            })
            continue
        if not body["units"] and body["id"] == ND184_ART27_4C_DEP:
            target_quotes = [
                {"chunk_id": None, "source_locator": "Nghị định 151/2024/NĐ-CP, Điều 12 khoản 1 điểm a; PDF in page 12", "quote": "a) Cơ sở dữ liệu quốc gia về dân cư;", "source_md": str(ND151_REVIEW_SOURCE), "pdf_source": str(ND151_PDF), "pdf_sha256": sha(ND151_PDF), "pdf_page": 12},
                {"chunk_id": None, "source_locator": "Nghị định 151/2024/NĐ-CP, Điều 12 khoản 1 điểm đ; PDF in page 13", "quote": "đ) Cơ sở dữ liệu khác có liên quan đến trật tự, an toàn giao thông đường bộ.", "source_md": str(ND151_REVIEW_SOURCE), "pdf_source": str(ND151_PDF), "pdf_sha256": sha(ND151_PDF), "pdf_page": 13},
            ]
            assert ND151_REVIEW_SOURCE.is_file()
            dep_text = ND151_REVIEW_SOURCE.read_text(encoding="utf-8")
            assert all(normalize(item["quote"]) in normalize(dep_text) for item in target_quotes)
            used_source_paths.add(ND151_REVIEW_SOURCE)
            body_decisions.append({
                "body_id": body["id"], "body_sha256": body["body_sha256"],
                "verdict": "excluded_dependency",
                "reviewer": "Codex /root (manual source-grounded review)",
                "reason": LOCATOR_REASONS[body["id"]],
                "official_pdf_evidence": {"source_pdf": str(ND184_PDF), "pdf_sha256": sha(ND184_PDF), "page": 46, "quote": "c) Cơ sở dữ liệu quy định tại điểm a, điểm đ khoản 1 Điều này.", "review_method": "Codex visual check of signed Nghị định 184 page 46; target definitions visually checked in signed Nghị định 151 pages 12-13"},
                "dependency_evidence": target_quotes,
                "train_admitted": False,
            })
            continue
        if not body["units"] and body["id"] == EMPTY_DEPENDENCY_BODY:
            target_text = chunk_text[EMPTY_DEPENDENCY_CHUNK]
            target_quote = target_text.split("\n\n")[-1]
            target_source = chunk_source[EMPTY_DEPENDENCY_CHUNK]
            assert normalize(target_quote) in normalize(target_source.read_text(encoding="utf-8"))
            used_source_paths.add(target_source)
            body_decisions.append({
                "body_id": body["id"], "body_sha256": body["body_sha256"],
                "verdict": "excluded_dependency",
                "reviewer": "Codex /root (manual source-grounded review)",
                "reason": "This item is only a cross-reference to vehicle information in Article 11 clause 2 point a. The target is recorded exactly below; do not count this locator as a separate fact or omit the dependency when using the target content.",
                "dependency_evidence": [{"chunk_id": EMPTY_DEPENDENCY_CHUNK, "quote": target_quote, "source_md": str(target_source)}],
                "train_admitted": False,
            })
            continue
        if not body["units"] and body["id"] in EMPTY_GAP_BODIES:
            body_decisions.append({
                "body_id": body["id"], "body_sha256": body["body_sha256"],
                "verdict": "gap",
                "reviewer": "Codex /root (manual source-grounded review)",
                "reason": EMPTY_GAP_REASONS[body["id"]],
                "official_pdf_evidence": ({"source_pdf": str(EMPTY_GAP_PDFS[body["id"]]), "pdf_sha256": sha(EMPTY_GAP_PDFS[body["id"]]), "page": EMPTY_GAP_PDF_PAGES[body["id"]], "quote": body["body"], "review_method": "Codex visual check of rendered source PDF page"} if body["id"] in EMPTY_GAP_PDF_PAGES else None),
                "train_admitted": False,
            })
            continue
        assert direct_chunk is not None or direct_source is not None, body["id"]
        has_unsupported_unit = False
        for unit in body["units"]:
            uid = unit["id"]
            unsupported = uid in UNSUPPORTED_UNITS
            has_unsupported_unit = has_unsupported_unit or unsupported
            deps = []
            for cid in DEPENDENCIES.get(uid, []):
                text = chunk_text[cid]
                quote = text.split("\n\n")[-1]
                context = text.split("\n\n")[0] if "\n\n" in text else ""
                dep_source = normalize(chunk_source[cid].read_text(encoding="utf-8"))
                used_source_paths.add(chunk_source[cid])
                assert quote and normalize(quote) in dep_source, (uid, cid)
                if context:
                    assert normalize(context) in dep_source, (uid, cid, "context")
                deps.append({"chunk_id": cid, "context_quote": context or None, "quote": quote, "source_md": str(chunk_source[cid])})
            if uid == MANUAL_DEPENDENCY_UNIT:
                source = ND151_SOURCE.read_text(encoding="utf-8")
                lines = source.splitlines()
                article10 = next(i for i, line in enumerate(lines) if re.match(r"^\D+10\.", line))
                start_line = next(i for i in range(article10 + 1, len(lines)) if lines[i].startswith("3. "))
                end_line = next(i for i in range(start_line + 1, len(lines)) if re.match(r"^\D+11\.", lines[i]))
                quote = "\n".join(lines[start_line:end_line]).strip()
                assert all(normalize(part) in normalize(source) for part in re.split(r"<!--.*?-->", quote, flags=re.S) if normalize(part))
                used_source_paths.add(ND151_SOURCE)
                deps.append({"chunk_id": None, "source_locator": "Ngh? ??nh 151/2024/N?-CP, ?i?u 10 kho?n 3", "quote": quote, "source_md": str(ND151_SOURCE)})
            headings = body.get("heading_context", [])
            for heading in headings:
                assert normalize(heading) in source_norm, (uid, heading)
            pdf_evidence = None
            if uid in PDF_EVIDENCE:
                pdf_path, pdf_page, pdf_quote = PDF_EVIDENCE[uid]
                if pdf_quote is None:
                    pdf_quote = paragraph
                pdf_evidence = {"source_pdf": str(pdf_path), "pdf_sha256": sha(pdf_path), "page": pdf_page,
                                "quote": pdf_quote, "review_method": "Codex visual check of rendered source PDF page"}
                if uid in PDF_PAGE_SPANS:
                    pdf_evidence["pages"] = PDF_PAGE_SPANS[uid]
            decisions.append({
                "unit_id": uid,
                "body_id": body["id"],
                "body_sha256": body["body_sha256"],
                "fact": unit["fact"],
                "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "unsupported" if unsupported else "supported",
                "reviewer": "Codex /root (manual source-grounded review)",
            "direct_evidence": {"chunk_id": direct_chunk, "quotes": direct_quotes, "source_md": str(direct_source), "source_span": source_span_evidence},
                "official_pdf_evidence": pdf_evidence,
                "heading_context_evidence": headings,
                "dependency_evidence": deps,
                "reason": verdict_reason(uid),
                "train_admitted": False,
                "dataset_promotion": False,
            })
        body_decisions.append({
            "body_id": body["id"],
            "body_sha256": body["body_sha256"],
            "verdict": "gap" if has_unsupported_unit else "complete_local",
            "reviewer": "Codex /root (manual source-grounded review)",
            "reason": "At least one fact in this body is not supported as phrased; keep the body out of promotion until a fact-revision is authored and rejudged." if has_unsupported_unit else "The normative clause is represented by its atomic fact; any cross-reference used in that fact has separate exact source evidence.",
            "train_admitted": False,
        })

    result = {
        "schema": "codex-source-coverage-review-v1",
        "review_revision": "semantic-remaining-v41-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)),
        "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(packet["batch"]): packet["packet_sha256"] for packet in packets},
        "bindings_path": str(BINDINGS.relative_to(ROOT)),
        "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)),
        "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(path): sha(path) for path in used_source_paths},
        "source_location": "ND-218-2026 Article 31, ND-236-2026 Articles 17-18, and ND-67-2023 Article 12 (batches 63-64); one historical PDF evidence-path correction for ND-158-2024 Article 44",
        "evidence_corrections_applied": str((OUT / "evidence-corrections-v39.json").relative_to(ROOT)),
        "evidence_corrections_sha256": sha(OUT / "evidence-corrections-v39.json"),
        "reviewer": "Codex /root (manual source-grounded review)",
        "batches": BATCHES,
        "unit_count": len(decisions),
        "body_count": len(body_decisions),
        "unit_verdicts": dict(Counter(x["verdict"] for x in decisions)),
        "body_verdicts": {name: sum(x["verdict"] == name for x in body_decisions) for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": decisions,
        "bodies": body_decisions,
        "train_admitted": False,
        "dataset_promotion": False,
        "limitations": [
            "The V39 evidence-path correction changes only the ND-158 Article 44 gap's PDF provenance; its gap verdict and coverage counts are unchanged. Both the original V39 review and the correction are retained.",
            "Reviewed ND-218 Article 31 at signed PDF printed page 33; ND-236 Articles 17-18 at printed page 14; and ND-67 Article 12 at printed page 8. These are page-bounded checks, not whole-document approval or current-law conclusions.",
            "The review is bounded to the pinned source text and chunk bindings; it does not verify legal force/current validity, whole-corpus coverage, split safety, or TRAIN readiness.",
        ],
    }
    out = OUT / "batches-063-064-review.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    progress = json.loads(BASE_PROGRESS.read_text(encoding="utf-8"))
    progress["as_of"] = "2026-11-01"
    coverage = progress["coverage"]
    evidence_corrections_path = OUT / "evidence-corrections-v39.json"
    evidence_corrections = json.loads(evidence_corrections_path.read_text(encoding="utf-8"))
    assert evidence_corrections["correction_count"] == 1
    assert evidence_corrections["corrections"][0]["verdict_unchanged"] == "gap"
    assert evidence_corrections["corrections"][0]["coverage_counts_changed"] is False
    progress["source_evidence_metadata_corrections_v1"] = {
        "correction_count": 1,
        "artifact": str(evidence_corrections_path.relative_to(ROOT)),
        "reviewer": "Codex /root (manual source-provenance audit)",
        "verdicts_changed": 0,
        "coverage_counts_changed": False,
    }
    unit_counts = Counter(x["verdict"] for x in decisions)
    body_counts = Counter(x["verdict"] for x in body_decisions)
    coverage["supported_units"] += unit_counts["supported"]
    coverage["unsupported"] += unit_counts["unsupported"]
    coverage["reviewed_units"] += len(decisions)
    coverage["unreviewed_units"] -= len(decisions)
    coverage["complete_local_bodies"] += body_counts["complete_local"]
    coverage["gap_bodies"] = coverage.get("gap_bodies", 0) + body_counts["gap"]
    coverage["excluded_bodies"] += body_counts["excluded_locator"]
    coverage["excluded_dependency_bodies"] = coverage.get("excluded_dependency_bodies", 0) + body_counts["excluded_dependency"]
    coverage["unreviewed_bodies"] -= len(body_decisions)
    progress["source_coverage_manual_codex_v3"] = {
        "batches": BATCHES,
        "bodies_reviewed": len(body_decisions),
        "units_reviewed": len(decisions),
        "reviewer": "Codex /root (manual source-grounded review)",
        "review_artifact": str(out.relative_to(ROOT)),
        "train_admitted": False,
        "dataset_promotion": False,
    }
    progress["provider_route"] = {
        "decision": "user_requested_codex_only_no_9router",
        "requests_in_this_review": 0,
        "prior_gemini_silent_attempts_are_quota_evidence": False,
    }
    progress["next_action"] = "Continue source-grounded Codex review at v10 batch 65. Keep all reviewed units outside TRAIN. PDF review remains page-bounded; ND-166 and ND-176 source editions are not globally approved. After the bounded 613-unit scope is reviewed, reconcile the whole-corpus denominator, pending controller dispositions, protected split, independent validation/test, and TRAIN-readiness gate."
    progress["coverage"] = coverage
    progress["coverage"]["supported_percent_of_bounded_units"] = round(coverage["supported_units"] / coverage["bounded_units"] * 100, 2)
    progress["coverage"]["reviewed_percent_of_bounded_units"] = round(coverage["reviewed_units"] / coverage["bounded_units"] * 100, 2)
    progress["coverage"]["unreviewed_percent_of_bounded_units"] = round(coverage["unreviewed_units"] / coverage["bounded_units"] * 100, 2)
    progress["coverage"]["complete_local_percent_of_bodies"] = round(coverage["complete_local_bodies"] / coverage["bodies"] * 100, 2)
    progress_path = OUT / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1",
        "review_revision": "semantic-remaining-v41-codex",
        "inputs": {
            str(PACKETS.relative_to(ROOT)): sha(PACKETS),
            str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
            str(V40_REVIEW.relative_to(ROOT)): sha(V40_REVIEW),
            str(V40_MANIFEST.relative_to(ROOT)): sha(V40_MANIFEST),
            str(evidence_corrections_path.relative_to(ROOT)): sha(evidence_corrections_path),
            str(BINDINGS.relative_to(ROOT)): sha(BINDINGS),
            str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
            str(CHUNK_CATALOG): sha(CHUNK_CATALOG),
            str(ND151_PDF): sha(ND151_PDF),
            str(ND151_REVIEW_SOURCE): sha(ND151_REVIEW_SOURCE),
            str(ND156_PDF): sha(ND156_PDF),
            str(ND158_PDF): sha(ND158_PDF),
            str(ND166_PDF): sha(ND166_PDF),
            str(ND176_PDF): sha(ND176_PDF),
            str(ND184_PDF): sha(ND184_PDF),
            str(ND218_PDF): sha(ND218_PDF),
            str(ND236_PDF): sha(ND236_PDF),
            str(ND67_PDF): sha(ND67_PDF),
            **{str(path): sha(path) for path in used_source_paths},
        },
        "outputs": {
            out.name: sha(out),
            evidence_corrections_path.name: sha(evidence_corrections_path),
            progress_path.name: sha(progress_path),
            Path(__file__).name: sha(Path(__file__)),
            "verify_v41.py": sha(OUT / "verify_v41.py"),
        },
        "provider_calls": 0,
        "reviewer": "Codex /root (manual source-grounded review)",
        "train_admitted": False,
    }
    manifest_path = OUT / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(out), "progress": str(progress_path), "batches": BATCHES, "bodies": len(body_decisions), "units": len(decisions), "supported": unit_counts["supported"], "unsupported": unit_counts["unsupported"], "source_documents": len(used_source_paths)}))


if __name__ == "__main__":
    main()
