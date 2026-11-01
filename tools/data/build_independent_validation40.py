"""Build Codex-reviewed, source-relative single-intent validation cases.

The definitions below are authored against the pinned source excerpts. This is
an independent validation edition, never an automatic TRAIN promotion.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
from pathlib import Path

from tools.data.question_pool_train_v1_independent_validation import (
    validate_independent_validation_cases,
)

ROOT = Path(__file__).resolve().parents[2]
UNIVERSE = ROOT / "reports/question-pool-train-v1-independent-validation-universe-v1"
CORPUS = Path("C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl")
OUT = ROOT / "reports/question-pool-train-v1-independent-validation40-v2"

# Exact selected chunk, natural query, supported fact, semantic topic.
DEFINITIONS = [
    ("LAW-DUONGBO-2024::dieu_10::khoan_1::0073", "Cấp kỹ thuật của đường bộ phải được xác định trong hồ sơ nào?", "Cấp kỹ thuật của đường bộ phải được xác định trong dự án đầu tư xây dựng đường bộ.", "road_design"),
    ("LAW-DUONGBO-2024::dieu_12::khoan_3::0089", "Theo Luật Đường bộ 2024, tỷ lệ đất dành cho giao thông trên đất xây dựng đô thị nằm trong khoảng bao nhiêu?", "Tỷ lệ đất dành cho giao thông trên đất xây dựng đô thị đạt từ 11% đến 26%, phù hợp với tiêu chuẩn của từng loại đô thị.", "urban_road_land"),
    ("LAW-DUONGBO-2024::dieu_27::khoan_3::diem_c::0292", "Thông tin tải trọng và khổ giới hạn của đường chuyên dùng có giao thông công cộng được cung cấp cho cơ quan nào để công bố?", "Người quản lý, sử dụng đường chuyên dùng cung cấp thông tin cho Ủy ban nhân dân cấp tỉnh để công bố.", "road_load_limit"),
    ("LAW-DUONGBO-2024::dieu_31::khoan_2::0333", "Hạng mục đường bộ đã hoàn thành có phải được nghiệm thu trước khi bàn giao đưa vào khai thác không?", "Hạng mục phải hoàn thành và được nghiệm thu theo quy định trước khi bàn giao đưa vào khai thác, sử dụng.", "road_handover"),
    ("LAW-DUONGBO-2024::dieu_39::khoan_4::diem_c::0425", "Công trình kiểm soát tải trọng xe được dùng để đánh giá tác động của những đại lượng nào lên an toàn đường bộ?", "Công trình kiểm soát tải trọng xe được dùng để thu thập, phân tích, đánh giá tác động của tải trọng trục xe và khối lượng toàn bộ của xe đến an toàn công trình, an toàn giao thông đường bộ.", "vehicle_weight_control"),
    ("LAW-DUONGBO-2024::dieu_40::khoan_2::0430", "Hệ thống quản lý giao thông thông minh có kết nối, chia sẻ dữ liệu với trung tâm chỉ huy giao thông không?", "Hệ thống quản lý giao thông thông minh được kết nối, chia sẻ dữ liệu với trung tâm chỉ huy giao thông và cơ quan, tổ chức có liên quan.", "intelligent_transport"),
    ("LAW-DUONGBO-2024::dieu_54::khoan_5::diem_c::0533", "Đơn vị bảo trì cao tốc phải gửi thông tin tình hình giao thông và sự cố công trình cho những bên nào?", "Thông tin được cung cấp cho trung tâm quản lý, điều hành giao thông tuyến cao tốc, Cảnh sát giao thông và người quản lý, sử dụng đường cao tốc.", "expressway_information"),
    ("LAW-DUONGBO-2024::dieu_64::khoan_2::diem_a::0626", "Người thuê vận tải hàng hóa bằng ô tô phải cung cấp giấy tờ hàng hóa cho bên vận tải vào lúc nào?", "Người thuê vận tải phải có đầy đủ giấy tờ hợp pháp về hàng hóa và cung cấp cho người kinh doanh vận tải trước khi thực hiện vận chuyển.", "freight_customer_duties"),
    ("LAW-DUONGBO-2024::dieu_66::khoan_3::0636", "Tổ chức có được dùng xe bốn bánh có gắn động cơ để vận tải nội bộ không?", "Tổ chức được sử dụng xe bốn bánh có gắn động cơ để vận tải nội bộ và phải tuân thủ pháp luật về trật tự, an toàn giao thông đường bộ.", "internal_transport"),
    ("LAW-DUONGBO-2024::dieu_67::khoan_1::0638", "Vận tải đa phương thức có đường bộ phải dùng ít nhất bao nhiêu phương thức vận tải?", "Việc vận tải hàng hóa phải dùng ít nhất 02 phương thức, có phương thức đường bộ, trên cơ sở hợp đồng vận tải đa phương thức.", "multimodal_freight"),
    ("LAW-DUONGBO-2024::dieu_69::khoan_3::0655", "Ô tô cứu thương vận tải người bệnh phải lắp những thiết bị giám sát nào?", "Phải lắp thiết bị giám sát hành trình và thiết bị ghi nhận hình ảnh người lái xe theo quy định.", "ambulance_equipment"),
    ("LAW-DUONGBO-2024::dieu_71::0661", "Dịch vụ cứu hộ giao thông đường bộ có thuộc dịch vụ hỗ trợ vận tải đường bộ không?", "Dịch vụ cứu hộ giao thông đường bộ là một loại dịch vụ hỗ trợ vận tải đường bộ.", "transport_support"),
    ("LAW-DUONGBO-2024::dieu_72::khoan_7::0674", "Theo Luật Đường bộ 2024, bến xe khách phải được bố trí ổn định tại khu vực nào?", "Bến xe khách phải được bố trí ổn định tại khu vực đầu mối kết nối giao thông.", "bus_station_planning"),
    ("LAW-DUONGBO-2024::dieu_74::khoan_2::0690", "Đại lý vận tải hàng hóa có được trực tiếp điều hành phương tiện, người lái xe hoặc quyết định giá cước không?", "Phạm vi dịch vụ đại lý vận tải hàng hóa loại trừ trực tiếp điều hành phương tiện, người lái xe và quyết định giá cước vận tải.", "freight_agency"),
    ("LAW-DUONGBO-2024::dieu_75::khoan_3::0696", "Có được đón trả khách tại đại lý bán vé nằm ngoài bến xe khách không?", "Không được tổ chức đón, trả khách tại địa điểm đại lý bán vé, trừ khi đại lý được đặt tại bến xe khách.", "ticket_agency"),
    ("LAW-DUONGBO-2024::dieu_76::khoan_2::0699", "Đơn vị làm dịch vụ thu gom hàng và kho bãi phải bảo quản hàng theo quy định của ai?", "Đơn vị phải bảo quản hàng hóa theo quy định của chủ hàng.", "freight_storage"),
    ("LAW-DUONGBO-2024::dieu_77::khoan_2::0703", "Khối lượng hàng được xếp lên phương tiện bị giới hạn theo giấy tờ nào?", "Không được vượt khối lượng hàng hóa chuyên chở cho phép tham gia giao thông ghi trong giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường.", "cargo_loading"),
    ("LAW-DUONGBO-2024::dieu_79::khoan_1::diem_a::0716", "Về việc thành lập, đơn vị kinh doanh cứu hộ giao thông đường bộ phải tuân theo những pháp luật nào?", "Tổ chức, cá nhân kinh doanh dịch vụ cứu hộ phải được thành lập theo pháp luật về doanh nghiệp, pháp luật về hợp tác xã.", "road_rescue_business"),
    ("LAW-DUONGBO-2024::dieu_82::khoan_3::0736", "Các bộ và cơ quan ngang bộ phối hợp với bộ nào để quản lý nhà nước về hoạt động đường bộ theo Luật Đường bộ 2024?", "Trong phạm vi nhiệm vụ, quyền hạn, các bộ và cơ quan ngang bộ chủ trì, phối hợp với Bộ Giao thông vận tải.", "road_state_management"),
    ("LAW-DUONGBO-2024::dieu_9::khoan_3::0067", "Đường gom có chức năng gì trong việc kết nối đường nội bộ với đường chính?", "Đường gom gom hệ thống đường giao thông nội bộ và các đường khác vào đường chính hoặc đường nhánh trước khi đấu nối vào đường chính.", "road_classification"),
    ("LAW-TTATGTDB-2024-P1::dieu_16::khoan_2::0172", "Có được lùi xe trên đường một chiều không?", "Không được lùi xe ở đường một chiều.", "reversing"),
    ("LAW-TTATGTDB-2024-P1::dieu_17::khoan_1::0174", "Hai xe ngược chiều tránh nhau trên đường không chia hai chiều riêng biệt phải đi về bên nào?", "Người điều khiển phải giảm tốc độ và cho xe đi về bên phải theo chiều xe chạy của mình.", "oncoming_vehicles"),
    ("LAW-TTATGTDB-2024-P1::dieu_19::khoan_2::0202", "Trước khi mở cửa ô tô cần quan sát những phía nào?", "Phải quan sát phía trước, phía sau và bên phía mở cửa xe, chỉ mở cửa khi thấy an toàn.", "vehicle_door_safety"),
    ("LAW-TTATGTDB-2024-P2::dieu_24::khoan_3::0005", "Xe hỏng nằm trên đường ngang đường sắt không di chuyển ngay được thì người có mặt phải làm gì?", "Phải ngay lập tức báo hiệu để dừng tàu và thực hiện các biện pháp bảo đảm an toàn.", "railway_crossing"),
    ("LAW-TTATGTDB-2024-P2::dieu_28::khoan_1::diem_a::0032", "Trường hợp đưa người bị nạn đi cấp cứu có được chở người trên thùng ô tô chở hàng không?", "Chở người bị nạn đi cấp cứu là một trường hợp được phép chở người trên thùng xe ô tô chở hàng.", "people_on_cargo_truck"),
    ("LAW-TTATGTDB-2024-P2::dieu_32::khoan_1::0059", "Dẫn dắt vật nuôi trên đường bộ thì phải cho vật nuôi đi ở phía nào?", "Phải cho vật nuôi đi sát mép đường bên phải.", "animals_on_road"),
    ("LAW-TTATGTDB-2024-P2::dieu_44::khoan_4::0214", "Xe ô tô chở vật liệu xây dựng, phế thải rời phải che phủ thế nào khi đi trên đường phố?", "Xe phải được che phủ kín, không để rơi vãi trên đường phố.", "construction_waste_truck"),
    ("LAW-TTATGTDB-2024-P2::dieu_47::khoan_1::diem_e::0244", "Chở hàng nhô ra trước và sau xe mô tô vào ban ngày phải có báo hiệu gì?", "Ban ngày phải có báo hiệu màu đỏ tại điểm đầu và điểm cuối cùng của hàng hóa.", "motorcycle_cargo_signals"),
    ("LAW-TTATGTDB-2024-P2::dieu_48::khoan_1::diem_a::0247", "Xe bốn bánh có gắn động cơ chở khách hoặc hàng có phải đăng ký và gắn biển số không?", "Xe phải được cấp chứng nhận đăng ký xe và gắn biển số xe.", "four_wheel_registration"),
    ("LAW-TTATGTDB-2024-P2::dieu_49::khoan_1::diem_dd::0256", "Chở hàng rời trên ô tô thì chiều cao hàng phải thấp hơn mép trên thành thùng tối thiểu bao nhiêu?", "Chiều cao tối đa của hàng hóa phải thấp hơn mép trên thành thùng xe tối thiểu 10 cm.", "loose_cargo_height"),
    ("LAW-TTATGTDB-2024-P2::dieu_50::khoan_2::diem_b::0264", "Trong quá trình vận chuyển thực phẩm tươi sống có phải tuân thủ quy định phòng dịch và vệ sinh môi trường không?", "Phải chấp hành quy định về vệ sinh dịch tễ, phòng dịch và bảo đảm vệ sinh môi trường.", "fresh_food_transport"),
    ("LAW-TTATGTDB-2024-P2::dieu_85::khoan_3::diem_a::0588", "Quỹ giảm thiểu thiệt hại tai nạn giao thông đường bộ có được chi hỗ trợ người đưa nạn nhân đi cấp cứu không?", "Quỹ được chi hỗ trợ tổ chức, cá nhân giúp đỡ, cứu chữa, đưa người bị tai nạn giao thông đường bộ đi cấp cứu.", "accident_support_fund"),
    ("ND-165-2024::dieu_63::khoan_2::0629", "Người được cấp dữ liệu đường bộ có được tự cung cấp dữ liệu đó cho bên thứ ba không?", "Không được cung cấp cho bên thứ ba, trừ khi được cơ quan quản lý cơ sở dữ liệu đường bộ có thẩm quyền đồng ý.", "road_data_sharing"),
    ("ND-166-2024::dieu_17::khoan_2::diem_a::0146", "Cơ sở đăng kiểm dự định ngừng hoạt động liên tục từ 30 ngày đến 12 tháng phải báo trước bao lâu?", "Phải thông báo bằng văn bản cho Sở Giao thông vận tải địa phương và Cục Đăng kiểm Việt Nam trước thời điểm ngừng hoạt động 30 ngày, nêu rõ lý do và thời gian ngừng.", "inspection_suspension"),
    ("ND-166-2024::dieu_7::khoan_1::0047", "Khu vực kiểm định khí thải xe máy của cơ sở cố định cần diện tích tối thiểu bao nhiêu cho một phương tiện đo?", "Diện tích tối thiểu là 15 m² tương ứng với 01 phương tiện đo khí thải.", "emissions_facility_area"),
    ("ND-166-2024::dieu_21::0161", "Theo Nghị định 166/2024, bộ nào tổ chức thực hiện kiểm định, hiệu chuẩn phương tiện đo dùng trong kiểm định xe?", "Bộ Khoa học và Công nghệ tổ chức thực hiện kiểm định, hiệu chuẩn phương tiện đo theo quy định pháp luật về đo lường.", "inspection_metrology"),
    ("TT-11-2024-BGTVT::dieu_1::0002", "Thông tư 11/2024/TT-BGTVT có quy định giá dịch vụ in lại Giấy chứng nhận và Tem kiểm định xe cơ giới không?", "Phạm vi Thông tư bao gồm mức giá dịch vụ in lại Giấy chứng nhận kiểm định và Tem kiểm định đối với xe cơ giới.", "inspection_service_price_scope"),
    ("TT-40-2025-BXD::dieu_4::khoan_2::0020", "Cơ sở đăng kiểm có trách nhiệm công khai giá dịch vụ kiểm định như thế nào?", "Cơ sở phải kê khai, niêm yết, công khai thông tin về giá dịch vụ kiểm định theo pháp luật về giá.", "inspection_price_disclosure"),
    ("TT-47-2024-BGTVT::dieu_19::khoan_2::0139", "Theo Thông tư 47/2024, báo cáo công tác kiểm định có phải thống kê tỷ lệ xe không đạt ở lần kiểm tra thứ nhất không?", "Phải thống kê tỷ lệ phương tiện không đạt tiêu chuẩn ở lần kiểm tra thứ nhất và tính tỷ lệ không đạt theo các hệ thống của xe.", "inspection_reporting"),
    ("ND-238-2026::dieu_16::0106", "Theo nội dung sửa khoản 2 Điều 46 tại Nghị định 238/2026, công chức và viên chức đang thi hành công vụ có thẩm quyền lập biên bản vi phạm hành chính không?", "Công chức, viên chức đang thi hành công vụ, nhiệm vụ có thẩm quyền lập biên bản vi phạm hành chính đối với các hành vi vi phạm.", "amendment_enforcement_authority"),
]


def readjl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build() -> dict:
    if OUT.exists():
        raise RuntimeError("immutable_output_exists_use_new_revision")
    manifest = json.loads((UNIVERSE / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["outputs"].items():
        if sha(UNIVERSE / name) != expected:
            raise RuntimeError(f"candidate_universe_hash_mismatch:{name}")
    if sha(CORPUS) != manifest["inputs"]["corpus-v1-chunks"]:
        raise RuntimeError("corpus_hash_mismatch")
    families = readjl(UNIVERSE / "candidate-families.jsonl")
    family_by_chunk = {cid: family for family in families for cid in family["chunk_ids"]}
    chunks = {row["chunk_id"]: row for row in readjl(CORPUS)}
    components = {f["canonical_family"]: f["component_families"] for f in families}
    allowed = {f["canonical_family"] for f in families}
    forbidden = {"::".join(cid.split("::")[:2]).replace("-P1::", "::").replace("-P2::", "::") for cid in chunks} - allowed
    lineage = Path(os.environ["TEMP"]) / "gp-train-v1-v2-lineage"
    forbidden_queries = set()
    input_hashes = {"corpus": sha(CORPUS), "universe_manifest": sha(UNIVERSE / "manifest.json"),
        "prior_case_manifest": sha(ROOT / "reports/question-pool-train-v1-independent-validation40-v1/manifest.json")}
    for split in ("train", "validation"):
        path = lineage / f"{split}.jsonl"
        if sha(path) != manifest["inputs"][f"old-v2-{split}-jsonl"]:
            raise RuntimeError(f"old_lineage_hash_mismatch:{split}")
        forbidden_queries.update(r.get("query", "") for r in readjl(path))
        input_hashes[f"old_v2_{split}"] = sha(path)
    # New TRAIN queries also stay disjoint. Test/Gold content is never read.
    for name in ("train.jsonl", "validation.jsonl"):
        path = ROOT / "reports/question-pool-train-v1-dataset-v1" / name
        if path.exists():
            forbidden_queries.update(r.get("query", "") for r in readjl(path))
            input_hashes[f"current_{name}"] = sha(path)
    cases = []
    for index, (cid, query, fact, topic) in enumerate(DEFINITIONS, 1):
        source = chunks[cid]
        family = family_by_chunk[cid]
        text = source["text"]
        cases.append({
            "schema": "question-pool-train-v1-validation-case-v1",
            "case_id": f"independent40_{index:02d}", "query": query,
            "intent": "lookup_rule", "topic": topic, "style": "natural_language_direct",
            "domain": "road_traffic_law", "reasoning_type": "single_hop", "difficulty": "easy",
            "required_facts": [{"text": fact, "source_quote": text, "supported_by": [cid]}],
            "relevant_chunk_ids": [cid], "expected_citations": [cid],
            "expected_doc_ids": [source["doc_id"]],
            "source_bindings": [{
                "chunk_id": cid, "doc_id": source["doc_id"],
                "canonical_family": family["canonical_family"],
                "relation_component_id": family["component_id"],
                "source_content_hash": source["content_hash"],
                "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "page_start": source["page_start"], "page_end": source["page_end"],
            }],
            "domain_reviewed": True, "source_reviewed": True,
            "review_scope": "Exact pinned corpus excerpt, query/fact entailment and source domain; whole-PDF fidelity not recertified",
            "semantic_review_reason": "Single-intent query; required fact is supported by the exact visible source excerpt; no unresolved cross-reference needed for this fact.",
            "source_eval_scope": "source-relative retrieval; legal validity not certified",
            "reviewer": "Codex", "provider_calls": 0,
        })
    gate = validate_independent_validation_cases(cases, chunks_by_id=chunks,
        component_by_family=components, forbidden_families=forbidden,
        forbidden_queries=forbidden_queries)
    gate.update({"reviewer": "Codex", "question_count": len(cases),
        "case_design": "40 direct single-intent source-relative questions; not a representative full-domain benchmark",
        "source_family_independence": "Inherited from hash-verified frozen candidate universe, relative to verified old-v2 train/validation and current protected registries",
        "semantic_dedup_limit": "Exact normalized query matching plus article-component isolation; no guarantee against all semantic similarity",
        "positive_labels": "One manually source-supported positive per case; other candidates remain unlabeled, never assumed negative",
        "whole_pdf_fidelity_recertified": False, "legal_validity_certified": False,
        "train_promoted": False, "old_model_v2_test_opened": False,
        "revision_reason": "Read-only independent Codex review found case04 query broader than its required fact; narrowed query to acceptance requirement. Prior v1 remains immutable and is superseded."})
    OUT.mkdir(parents=True)
    (OUT / "validation.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in cases), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps(gate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    rows = []
    for case in cases:
        binding = case["source_bindings"][0]
        rows.append("<article><h2>" + html.escape(case["case_id"]) + "</h2><p>" + html.escape(case["query"]) + "</p><p><b>Đáp án cần tìm:</b> " + html.escape(case["required_facts"][0]["text"]) + "</p><p>" + html.escape(binding["doc_id"]) + " · trang PDF " + str(binding["page_start"]) + "</p><details><summary>Trích nguyên văn nguồn</summary><pre>" + html.escape(case["required_facts"][0]["source_quote"]) + "</pre></details></article>")
    (OUT / "review.html").write_text('<!doctype html><html lang="vi"><meta charset="utf-8"><title>40 câu validation độc lập</title><style>body{font:17px system-ui;max-width:1000px;margin:32px auto;padding:16px;background:#f5f7fa;color:#152635}article{background:white;padding:24px;border:1px solid #ddd;border-radius:12px;margin:16px 0}h2{font-size:18px}pre{white-space:pre-wrap;line-height:1.7;font:inherit}</style><h1>40 câu validation độc lập</h1><p>Codex duyệt theo nguồn corpus đã khóa. Không chứng nhận hiệu lực hiện hành hoặc đại diện toàn miền. Các đoạn ứng viên khác chưa được gán negative.</p>' + "".join(rows) + '</html>', encoding="utf-8")
    output_manifest = {"schema": "independent-validation40-manifest-v1", "inputs": input_hashes,
        "outputs": {name: sha(OUT / name) for name in ("validation.jsonl", "summary.json", "review.html")},
        "provider_calls": 0, "test_contents_opened": False}
    (OUT / "manifest.json").write_text(json.dumps(output_manifest, indent=2) + "\n", encoding="utf-8")
    return gate


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
