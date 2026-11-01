"""Codex authored source-relative batch; no provider calls or TRAIN promotion."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer

ROOT = Path('C:/PROJECT/GP')
OUT = ROOT / 'reports/unified37-question-pilot50-v1/batch01'
POOL = ROOT / 'reports/unified37-question-pilot50-v1/source-pool.json'
sha = lambda b: hashlib.sha256(b).hexdigest()
pack = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True)
pool = json.loads(POOL.read_text(encoding='utf-8'))
rows = {r['chunk_id']: r for r in pool['candidate_units']}
token_path = Path(pool['runtime_tokenizer_path'])
tokenizer = Tokenizer.from_file(str(token_path))
tokenizer.enable_truncation(max_length=384, strategy='longest_first')

# Explicit independent propositions. Quotes use complete source bodies unless
# a narrowly scoped answer is selected below; no invented legal text.
SPECS = [
('ND-156-2024::dieu_6::khoan_1::0023', 'Theo Nghị định 156/2024/NĐ-CP, giá khởi điểm biển số ô tô là bao nhiêu và tăng theo chu kỳ, mức tăng nào tính từ ngày 01/01/2025?', 'auction_car_start_price', 'phí/lệ phí/bảo hiểm xe', None),
('ND-156-2024::dieu_6::khoan_2::0024', 'Nghị định 156/2024/NĐ-CP quy định giá khởi điểm biển số mô tô, xe gắn máy và cơ chế tăng giá từ ngày 01/01/2025 như thế nào?', 'auction_motorcycle_start_price', 'phí/lệ phí/bảo hiểm xe', None),
('ND-156-2024::dieu_7::khoan_1::0027', 'Theo khoản 1 Điều 7 Nghị định 156/2024/NĐ-CP, tiền đặt trước đấu giá biển số bằng bao nhiêu, được gửi vào tài khoản nào và trong khoảng thời gian nào?', 'auction_deposit_payment', 'phí/lệ phí/bảo hiểm xe', '1. Tiền đặt trước bằng giá khởi điểm của một biển số xe đưa ra đấu giá.\nTiền đặt trước được gửi vào một tài khoản thanh toán riêng của tổ chức hành nghề đấu giá tài sản mở tại ngân hàng kế từ ngày niêm yết việc đấu giá tài sản đến trước ngày mở cuộc đấu giá 02 ngày.'),
('ND-156-2024::dieu_8::khoan_1::0030', 'Theo Nghị định 156/2024/NĐ-CP, mua hồ sơ tham gia đấu giá một biển số ô tô và một biển số mô tô, xe gắn máy có mức tiền tương ứng là bao nhiêu?', 'auction_application_fee', 'phí/lệ phí/bảo hiểm xe', None),
('ND-156-2024::dieu_9::khoan_1::0033', 'Theo khoản 1 Điều 9 Nghị định 156/2024/NĐ-CP, tổ chức được Bộ Công an lựa chọn đấu giá biển số phải có trang thông tin như thế nào khi kết nối với Hệ thống quản lý đấu giá biển số xe?', 'auction_organization_online_security', 'tuần tra/thủ tục quản lý', None),
('ND-156-2024::dieu_9::khoan_5::0039', 'Theo Nghị định 156/2024/NĐ-CP, trong những trường hợp nào Bộ Công an lựa chọn lại tổ chức hành nghề đấu giá biển số xe?', 'auction_organization_reselection', 'tuần tra/thủ tục quản lý', None),
('ND-156-2024::dieu_14::khoan_1::diem_a::0059', 'Theo Nghị định 156/2024/NĐ-CP, người tham gia đăng ký và nộp hồ sơ đấu giá biển số qua đâu, và ai chịu trách nhiệm về thông tin kê khai?', 'auction_online_registration_responsibility', 'tuần tra/thủ tục quản lý', None),
('ND-156-2024::dieu_14::khoan_5::0067', 'Theo khoản 5 Điều 14 Nghị định 156/2024/NĐ-CP, ai xét duyệt hồ sơ, phân công đấu giá viên và phải xác thực biên bản đấu giá bằng cách nào?', 'auction_organizer_digital_confirmation', 'tuần tra/thủ tục quản lý', None),
('ND-156-2024::dieu_16::khoan_2::0081', 'Theo Nghị định 156/2024/NĐ-CP, sau khi kết thúc đấu giá, trong bao lâu tổ chức đấu giá phải chuyển những kết quả, tài liệu và khoản tiền nào cho Bộ Công an?', 'auction_result_transfer_deadline', 'tuần tra/thủ tục quản lý', None),
('ND-156-2024::dieu_21::khoan_2::0096', 'Theo Nghị định 156/2024/NĐ-CP, Bộ Công an xử lý việc ban hành thông báo kết quả thế nào nếu người trúng đấu giá không xác nhận biên bản đấu giá?', 'auction_nonconfirmation_effect', 'tuần tra/thủ tục quản lý', None),
('ND-156-2024::dieu_25::khoan_2::0115', 'Theo khoản 2 Điều 25 Nghị định 156/2024/NĐ-CP, nếu cuộc đấu giá không tổ chức được theo khoản 1 Điều 15 thì được hoàn khoản nào và trong thời hạn bao lâu kể từ khi bị dừng?', 'auction_stopped_refund', 'phí/lệ phí/bảo hiểm xe', None),
('ND-156-2024::dieu_26::khoan_3::diem_a::0121', 'Theo điểm a khoản 3 Điều 26 Nghị định 156/2024/NĐ-CP, sau khi Bộ Công an nhận đủ hồ sơ và kiểm tra đối chiếu, khoản hoàn tiền trước thời điểm nộp ngân sách được lấy từ tài khoản nào?', 'auction_refund_before_budget_remittance', 'phí/lệ phí/bảo hiểm xe', None),
('ND-151-2024-PART1::dieu_11::khoan_3::0087', 'Theo khoản 3 Điều 11 Nghị định 151/2024/NĐ-CP, thông tin về hóa đơn mua bán xe cơ giới, xe máy chuyên dùng phải ghi những trường nào?', 'vehicle_sale_invoice_data', 'phương tiện/đăng ký', None),
('ND-151-2024-PART1::dieu_11::khoan_7::0092', 'Theo khoản 7 Điều 11 Nghị định 151/2024/NĐ-CP, dữ liệu về người điều khiển xe cơ giới, xe máy chuyên dùng gồm những thông tin nào?', 'vehicle_operator_data', 'người lái/GPLX', None),
('ND-151-2024-PART1::dieu_11::khoan_11::0110', 'Theo khoản 11 Điều 11 Nghị định 151/2024/NĐ-CP, thông tin quản lý thời gian điều khiển phương tiện của người lái xe bao gồm những trường dữ liệu nào?', 'driver_working_time_data', 'người lái/GPLX', None),
('ND-151-2024-PART1::dieu_11::khoan_12::diem_a::0111', 'Theo điểm a khoản 12 Điều 11 Nghị định 151/2024/NĐ-CP, nhóm thông tin về hậu quả thiệt hại của tai nạn giao thông đường bộ gồm những gì?', 'road_accident_consequence_data', 'tuần tra/thủ tục quản lý', None),
('ND-151-2024-PART1::dieu_11::khoan_13::0119', 'Theo khoản 13 Điều 11 Nghị định 151/2024/NĐ-CP, thông tin sức khỏe người lái xe và người điều khiển xe máy chuyên dùng phải ghi những nội dung nào?', 'driver_health_data', 'người lái/GPLX', None),
('ND-151-2024-PART1::dieu_11::khoan_6::diem_a::0090', 'Theo điểm a khoản 6 Điều 11 Nghị định 151/2024/NĐ-CP, nhóm dữ liệu về đào tạo, sát hạch và cấp giấy phép lái xe gồm những thông tin nào?', 'driver_training_licence_data', 'người lái/GPLX', None),
('TT-14-2025-BXD-PART2::dieu_16::khoan_1::diem_a::0106', 'Theo điểm a khoản 1 Điều 16 Thông tư 14/2025/TT-BXD, cơ sở đào tạo lái xe giải thể phải rà soát, lập danh sách và bàn giao hồ sơ cho Sở Xây dựng trong bao lâu kể từ mốc nào?', 'dissolved_driving_school_handover', 'người lái/GPLX', None),
('TT-14-2025-BXD-PART2::dieu_16::khoan_3::diem_a::0112', 'Theo điểm a khoản 3 Điều 16 Thông tư 14/2025/TT-BXD, sau khi nhận hồ sơ học viên từ cơ sở đào tạo giải thể hoặc bị thu hồi giấy phép, cơ sở tiếp nhận phải tiếp tục thực hiện nghĩa vụ quản lý nào?', 'receiving_driving_school_management', 'người lái/GPLX', 'có trách nhiệm tiếp tục quản lý học viên theo quy định hiện hành'),
('TT-14-2025-BXD-PART2::dieu_27::khoan_3::0205', 'Theo khoản 3 Điều 27 Thông tư 14/2025/TT-BXD, cơ sở bồi dưỡng kiến thức pháp luật giao thông đường bộ phải lưu dữ liệu bồi dưỡng, kiểm tra và cấp chứng chỉ tối thiểu bao lâu?', 'training_provider_retention', 'người lái/GPLX', None),
('TT-14-2025-BXD-PART2::dieu_27::khoan_4::diem_a::0206', 'Theo điểm a khoản 4 Điều 27 Thông tư 14/2025/TT-BXD, riêng dữ liệu quản lý DAT tại Cục Đường bộ Việt Nam phải lưu trữ tối thiểu bao lâu?', 'road_department_dat_retention', 'người lái/GPLX', 'dữ liệu quản lý DAT tối thiểu là 03 năm'),
('TT-17-2026-BXD-PART2::dieu_8::khoan_1::0021', 'Theo nội dung sửa đổi tại khoản 1 Điều 8 Thông tư 17/2026/TT-BXD, khi cơ sở bồi dưỡng đã cấp chứng chỉ không còn hoạt động, cá nhân nộp hồ sơ cấp lại cho đâu và bằng những hình thức nào?', 'certificate_reissue_closed_provider', 'người lái/GPLX', None),
('TT-17-2026-BXD-PART2::dieu_8::khoan_3::0023', 'Theo nội dung sửa đổi tại khoản 3 Điều 8 Thông tư 17/2026/TT-BXD, chứng chỉ do Sở Xây dựng cấp được trả bản điện tử qua đâu, và người muốn nhận bản giấy được xử lý thế nào?', 'certificate_reissue_department_delivery', 'người lái/GPLX', 'Trường hợp do Sở Xây dựng cấp thì trả bản điện tử bằng một trong các hình thức: qua Cổng Dịch vụ công quốc gia hoặc Hệ thống thông tin giải quyết thủ tục hành chính cấp tỉnh hoặc cấp xã; trường hợp cá nhân có nhu cầu nhận bản giấy thì được cấp bổ sung.'),
('ND-236-2026-PART1::dieu_17::khoan_3::0092', 'Theo khoản 3 Điều 17 Nghị định 236/2026/NĐ-CP, giấy phép thiết bị phát tín hiệu xe ưu tiên đã cấp trước ngày nghị định có hiệu lực cho xe quân đội nhưng không phù hợp quy định mới phải được xử lý thế nào?', 'military_priority_signal_permit_transition', 'phương tiện/đăng ký', None),
]


def eligible(row):
    assert row['status'] == 'TRAIN_AUTHORING_ALLOWED'
    assert row['selected37_exact_text_match'] is True
    assert row['exact_split_admission']['train_admitted'] is True
    assert row['canonical_family'] not in pool['new_validation40_protected_families']
    source = row['selected37_markdown_matches'][0]
    data = Path(source['markdown_path']).read_bytes()
    assert sha(data) == source['markdown_sha256']
    assert ' '.join(row['passage'].split()) in ' '.join(data.decode('utf-8-sig').split())
    witness = row['split_witness']
    assert sha(Path(witness['path']).read_bytes()) == witness['sha256']


def candidate(row, query, label, quote, reason):
    eligible(row)
    passage = row['runtime_passage_proposed']
    assert sha(passage.encode()) == row['runtime_passage_proposed_sha256']
    encoded = tokenizer.encode(query, passage)
    offsets = [off for off, seq in zip(encoded.offsets, encoded.sequence_ids) if seq == 1]
    visible_end = max(e for _, e in offsets)
    visible_start = min(s for s, _ in offsets)
    if label == 'positive':
        assert quote in passage
        start = passage.index(quote)
        assert visible_start <= start and visible_end >= start+len(quote), (row['chunk_id'], len(encoded.ids), visible_end, len(passage))
    return {**{k: row[k] for k in ('chunk_id','canonical_family','doc_id','page_start','page_end','source_content_hash','source_revision_sha256','split_witness','part_id')},
        'source_group_id': row['source_group'], 'label': label, 'passage': passage,
        'passage_sha256': sha(passage.encode()), 'source_passage': row['passage'],
        'source_passage_sha256': row['passage_sha256'], 'selected37_markdown_path':row['selected37_markdown_path'],
        'selected37_markdown_sha256':row['selected37_markdown_sha256'],
        'source_admission_witness': row['exact_split_admission'],
        'source_admission_witness_sha256':sha(pack(row['exact_split_admission']).encode()),
        'supported_fact_indexes': [0] if label=='positive' else [], 'supported_fact_indices':[0] if label=='positive' else [], 'quotes': [quote] if label=='positive' else [],
        'verified': True, 'uncertain':False, 'source_review':True, 'reviewer':'Codex /root/inventory37_sources',
        'reason':reason,'review_reason':reason,'difficulty':'positive' if label=='positive' else 'easy_cross_topic',
        'runtime_pair384':{'tokens':len(encoded.ids),'max_length':384,'mode':'query_passage','tokenizer_sha256':sha(token_path.read_bytes()),
                            'passage_visible_character_end':visible_end,'positive_quote_visible':True if label=='positive' else None}}


prior_paths = [ROOT/'reports/question-pool-train-v1-questions-v3/questions.jsonl',ROOT/'reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl',ROOT/'reports/question-pool-reconciliation-v2/registry.jsonl',ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/train.jsonl']
read = lambda path: [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
active = {r['id'] for r in read(prior_paths[1]) if r['decision']=='train'}
prior = read(prior_paths[0])+[r for r in read(prior_paths[2]) if r['id'] in active]+read(prior_paths[3])
key = lambda s:' '.join(s.casefold().split())
prior_queries = {key(r.get('query','')) for r in prior}
questions=[]
for i,(chunk,query,intent,topic,selected_quote) in enumerate(SPECS,1):
    row = rows[chunk]
    quote = selected_quote or row['passage']
    assert key(query) not in prior_queries
    assert all(key(quote) != key(f.get('quote') or f.get('source_quote') or '') for r in prior for f in r.get('required_facts',[]))
    # Cross-topic negatives were read independently for these exact facts. They
    # are content-bearing admitted passages, never inferred negative by omission.
    if row['canonical_doc_id']=='ND-156-2024':
        negs=[('ND-151-2024-PART1::dieu_11::khoan_3::0087','Chỉ liệt kê dữ liệu hóa đơn mua bán xe; không quy định giá, tiền, thủ tục hoặc tổ chức đấu giá biển số đang hỏi.'),
              ('TT-14-2025-BXD-PART2::dieu_27::khoan_3::0205','Chỉ quy định lưu dữ liệu bồi dưỡng và chứng chỉ tại cơ sở bồi dưỡng tối thiểu 03 năm; không hỗ trợ quy tắc đấu giá biển số đang hỏi.')]
    else:
        negs=[('ND-156-2024::dieu_6::khoan_1::0023','Chỉ nêu giá khởi điểm và chu kỳ tăng giá biển số ô tô; không hỗ trợ nội dung dữ liệu, đào tạo, chứng chỉ hoặc giấy phép thiết bị ưu tiên đang hỏi.'),
              ('ND-156-2024::dieu_25::khoan_2::0115','Chỉ nêu hoàn tiền hồ sơ và đặt trước khi cuộc đấu giá bị dừng; không hỗ trợ nghĩa vụ dữ liệu, đào tạo, trả chứng chỉ hoặc giấy phép thiết bị ưu tiên đang hỏi.')]
    positive=candidate(row,query,'positive',quote,'Đã đối chiếu đúng chủ thể và phạm vi câu hỏi với nguyên văn nguồn; quote còn nhìn thấy đầy đủ trong pair384.')
    candidates=[positive]+[candidate(rows[n],query,'negative',None,reason) for n,reason in negs]
    fact={'text':quote,'source_quote':quote,'supported_by':[chunk]}
    questions.append({'schema':'unified37-pilot-question-draft-v1','id':f'unified37-pilot-b01-{i:03d}',
        'query':query,'intent':intent,'topic':topic,'style':'natural_source_specific','required_facts':[fact],
        'fact_revision_sha256':sha(pack([fact]).encode()),'candidates':candidates,
        'source_relative_only':True,'current_law_certified':False,'train_admitted':False,
        'author':'Codex /root/inventory37_sources','reviewer':'Codex /root/inventory37_sources','provider_calls':0,
        'semantic_novelty_review':{'reviewed':True,'reason':'Đã đọc câu/facts cũ trong các tập TRAIN được chỉ định; proposition này khác các nghĩa vụ/điều kiện cũ dù có thể chung Điều. Không dùng paraphrase để tính mới.'},
        'review_status':'source_supported_draft_pending_independent_root_review'})

assert len(questions)==25
assert max(Counter(q['candidates'][0]['canonical_family'] for q in questions).values())<=6
assert len({q['intent'] for q in questions})==25
for target in [OUT/'questions.jsonl',OUT/'author-receipt.json']:
    assert not target.exists(),target
data=''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in questions).encode()
(OUT/'questions.jsonl').write_bytes(data)
receipt={'schema':'unified37-pilot-author-receipt-v1','reviewer':'Codex /root/inventory37_sources','provider_calls':0,
    'questions':25,'source_supported_drafts':25,'train_admitted_questions':0,'positive_pairs':25,'verified_negative_pairs':50,
    'pair_ready_questions':25,'max_pair_tokens':max(c['runtime_pair384']['tokens'] for q in questions for c in q['candidates']),
    'independent_coverage_propositions':25,'positive_documents':dict(Counter(rows[s[0]]['canonical_doc_id'] for s in SPECS)),
    'max_questions_per_article':max(Counter(q['candidates'][0]['canonical_family'] for q in questions).values()),
    'negative_mining':'Codex explicitly selected two cross-topic admitted passages per query; easy negatives only; no production retrieval claim.',
    'dedup_review_counts':{'existing93':93,'v72_exact_train':len(active),'expansion_train_rows':132},
    'dedup_limitations':'Normalized query and exact quote checks plus Codex semantic comparison; no embedding-based exhaustive semantic duplicate proof.',
    'source_pool_sha256':sha(POOL.read_bytes()),'questions_sha256':sha(data),
    'input_pins':[{'path':str(p),'sha256':sha(p.read_bytes())} for p in [POOL,token_path,*prior_paths]],
    'test_contents_opened':False,'protected40_questions_used':False,
    'next_gate':'Independent root semantic review, novelty review, source/split/token verifier; no TRAIN admission from author receipt.'}
(OUT/'author-receipt.json').write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
print(json.dumps({k:v for k,v in receipt.items() if k!='input_pins'},ensure_ascii=False,indent=2))
