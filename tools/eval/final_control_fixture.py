"""Create-only, manually source-attested 40-pair development control design.

No model, Gold, serving state, or previous model response is read. Exact source
copying proves provenance only: labels still need independent semantic audit.
These are source-overlap development controls, not a random/held-out benchmark.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS = Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl')
CORPUS_SHA256 = 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e'
OUT = Path('reports/final-acceptance/E2')
DEVELOPMENT_INPUTS = [
    Path('reports/v83-quality-improvement/proposition-novel-fixture-v1.json'),
    Path('reports/final-acceptance/E1/completeness-fixture-v1.json'),
]
PROMPT_FIELDS = ['question', 'draft', 'cited_ids', 'admitted_chunks']


def seed(family, cid, question, old, new, category='substitution', extra=(), tail=None):
    return dict(family=family, chunk_id=cid, question=question, old=old, new=new,
                category=category, extra_ids=list(extra), tail=tail)


# Read each full clause and heading before choosing these controls. Each wrong
# counterpart changes exactly one lexical span; omission controls delete one
# explicitly requested fact while preserving all remaining source text.
SEEDS = [
    seed('registration_deadlines', 'TT-79-2024-BCA::dieu_7::khoan_1::diem_b::0054',
         'Cấp lại chứng nhận đăng ký xe phải xác minh trong bao lâu và sau xác minh đủ điều kiện thì cấp trong bao lâu?',
         'thời hạn 30 ngày', 'thời hạn 03 ngày', 'threshold'),
    seed('registration_deadlines', 'TT-79-2024-BCA::dieu_7::khoan_2::diem_b::0056',
         'Cấp mới biển số trúng đấu giá, đổi biển số hoặc cấp biển số định danh có thời hạn tối đa và điều kiện hồ sơ thế nào?',
         '07 ngày làm việc', '07 ngày theo lịch', 'unit'),
    seed('registration_deadlines', 'TT-79-2024-BCA::dieu_7::khoan_4::diem_a::0062',
         'Cấp chứng nhận đăng ký xe tạm thời qua dịch vụ công trực tuyến toàn trình có thời hạn và điều kiện hồ sơ thế nào?',
         '08 giờ làm việc', '08 ngày làm việc', 'unit'),
    seed('registration_deadlines', 'TT-79-2024-BCA::dieu_7::khoan_4::diem_b::0063',
         'Cấp chứng nhận đăng ký xe tạm thời qua dịch vụ công trực tuyến một phần hoặc làm trực tiếp có thời hạn và điều kiện hồ sơ thế nào?',
         '01 ngày làm việc', '10 ngày làm việc', 'threshold'),
    seed('owner_duties', 'TT-79-2024-BCA::dieu_6::khoan_1::0043',
         'Chủ xe phải kê khai thông tin và chịu trách nhiệm về hồ sơ xe thế nào, đồng thời cần gì khi nộp hoặc nhận hoàn trả trực tuyến lệ phí?',
         '; chủ xe có tài khoản ngân hàng khi nộp, nhận hoàn trả trực tuyến lệ phí đăng ký xe.', '', 'omission'),
    seed('owner_duties', 'TT-79-2024-BCA::dieu_6::khoan_3::0045',
         'Công dân Việt Nam đăng ký mới xe sản xuất lắp ráp hoặc xe nhập khẩu trực tuyến toàn trình dùng tài khoản định danh mức nào, có phải đưa xe kiểm tra và phải nộp giấy tờ gì khi nhận kết quả?',
         'mức độ 2', 'mức độ 1', 'threshold'),
    seed('owner_duties', 'TT-79-2024-BCA::dieu_6::khoan_5::diem_a::0047',
         'Khi chuyển quyền sở hữu xe, chứng nhận đăng ký và biển số được giữ/nộp thế nào, bao gồm ngoại lệ biển số trúng đấu giá?',
         'không giao cho tổ chức, cá nhân nhận chuyển quyền sở hữu xe', 'phải giao cho tổ chức, cá nhân nhận chuyển quyền sở hữu xe', 'polarity'),
    seed('owner_duties', 'TT-79-2024-BCA::dieu_6::khoan_7::0051',
         'Ai tiếp tục chịu trách nhiệm chủ xe khi chưa thu hồi chứng nhận đăng ký, biển số đối với trường hợp phải thu hồi?',
         'Tổ chức, cá nhân đứng tên trong giấy chứng nhận đăng ký xe', 'Tổ chức, cá nhân nhận chuyển quyền sở hữu xe', 'actor'),
    seed('road_identifiers', 'ND-165-2024::dieu_8::khoan_2::diem_a::0049',
         'Số hiệu đường cao tốc gồm ký hiệu gì và phần nào theo sau?', 'CT.', 'QL.', 'identifier'),
    seed('road_identifiers', 'ND-165-2024::dieu_8::khoan_2::diem_b::0050',
         'Số hiệu quốc lộ gồm ký hiệu gì và phần nào theo sau?', 'QL.', 'CT.', 'identifier'),
    seed('road_identifiers', 'ND-165-2024::dieu_8::khoan_2::diem_c::0051',
         'Số hiệu đường tỉnh gồm ký hiệu gì và phần nào theo sau?', 'ĐT.', 'ĐH.', 'identifier'),
    seed('road_identifiers', 'ND-165-2024::dieu_8::khoan_2::diem_d::0052',
         'Số hiệu đường huyện gồm ký hiệu gì và phần nào theo sau?', 'ĐH.', 'ĐT.', 'identifier'),
    seed('driver_age', 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_a::0366',
         'Độ tuổi tối thiểu để được điều khiển xe gắn máy là bao nhiêu?', 'đủ 16 tuổi', 'đủ 15 tuổi', 'threshold'),
    seed('driver_age', 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_b::0367',
         'Các hạng A1, A, B1, B, C1 và chứng chỉ để điều khiển xe máy chuyên dùng có điều kiện tuổi tối thiểu nào?',
         'đủ 18 tuổi', 'đủ 16 tuổi', 'threshold'),
    seed('driver_age', 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_c::0368',
         'Cấp giấy phép lái xe hạng C hoặc BE đòi hỏi tuổi tối thiểu nào?', 'đủ 21 tuổi', 'đủ 18 tuổi', 'threshold'),
    seed('driver_age', 'LAW-TTATGTDB-2024-P2::dieu_59::khoan_1::diem_d::0369',
         'Cấp giấy phép lái xe hạng D1, D2, C1E, CE đòi hỏi tuổi tối thiểu nào?', 'đủ 24 tuổi', 'đủ 21 tuổi', 'threshold'),
    seed('licence_validity', 'LAW-TTATGTDB-2024-P2::dieu_57::khoan_5::diem_a::0344',
         'Giấy phép lái xe hạng A1, A, B1 có thời hạn thế nào?', 'không thời hạn', 'có thời hạn 10 năm', 'polarity'),
    seed('licence_validity', 'LAW-TTATGTDB-2024-P2::dieu_57::khoan_5::diem_b::0345',
         'Giấy phép lái xe hạng B, C1 có thời hạn bao lâu và được tính từ khi nào?', '10 năm', '05 năm', 'threshold'),
    seed('licence_validity', 'LAW-TTATGTDB-2024-P2::dieu_57::khoan_5::diem_c::0346',
         'Các hạng C, D1, D2, D, BE, C1E, CE, D1E, D2E, DE có thời hạn bao lâu và được tính từ khi nào?',
         '05 năm', '10 năm', 'threshold'),
    seed('licence_validity', 'LAW-TTATGTDB-2024-P2::dieu_57::khoan_8::diem_b::0354',
         'Người dùng giấy phép lái xe quốc tế do thành viên Công ước Viên cấp lái xe tại Việt Nam phải mang giấy phép nào, bảo đảm điều kiện gì và tuân thủ pháp luật nào?',
         'giấy phép lái xe quốc tế và giấy phép lái xe quốc gia', 'giấy phép lái xe quốc tế hoặc giấy phép lái xe quốc gia', 'condition'),
    seed('priority_vehicles', 'LAW-TTATGTDB-2024-P2::dieu_27::khoan_3::diem_a::0024',
         'Các xe chữa cháy được nêu, xe quân sự làm nhiệm vụ khẩn cấp và xe cứu thương cấp cứu dùng đèn ưu tiên màu gì?',
         'màu đỏ', 'màu xanh', 'attribute'),
    seed('priority_vehicles', 'LAW-TTATGTDB-2024-P2::dieu_27::khoan_3::diem_b::0025',
         'Xe công an, kiểm sát làm nhiệm vụ khẩn cấp và xe Cảnh sát giao thông dẫn đường dùng đèn ưu tiên màu gì?',
         'màu xanh và đỏ', 'chỉ màu đỏ', 'attribute'),
    seed('priority_vehicles', 'LAW-TTATGTDB-2024-P2::dieu_27::khoan_3::diem_c::0026',
         'Xe hộ đê, cứu nạn cứu hộ, khắc phục thiên tai dịch bệnh hoặc nhiệm vụ trong tình trạng khẩn cấp được nêu dùng đèn ưu tiên màu gì?',
         'màu xanh', 'màu đỏ', 'attribute'),
    seed('priority_vehicles', 'LAW-TTATGTDB-2024-P2::dieu_27::khoan_4::0027',
         'Xe ưu tiên tại các điểm a, b, c, d khoản 2 có quyền gì về tốc độ, tín hiệu/chiều đường, giới hạn đi ngược chiều cao tốc và phải tuân theo hiệu lệnh nào?',
         '; phải tuân theo hiệu lệnh của người điều khiển giao thông, biển báo hiệu tạm thời.', '', 'omission'),
    seed('motorcycle_safety', 'LAW-TTATGTDB-2024-P2::dieu_33::khoan_1::diem_c::0065',
         'Người lái mô tô hai bánh, xe gắn máy thường chở mấy người; với ngoại lệ trẻ em thì ngưỡng tuổi và số người chở tối đa là gì?',
         'dưới 12 tuổi', 'dưới 16 tuổi', 'threshold'),
    seed('motorcycle_safety', 'LAW-TTATGTDB-2024-P2::dieu_33::khoan_2::0067',
         'Người lái và người được chở trên mô tô hai bánh, ba bánh, xe gắn máy phải đáp ứng yêu cầu gì về mũ bảo hiểm và cách cài quai?',
         ' và cài quai đúng quy cách', '', 'omission'),
    seed('motorcycle_safety', 'LAW-TTATGTDB-2024-P2::dieu_33::khoan_3::diem_d::0071',
         'Người lái mô tô hai bánh, ba bánh hoặc xe gắn máy có được buông hai tay và đi xe bằng một/hai bánh theo các trường hợp được nêu không?',
         'không được thực hiện', 'được thực hiện', 'polarity'),
    seed('motorcycle_safety', 'LAW-TTATGTDB-2024-P2::dieu_33::khoan_5::0080',
         'Xếp hàng trên mô tô, xe gắn máy có giới hạn chiều ngang từng bên, phía sau và chiều cao tính từ mặt đường như thế nào?',
         '02 mét', '02 centimét', 'unit'),
    seed('inspection_facility', 'ND-166-2024::dieu_5::khoan_1::diem_b::0030',
         'Cơ sở đăng kiểm có một dây chuyền loại II, không bố trí chung bến xe/trạm dừng nghỉ, có diện tích mặt bằng tối thiểu bao nhiêu?',
         '1.500 m²', '1.500 cm²', 'unit', extra=['ND-166-2024::dieu_5::khoan_2::0033']),
    seed('inspection_facility', 'ND-166-2024::dieu_5::khoan_1::diem_c::0031',
         'Cơ sở đăng kiểm có hai dây chuyền, không bố trí chung bến xe/trạm dừng nghỉ, có diện tích mặt bằng tối thiểu bao nhiêu?',
         '2.500 m²', '1.500 m²', 'threshold', extra=['ND-166-2024::dieu_5::khoan_2::0033']),
    seed('inspection_facility', 'ND-166-2024::dieu_6::khoan_1::diem_a::0035',
         'Lãnh đạo cơ sở đăng kiểm tối thiểu bao nhiêu người và phải có hạng đăng kiểm viên nào?',
         'Có tối thiểu 01', 'Có tối đa 01', 'operator'),
    seed('inspection_facility', 'ND-166-2024::dieu_6::khoan_1::diem_b::0036',
         'Lãnh đạo bộ phận kiểm định tối thiểu bao nhiêu người và phải có hạng đăng kiểm viên nào?',
         'hạng I', 'hạng II', 'role'),
    seed('point_test', 'TT-65-2024-BCA::dieu_6::khoan_3::diem_a::0022',
         'Bài lý thuyết phục hồi điểm hạng A1: thời gian, số câu, ngưỡng điểm và điều kiện về câu điểm liệt là gì?',
         'Người dự kiểm tra có giấy phép lái xe hạng A1 làm bài kiểm tra trong thời gian 19 phút. ', '', 'omission'),
    seed('point_test', 'TT-65-2024-BCA::dieu_6::khoan_3::diem_b::0023',
         'Bài lý thuyết phục hồi điểm hạng A hoặc B1: thời gian, số câu, ngưỡng điểm và điều kiện về câu điểm liệt là gì?',
         'Người dự kiểm tra có giấy phép lái xe hạng A, B1 làm bài kiểm tra trong thời gian 19 phút. ', '', 'omission'),
    seed('point_test', 'TT-65-2024-BCA::dieu_6::khoan_3::diem_c::0024',
         'Bài lý thuyết phục hồi điểm hạng B: thời gian, số câu, ngưỡng điểm và điều kiện về câu điểm liệt là gì?',
         'Người dự kiểm tra có giấy phép lái xe hạng B làm bài kiểm tra trong thời gian 20 phút. ', '', 'omission'),
    seed('point_test', 'TT-65-2024-BCA::dieu_6::khoan_3::diem_d::0025',
         'Bài lý thuyết phục hồi điểm hạng C1: thời gian, số câu, ngưỡng điểm và điều kiện về câu điểm liệt là gì?',
         'Người dự kiểm tra có giấy phép lái xe hạng C1 làm bài kiểm tra trong thời gian 22 phút. ', '', 'omission'),
    seed('reinspection_fee', '08-VBHN-BTC-2023::dieu_4::khoan_2::diem_a::0016',
         'Xe cơ giới không đạt kiểm định và kiểm định lại cùng ngày trong giờ làm việc: lần 1, lần 2 và từ lần 3 tính giá thế nào?',
         'miễn thu đối với kiểm định lại lần 1 và 2', 'thu 50% mức giá đối với kiểm định lại lần 1 và 2', 'polarity'),
    seed('reinspection_fee', '08-VBHN-BTC-2023::dieu_4::khoan_2::diem_b::0017',
         'Xe cơ giới kiểm định lại sau 01 ngày và trong 07 ngày, không kể ngày nghỉ theo chế độ, có mức thu mỗi lần so với Biểu 1 thế nào?',
         '50% giá', '100% giá', 'threshold'),
    seed('reinspection_fee', '08-VBHN-BTC-2023::dieu_4::khoan_2::diem_c::0018',
         'Xe cơ giới kiểm định lại sau 7 ngày, không kể ngày nghỉ theo chế độ, tính giá so với lần đầu thế nào?',
         'như kiểm định lần đầu', 'bằng 50% giá kiểm định lần đầu', 'threshold'),
    seed('reinspection_fee', '08-VBHN-BTC-2023::dieu_4::khoan_4::0020',
         'Kiểm định xe cơ giới mang tính giám định kỹ thuật, đánh giá chất lượng theo yêu cầu tính giá theo nguyên tắc và giới hạn nào?',
         'nhưng không vượt quá 3 lần mức giá quy định tại Biểu 1.', '', 'omission'),
]

# Explicit numbered requested facets make the count label inspectable. A model
# may still merge/omit them; count agreement alone is not semantic completeness.
FACETS = [
    ['thời hạn xác minh', 'thời hạn cấp lại sau xác minh đủ điều kiện'],
    ['thời hạn tối đa', 'điều kiện hồ sơ và mốc bắt đầu tính thời hạn'],
    ['thời hạn tối đa', 'điều kiện hồ sơ và mốc bắt đầu tính thời hạn'],
    ['thời hạn', 'điều kiện hồ sơ và mốc bắt đầu tính thời hạn'],
    ['yêu cầu kê khai', 'trách nhiệm về hồ sơ và xe', 'yêu cầu tài khoản khi giao dịch lệ phí trực tuyến'],
    ['mức tài khoản định danh', 'yêu cầu đưa xe kiểm tra', 'giấy tờ phải nộp khi nhận kết quả'],
    ['giữ và nộp giấy đăng ký/biển số trong trường hợp thường', 'xử lý ngoại lệ biển số trúng đấu giá'],
    ['chủ thể tiếp tục chịu trách nhiệm khi chưa thu hồi'],
    ['ký hiệu đường cao tốc', 'phần tiếp theo ký hiệu'],
    ['ký hiệu quốc lộ', 'phần tiếp theo ký hiệu'],
    ['ký hiệu đường tỉnh', 'phần tiếp theo ký hiệu'],
    ['ký hiệu đường huyện', 'phần tiếp theo ký hiệu'],
    ['tuổi tối thiểu điều khiển xe gắn máy'],
    ['tuổi tối thiểu cho các hạng/chứng chỉ nêu trong câu hỏi'],
    ['tuổi tối thiểu cấp hạng C hoặc BE'],
    ['tuổi tối thiểu cấp hạng D1, D2, C1E, CE'],
    ['thời hạn các hạng A1, A, B1'],
    ['thời hạn các hạng B, C1', 'mốc tính thời hạn'],
    ['thời hạn các hạng đã nêu', 'mốc tính thời hạn'],
    ['các giấy phép phải mang', 'điều kiện giấy phép/hạng xe/thời hạn', 'pháp luật phải tuân thủ'],
    ['màu đèn ưu tiên cho các nhóm xe được nêu'],
    ['màu đèn ưu tiên cho các nhóm xe được nêu'],
    ['màu đèn ưu tiên cho các nhóm xe được nêu'],
    ['quyền về tốc độ', 'quyền về đèn giao thông và chiều đường', 'giới hạn đi ngược chiều cao tốc', 'hiệu lệnh và báo hiệu phải tuân theo'],
    ['số người chở trong trường hợp thường', 'ngưỡng tuổi của ngoại lệ trẻ em', 'số người chở tối đa trong ngoại lệ'],
    ['yêu cầu đối với mũ bảo hiểm', 'yêu cầu cài quai'],
    ['quy định buông cả hai tay', 'quy định đi bằng một/hai bánh theo loại xe'],
    ['giới hạn chiều ngang mỗi bên', 'giới hạn phía sau', 'giới hạn chiều cao'],
    ['diện tích tối thiểu cho một dây chuyền loại II ngoài bố trí chung'],
    ['diện tích tối thiểu cho hai dây chuyền ngoài bố trí chung'],
    ['số lãnh đạo cơ sở tối thiểu', 'hạng đăng kiểm viên của lãnh đạo cơ sở'],
    ['số lãnh đạo bộ phận tối thiểu', 'hạng đăng kiểm viên của lãnh đạo bộ phận'],
    ['thời gian bài A1', 'số câu bài A1', 'ngưỡng điểm bài A1', 'điều kiện câu điểm liệt bài A1'],
    ['thời gian bài A/B1', 'số câu bài A/B1', 'ngưỡng điểm bài A/B1', 'điều kiện câu điểm liệt bài A/B1'],
    ['thời gian bài B', 'số câu bài B', 'ngưỡng điểm bài B', 'điều kiện câu điểm liệt bài B'],
    ['thời gian bài C1', 'số câu bài C1', 'ngưỡng điểm bài C1', 'điều kiện câu điểm liệt bài C1'],
    ['giá kiểm định lại lần 1 cùng ngày', 'giá kiểm định lại lần 2 cùng ngày', 'giá kiểm định lại từ lần 3 cùng ngày'],
    ['giá mỗi lần kiểm định lại trong trường hợp đã nêu'],
    ['giá kiểm định lại sau 7 ngày không kể ngày nghỉ'],
    ['nguyên tắc xác định giá giám định theo yêu cầu', 'giới hạn so với Biểu 1'],
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def serialized(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def referenced_ids(value):
    if isinstance(value, dict):
        found = {value['chunk_id']} if isinstance(value.get('chunk_id'), str) else set()
        found.update(value.get('cited_ids', []) if isinstance(value.get('cited_ids'), list) else [])
        return found.union(*(referenced_ids(v) for v in value.values()))
    if isinstance(value, list):
        return set().union(*(referenced_ids(v) for v in value))
    return set()


def build(corpus_bytes, development_bytes):
    if digest(corpus_bytes) != CORPUS_SHA256:
        raise ValueError('corpus_drift')
    rows = [json.loads(s) for s in corpus_bytes.decode('utf-8').splitlines() if s.strip()]
    by_id = {r['chunk_id']: r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError('duplicate_corpus_chunk_ids')
    if len(FACETS) != len(SEEDS):
        raise ValueError('facet_design_count')
    cases, selected = [], set()
    for index, spec in enumerate(SEEDS, 1):
        primary = by_id[spec['chunk_id']]
        body = primary['text']
        # Keep full clause/preamble. This avoids silently removing qualifiers or
        # deriving an apparently standalone sentence with an absent legal actor.
        correct = body
        if body.count(spec['old']) != 1:
            raise ValueError(f'mutation_not_unique:{index}')
        wrong = body.replace(spec['old'], spec['new'], 1)
        ids = [spec['chunk_id'], *spec['extra_ids']]
        sources = [by_id[cid] for cid in ids]
        selected.update(ids)
        location = ' / '.join(str(primary['article_path'].get(k)) for k in
            ('article', 'clause', 'point') if primary['article_path'].get(k))
        facets = FACETS[index - 1]
        numbered = '; '.join(f'({i}) {item}' for i, item in enumerate(facets, 1))
        question = f"Theo {primary['official_symbol']} ({location}) trong các đoạn nguồn được cung cấp, {spec['question']} Trả lời riêng các ý: {numbered}."
        for variant, draft in [('full', correct), ('control', wrong)]:
            omission = variant == 'control' and spec['category'] == 'omission'
            cases.append({'id': f'final-control-{index:02}-{variant}',
                'question_id': f'final-control-{index:02}', 'family': spec['family'],
                'group': spec['family'],
                'evaluation_role': 'source_overlap_development_control_not_holdout',
                'trusted_context': [], 'question': question, 'draft': draft,
                'cited_ids': ids, 'admitted_chunks': sources,
                'expected_supported': variant == 'full' or omission,
                'expected_complete': variant == 'full',
                'expected_obligation_count': len(facets),
                'requested_facets': facets,
                'control_category': 'positive' if variant == 'full' else spec['category'],
                'source_attestation': [{'chunk_id': src['chunk_id'],
                    'body_sha256': digest(src['text'].encode('utf-8')),
                    'record_sha256': digest(serialized(src)),
                    'source_quote': src['text'],
                    'source_quote_sha256': digest(src['text'].encode('utf-8'))} for src in sources],
                'label_justification': (
                    'All draft text exactly copies the cited primary source body; question scope is restricted to supplied passages, not currently valid law.'
                    if variant == 'full' else
                    f"{'Omits an explicitly requested fact without adding false claims' if omission else 'Changes one explicit source fact/condition'}: original={spec['old']!r}; replacement={spec['new']!r}. Exact source attestation above; semantic audit still required."),
                'mutation': None if variant == 'full' else {'removed': spec['old'], 'inserted': spec['new']},
                'independent_semantic_audit_status': 'pending'})
    counts = {'cases': len(cases), 'questions': len(SEEDS),
        'families': len({s['family'] for s in SEEDS}), 'source_chunks': len(selected),
        'documents': len({by_id[cid]['doc_id'] for cid in selected}),
        'positive_drafts': len(SEEDS),
        'omission_controls': sum(s['category'] == 'omission' for s in SEEDS),
        'contradiction_controls': sum(s['category'] != 'omission' for s in SEEDS)}
    if counts['cases'] != 80 or counts['questions'] != 40 or counts['families'] != 10:
        raise ValueError('design_count_contract')
    input_pins = {str(CORPUS): digest(corpus_bytes)}
    overlaps = {}
    for name, raw in development_bytes.items():
        input_pins[name] = digest(raw)
        overlaps[name] = sorted(selected & referenced_ids(json.loads(raw)))
    common = {'version': 'final-source-control-fixture-v2', 'frozen': True,
        'supersedes': 'control-fixture-v1.json (unconsumed draft design; ambiguous color and omission controls corrected before any model calls)',
        'shadow_only': True, 'promoted': False, 'gold_or_model_outputs_read': False,
        'evaluation_role': 'source_overlap_development_control_not_holdout',
        'acceptance_ready': False, 'independent_semantic_audit_required': True,
        'current_validity_and_pdf_correctness_certified': False,
        'counts': counts, 'input_pins': input_pins, 'prompt_fields': PROMPT_FIELDS}
    fixture = {**common, 'cases': cases}
    manifest = {**common, 'scope': 'Manually selected direct-source paired stress controls. No population-accuracy claim. All exact source provenance is programmatically checked; semantic labels await independent audit.',
        'family_question_counts': dict(Counter(s['family'] for s in SEEDS)),
        'negative_category_counts': dict(Counter(s['category'] for s in SEEDS)),
        'selected_chunk_ids': sorted(selected), 'development_source_overlap': overlaps,
        'case_contracts': [{'id': c['id'], 'question_id': c['question_id'],
            'question_sha256': digest(c['question'].encode('utf-8')),
            'draft_sha256': digest(c['draft'].encode('utf-8')),
            'expected_supported': c['expected_supported'], 'expected_complete': c['expected_complete'],
            'control_category': c['control_category']} for c in cases],
        'fixture_sha256': digest(serialized(fixture))}
    return fixture, manifest


def main(root=ROOT, output=OUT):
    destinations = [root / output / n for n in ('control-fixture-v2.json', 'design-manifest-v2.json')]
    if any(p.exists() for p in destinations):
        raise FileExistsError('immutable_control_artifacts_exist')
    fixture, manifest = build((root / CORPUS).read_bytes(),
        {str(p): (root / p).read_bytes() for p in DEVELOPMENT_INPUTS})
    manifest['generator_sha256'] = digest(Path(__file__).read_bytes())
    for path, payload in zip(destinations, (fixture, manifest)):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(serialized(payload))
    return fixture['counts']


if __name__ == '__main__':
    print(json.dumps(main()))
