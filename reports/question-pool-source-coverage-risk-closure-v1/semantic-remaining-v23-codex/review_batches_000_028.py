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
BASE_PROGRESS = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v10/root-progress-audit-v1.json"
BATCHES = list(range(29))
UNSUPPORTED_UNITS = {"d9a271385a81d893ab285c605ac9951cc5026f44", "d6b759833ce131085769861f282624486ae2cda3", "5e83adc94567f33a4214001daa1e259765923fbf", "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37"}
EMPTY_DEPENDENCY_BODY = "ND-151-2024::dieu_11::coverage_batch_1|sourcebody:7323357c87fe9548401461de"
EMPTY_GAP_BODY = "LAW-TTATGTDB-2024::dieu_83::coverage_batch_2|sourcebody:039cd98659a7535b396666c0"
EMPTY_DEPENDENCY_CHUNK = "ND-151-2024-PART1::dieu_11::khoan_2::diem_a::0085"
CHUNK_CATALOG = SOURCE_ROOT / "data/laws/workspace_v2/build/candidate/corpus_v1_chunks.jsonl"
ND151_PDF = SOURCE_ROOT / "data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-151-2024.pdf"
ND156_PDF = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v6/raw/nd-156-2024/156-nd.signed.pdf"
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
}
ND151_SOURCE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/train-source-edition-v3/documents/ND-151-2024-PART1.md"
MANUAL_DEPENDENCY_UNIT = "ef4f70d60ae84a77a166bb09228a7ce0dc46d6e1"

# Dependencies are exact, source-bound chunk IDs in the same legal article.
DEPENDENCIES = {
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

LOCATOR_BODIES = {
    "LAW-DUONGBO-2024::dieu_83::coverage_batch_1|sourcebody:b0bb1c0ffa147a041c79298b",
    "ND-156-2024::dieu_10::coverage_batch_1|sourcebody:49aeac8247b97d05b1e46ea4",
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
        "f39e982d5d36e4d3e274a57f5d3f5c7a4aceeb37": "The fact adds 'at the same time' between identifying the sole registrant as winner and sending the notice. The source says the winner is identified and receives the notice before the auction time; it does not assert simultaneity. Unsupported as phrased; revise the fact to preserve only the sequence and deadline stated in the source.",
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
        suffix = body["id"].split("|sourcebody:", 1)[1]
        source_unit_id = "sourcebody:" + suffix
        binding = next((row for row in all_bindings if (row.get("canonical_family") == body["canonical_family"] or re.split(r"::coverage_batch_\d+", row.get("packet_id", ""), maxsplit=1)[0] == body["canonical_family"]) and row.get("source_unit_id") == source_unit_id), None)
        direct_chunk = binding["source_records"][0]["chunk_id"] if binding and binding.get("source_records") else None
        direct_source = chunk_source[direct_chunk] if direct_chunk else None
        source_norm = normalize(direct_source.read_text(encoding="utf-8")) if direct_source else ""
        if direct_source:
            used_source_paths.add(direct_source)
        direct_quotes = evidence_quotes(paragraph, direct_source.read_text(encoding="utf-8"), body["id"]) if direct_source and body["id"] not in LOCATOR_BODIES else []
        if body["id"] in LOCATOR_BODIES | {DEPENDENCY_BODY}:
            body_decisions.append({
                "body_id": body["id"], "body_sha256": body["body_sha256"],
                "verdict": "excluded_locator" if body["id"] in LOCATOR_BODIES else "excluded_dependency",
                "reviewer": "Codex /root (manual source-grounded review)",
                "reason": "Article heading and introductory enumeration phrase; no standalone normative fact is asserted here." if body["id"] in LOCATOR_BODIES else "Residual duty points to other inspection law without identifying the incorporated rules; retain as a dependency, not a standalone trainable fact.",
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
        if not body["units"] and body["id"] == EMPTY_GAP_BODY:
            body_decisions.append({
                "body_id": body["id"], "body_sha256": body["body_sha256"],
                "verdict": "gap",
                "reviewer": "Codex /root (manual source-grounded review)",
                "reason": "The clause is a normative catch-all ('other activities' under laws and treaties) but has no atomic fact unit in this bounded packet. Keep as an authoring/coverage gap; do not silently claim the body is represented.",
                "train_admitted": False,
            })
            continue
        assert direct_chunk is not None, body["id"]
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
                pdf_evidence = {"source_pdf": str(pdf_path), "pdf_sha256": sha(pdf_path), "page": pdf_page,
                                "quote": pdf_quote, "review_method": "Codex visual check of rendered source PDF page"}
            decisions.append({
                "unit_id": uid,
                "body_id": body["id"],
                "body_sha256": body["body_sha256"],
                "fact": unit["fact"],
                "fact_sha256": hashlib.sha256(unit["fact"].encode("utf-8")).hexdigest(),
                "verdict": "unsupported" if unsupported else "supported",
                "reviewer": "Codex /root (manual source-grounded review)",
            "direct_evidence": {"chunk_id": direct_chunk, "quotes": direct_quotes, "source_md": str(chunk_source[direct_chunk])},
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
        "review_revision": "semantic-remaining-v23-codex",
        "input_packet": str(PACKETS.relative_to(ROOT)),
        "input_packet_sha256": sha(PACKETS),
        "packet_hashes": {str(packet["batch"]): packet["packet_sha256"] for packet in packets},
        "bindings_path": str(BINDINGS.relative_to(ROOT)),
        "bindings_sha256": sha(BINDINGS),
        "scope_bindings_path": str(SCOPE_BINDINGS.relative_to(ROOT)),
        "scope_bindings_sha256": sha(SCOPE_BINDINGS),
        "source_documents": {str(path): sha(path) for path in used_source_paths},
        "source_location": "LAW-DUONGBO-2024.md Articles 54, 64, 71, and 83; LAW-TTATGTDB-2024-P1.md Articles 3, 6, 8, 60, 68, 80, and 83; ND-151-2024 Articles 11, 13, 26, and 38; ND-156-2024 Articles 1, 10-15; LAW-TTATGTDB-2024-P2.md Articles 34, 47, and 49",
        "reviewer": "Codex /root (manual source-grounded review)",
        "batches": BATCHES,
        "unit_count": len(decisions),
        "body_count": len(body_decisions),
        "unit_verdicts": dict(Counter(x["verdict"] for x in decisions)),
        "body_verdicts": {name: sum(x["verdict"] == name for x in body_decisions) for name in ("complete_local", "gap", "excluded_locator", "excluded_dependency")},
        "units": decisions,
        "bodies": body_decisions,
        "limitations": [
            "Only batches 0-28 have been reviewed in this derivative revision. The ND-156-2024 source Markdown is an unapproved OCR overlay; the selected propositions in this review were visually checked against the pinned PDF pages 1 and 4-7 only. This does not admit the document or other pages to TRAIN.",
            "The review is bounded to the pinned source text and chunk bindings; it does not verify legal force/current validity, whole-corpus coverage, split safety, or TRAIN readiness.",
        ],
    }
    out = OUT / "batches-000-028-review.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    progress = json.loads(BASE_PROGRESS.read_text(encoding="utf-8"))
    progress["as_of"] = "2026-11-01"
    coverage = progress["coverage"]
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
    progress["next_action"] = "Continue source-grounded Codex review of v10 batch 29 onward. Resolve Article 83/ND-151 reference gaps through separate fact revisions or explicit exclusions; repair/rejudge unsupported facts in batches 9 and 18, plus the new simultaneity wording issue in batch 27, before any promotion. Keep all reviewed units outside TRAIN. The reviewed ND-156-2024 passages are limited to the hash-pinned PDF pages cited in each evidence record; other pages remain unverified. After the bounded 613-unit scope is reviewed, reconcile the whole-corpus denominator, 178 pending controller dispositions, protected split, independent validation/test, and TRAIN-readiness gate."
    progress["coverage"] = coverage
    progress["coverage"]["supported_percent_of_bounded_units"] = round(coverage["supported_units"] / coverage["bounded_units"] * 100, 2)
    progress["coverage"]["reviewed_percent_of_bounded_units"] = round(coverage["reviewed_units"] / coverage["bounded_units"] * 100, 2)
    progress["coverage"]["unreviewed_percent_of_bounded_units"] = round(coverage["unreviewed_units"] / coverage["bounded_units"] * 100, 2)
    progress["coverage"]["complete_local_percent_of_bodies"] = round(coverage["complete_local_bodies"] / coverage["bodies"] * 100, 2)
    progress_path = OUT / "root-progress-audit-v1.json"
    progress_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "codex-source-coverage-review-manifest-v1",
        "review_revision": "semantic-remaining-v23-codex",
        "inputs": {
            str(PACKETS.relative_to(ROOT)): sha(PACKETS),
            str(BASE_PROGRESS.relative_to(ROOT)): sha(BASE_PROGRESS),
            str(BINDINGS.relative_to(ROOT)): sha(BINDINGS),
            str(SCOPE_BINDINGS.relative_to(ROOT)): sha(SCOPE_BINDINGS),
            str(CHUNK_CATALOG): sha(CHUNK_CATALOG),
            str(ND151_PDF): sha(ND151_PDF),
            str(ND156_PDF): sha(ND156_PDF),
            **{str(path): sha(path) for path in used_source_paths},
        },
        "outputs": {
            out.name: sha(out),
            progress_path.name: sha(progress_path),
            Path(__file__).name: sha(Path(__file__)),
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


