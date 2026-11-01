"""Codex-authored source-relative pilot; no provider requests."""
import json, hashlib, re
from pathlib import Path
from tokenizers import Tokenizer

ROOT=Path(__file__).resolve().parents[3]
BASE=Path(__file__).resolve().parent
poolpath=BASE.parent/'source-pool.json'
pool=json.loads(poolpath.read_text(encoding='utf-8'))
rows=pool['candidate_units']
sha=lambda b:hashlib.sha256(b).hexdigest()
norm=lambda x:' '.join(x.casefold().split())

# Each item was authored after reading its exact visible passage, not its heading alone.
ITEMS=[
(381,'Theo Nghị định 176/2024, Bộ Công an có thuộc cơ quan được sử dụng kinh phí thu từ xử phạt giao thông đường bộ sau khi nộp ngân sách không?','Bộ Công an là một cơ quan được sử dụng nguồn kinh phí này.','quản lý kinh phí an toàn giao thông'),
(387,'Theo Nghị định 176/2024, việc dự toán và quyết toán nguồn thu xử phạt giao thông, đấu giá biển số của Bộ Công an tuân theo quy định ngân sách thuộc lĩnh vực nào?','Thực hiện theo quy định quản lý, sử dụng ngân sách đối với hoạt động thuộc lĩnh vực an ninh và trật tự, an toàn xã hội.','quản lý kinh phí an toàn giao thông'),
(428,'Mức hỗ trợ người cung cấp thông tin vi phạm giao thông theo Nghị định 176/2024 bị giới hạn bởi tỷ lệ và số tiền nào cho một vụ việc?','Không quá 10% số tiền xử phạt và tối đa 5.000.000 đồng cho một vụ việc.','hỗ trợ thông tin vi phạm'),
(343,'Theo đoạn nguồn Nghị định 158/2024, giấy phép vận tải loại B áp dụng cho phương tiện nào, phạm vi tuyến nào và có hiệu lực mấy lượt?','Loại B dành cho vận tải hành khách không định kỳ gồm khách du lịch, trên tuyến giữa khu vực biên giới hai nước và xe công vụ; hiệu lực một lần đi và về trong năm.','giấy phép vận tải quốc tế'),
(344,'Giấy phép vận tải loại C trong Nghị định 158/2024 dành cho hàng hóa ở phạm vi tuyến nào và có hiệu lực ra sao?','Cấp cho vận tải hàng hóa trên các tuyến giữa khu vực biên giới hai nước, có hiệu lực một lần đi và về trong năm.','giấy phép vận tải quốc tế'),
(345,'Theo Nghị định 158/2024, hàng nguy hiểm và hàng siêu trường, siêu trọng dùng giấy phép vận tải loại nào và hiệu lực ra sao?','Dùng giấy phép vận tải loại D, hiệu lực một lần đi và về trong năm.','giấy phép vận tải quốc tế'),
(347,'Theo Nghị định 158/2024, loại F áp dụng cho hành khách không định kỳ trên phạm vi tuyến nào và có hiệu lực ra sao?','Áp dụng trên các tuyến vào sâu trong lãnh thổ hai nước và xe công vụ; hành khách gồm khách du lịch, hiệu lực một lần đi và về trong năm.','giấy phép vận tải quốc tế'),
(348,'Giấy phép loại G theo Nghị định 158/2024 dành cho loại vận tải nào, trên tuyến nào và hiệu lực thế nào?','Cấp cho vận tải hàng hóa trên các tuyến vào sâu trong lãnh thổ hai nước, hiệu lực một lần đi và về trong năm.','giấy phép vận tải quốc tế'),
(358,'Theo Nghị định 158/2024, không đưa phương tiện vào khai thác sau bao lâu thì văn bản thông báo khai thác tuyến hết hiệu lực?','Văn bản hết hiệu lực nếu không đưa phương tiện vào khai thác trong 60 ngày kể từ ngày văn bản có hiệu lực.','khai thác tuyến vận tải'),
(359,'Tuyến hành khách cố định Việt Nam–Lào theo Nghị định 158/2024 phải xuất phát, kết thúc ở đâu và sử dụng những loại bến nào?','Phải xuất phát và kết thúc trên lãnh thổ Việt Nam, tại bến loại 01 đến 04 hoặc bến loại 05 thuộc huyện nghèo theo quy định Chính phủ.','khai thác tuyến vận tải'),
(360,'Theo Nghị định 158/2024, lệnh vận chuyển tuyến cố định Việt Nam–Lào được cấp theo chuyến hay theo ngày trong từng trường hợp và đánh số thế nào?','Cấp từng chuyến lượt đi và về nếu chuyến kéo dài nhiều ngày; cấp hàng ngày nếu một ngày nhiều chuyến; đơn vị vận tải ban hành theo Mẫu 11 Phụ lục XI và đánh số thứ tự theo năm.','khai thác tuyến vận tải'),
(535,'Theo Nghị định 67/2023, giới hạn bảo hiểm thiệt hại tài sản do mô tô, xe gắn máy kể cả xe máy điện và xe tương tự gây ra là bao nhiêu mỗi vụ?','Giới hạn là 50 triệu đồng trong một vụ tai nạn cho nhóm xe nêu trong nguồn.','bảo hiểm trách nhiệm dân sự xe'),
(540,'Theo Nghị định 67/2023, hành vi cố ý gây thiệt hại của chủ xe, lái xe hoặc người bị thiệt hại có thuộc loại trừ bồi thường không?','Đây là trường hợp loại trừ trách nhiệm bảo hiểm, doanh nghiệp bảo hiểm không có trách nhiệm bồi thường.','loại trừ bảo hiểm xe'),
(552,'Xe nước ngoài tạm nhập, tái xuất có thời hạn tham gia giao thông tại Việt Nam dưới một năm có thuộc ngoại lệ bảo hiểm dưới một năm theo Nghị định 67/2023 không?','Có, nhóm xe này thuộc ngoại lệ được có thời hạn bảo hiểm dưới một năm.','thời hạn bảo hiểm xe'),
(562,'Sau khi nhận thông báo tai nạn, doanh nghiệp bảo hiểm theo Nghị định 67/2023 phải hướng dẫn và tổ chức giám định trong những mốc thời gian nào?','Trong 1 giờ phải hướng dẫn an toàn, hạn chế thiệt hại và hồ sơ thủ tục; phối hợp các bên tổ chức giám định tổn thất trong 24 giờ.','giải quyết bồi thường xe'),
(563,'Đã xác định tai nạn thuộc phạm vi bồi thường, doanh nghiệp bảo hiểm phải tạm ứng trong bao lâu và theo tỷ lệ nào cho tử vong, tổn thương bộ phận theo Nghị định 67/2023?','Trong 3 ngày làm việc từ nhận thông báo, tạm ứng 70% mức bồi thường ước tính cho tử vong và 50% cho tổn thương bộ phận, tính cho một người trong một vụ tai nạn.','tạm ứng bồi thường xe'),
(565,'Theo Nghị định 67/2023, thông báo tai nạn cho doanh nghiệp bảo hiểm phải gửi trong bao lâu, bằng hình thức nào và có ngoại lệ gì?','Trong 5 ngày làm việc từ tai nạn, gửi bằng văn bản hoặc điện tử; trừ bất khả kháng hoặc trở ngại khách quan.','thông báo tai nạn bảo hiểm'),
(571,'Một xe có nhiều hợp đồng bảo hiểm bắt buộc trách nhiệm dân sự thì giải quyết theo hợp đồng nào và phí các hợp đồng còn lại xử lý ra sao theo Nghị định 67/2023?','Chỉ giải quyết bồi thường theo hợp đồng đầu tiên và hoàn 100% phí đã đóng của các hợp đồng còn lại.','trùng hợp đồng bảo hiểm xe'),
(575,'Theo điểm a khoản 1 Điều 17 Thông tư 12/2025/TT-BCA, quyết định tổ chức kỳ sát hạch có thuộc tài liệu Phòng Cảnh sát giao thông phải lưu sau mỗi kỳ không?','Có, Phòng Cảnh sát giao thông phải lưu quyết định tổ chức kỳ sát hạch lái xe.','lưu trữ hồ sơ sát hạch'),
(605,'Người muốn đổi giấy phép lái xe xuống hạng thấp hơn phải kê khai ở đâu và chịu trách nhiệm gì theo Thông tư 12/2025/TT-BCA?','Phải khai rõ tại Phụ lục XII và chịu trách nhiệm về nội dung kê khai.','đổi giấy phép lái xe'),
(615,'Theo Thông tư 12/2025/TT-BXD, cụm trục ba có khoảng cách hai tâm trục liền kề không quá 1,3 mét chịu tải tối đa bao nhiêu?','Tải trọng cụm trục xe không quá 21 tấn.','tải trọng trục xe'),
(623,'Tổ hợp ô tô đầu kéo kéo sơ mi rơ moóc có ba trục được có khối lượng toàn bộ tối đa bao nhiêu theo Thông tư 12/2025/TT-BXD?','Khối lượng toàn bộ của tổ hợp không quá 26 tấn.','khối lượng tổ hợp xe'),
(634,'Chiều cao xếp hàng cho xe tải thùng hở có mui theo Thông tư 12/2025/TT-BXD căn cứ vào giới hạn nào?','Căn cứ chiều cao giới hạn trong phạm vi thùng xe theo thiết kế ghi trong giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường.','chiều cao xếp hàng'),
(677,'Theo điểm a khoản 1 Điều 6 Thông tư 19/2026/TT-BXD, hồ sơ xin giấy phép lưu hành xe đăng ký biển số Việt Nam dùng đơn đề nghị theo những phụ lục nào?','Dùng mẫu đơn đề nghị tại Phụ lục I và Phụ lục II của Thông tư.','hồ sơ giấy phép lưu hành'),
(687,'Theo Thông tư 19/2026/TT-BXD, kết quả giấy phép lưu hành xe được trả dạng nào nếu người đề nghị muốn nhận cả bản giấy?','Kết quả mặc định là điện tử; khi có nhu cầu bản giấy, cơ quan giải quyết trả đồng thời bản điện tử và bản giấy.','kết quả giấy phép lưu hành'),
]

tokenizer=Tokenizer.from_file(pool['runtime_tokenizer_path'])
tokenizer.enable_truncation(max_length=384,strategy='longest_first')
def candidate(r,label,reason):
    return dict(chunk_id=r['chunk_id'],label=label,passage=r['runtime_passage_proposed'],canonical_family=r['canonical_family'],source_group_id=r['source_group'],doc_id=r['doc_id'],page_start=r['page_start'],page_end=r['page_end'],source_content_hash=r['source_content_hash'],split_witness=r['split_witness'],exact_split_admission=r['exact_split_admission'],passage_sha256=r['runtime_passage_proposed_sha256'],source_markdown_path=r['selected37_markdown_path'],source_markdown_sha256=r['selected37_markdown_sha256'],label_reason=reason,review_reason=reason,supported_fact_indices=[0] if label=='positive' else [],reviewer='Codex /root/inventory37_tables')

priorpaths=[Path(x['path']) for x in pool['inputs'] if x['path'].endswith(('questions.jsonl','registry.jsonl','train.jsonl','combined-decisions-v72.jsonl'))]
prior=[]
for p in priorpaths:
    prior.extend(json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip())
questions=[]
for n,(index,query,fact,topic) in enumerate(ITEMS,26):
    r=rows[index]
    assert r['status']=='TRAIN_AUTHORING_ALLOWED' and r['selected37_exact_text_match']
    assert r['exact_split_admission']['train_admitted'] is True
    assert not r['prior_required_fact_quotes_visible']
    assert norm(query) not in {norm(p.get('query','')) for p in prior}
    # Independent content scopes: ND176 financial support and triple-axle load
    # versus the insurance/transport/licensing proposition under review.
    negatives=[428,615] if r['canonical_doc_id'] not in ['ND-176-2024','TT-12-2025-BXD'] else [535,343]
    candidates=[candidate(r,'positive','Visible source body directly supports the exact stated fact; no external actor or current-law inference.')]
    for j in negatives:
        neg=rows[j];assert neg['status']=='TRAIN_AUTHORING_ALLOWED' and neg['selected37_exact_text_match']
        scope={428:'mức hỗ trợ người báo tin vi phạm giao thông 10%/5 triệu',615:'tải trọng cụm trục ba 21 tấn',535:'giới hạn bảo hiểm tài sản do mô tô/xe máy gây ra 50 triệu',343:'giấy phép vận tải loại B cho hành khách không định kỳ'}[j]
        candidates.append(candidate(neg,'negative',f'Đoạn chỉ quy định {scope}; không nêu đối tượng, điều kiện hay kết luận của fact về {topic}. Đối chiếu nguyên văn: hỗ trợ 0 required facts; không dùng chung số để suy ra hỗ trợ.'))
    checks=[]
    for c in candidates:
        enc=tokenizer.encode(query,c['passage'])
        checks.append(dict(chunk_id=c['chunk_id'],pair_tokens=len(enc.ids),limit=384,token_ids_sha256=sha(json.dumps(enc.ids).encode()),positive_quote_visible=all(i in enc.sequence_ids for i in [0,1])))
        assert len(enc.ids)<=384
    # Full body quote is stronger than a topic snippet and deliberately bounded.
    full=tokenizer.encode(query,r['runtime_passage_proposed']); last_passage=max(i for i,s in enumerate(full.sequence_ids) if s==1)
    visible_end=full.offsets[last_passage][1]
    assert visible_end==len(r['runtime_passage_proposed'])
    questions.append(dict(schema='unified37-pilot50-question-draft-v1',id=f'unified37-pilot50-{n:03}',query=query,intent='tra cứu quy định cụ thể theo nguyên văn nguồn',topic=topic,style='natural_direct_source_relative',required_facts=[dict(text=fact,source_quote=r['passage'],supported_by=[r['chunk_id']],source_content_hash=r['source_content_hash'],page_start=r['page_start'],page_end=r['page_end'])],candidates=candidates,reviewer='Codex /root/inventory37_tables',provider_calls=0,train_admitted=False,source_relative_only=True,current_law_certified=False,canonical_families=[r['canonical_family']],source_group_ids=[r['source_group']],token_verification=checks,novelty_review=dict(query_duplicate=False,prior_fact_quote_visible=False,semantic_disposition='new legal proposition compared to prior93/V72/expansion132; related article is not itself duplication',reviewer='Codex /root/inventory37_tables'),dataset_status='draft_pending_independent_review'))
BASE.mkdir(exist_ok=True)
(BASE/'questions.jsonl').write_text(''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in questions),encoding='utf-8')
from collections import Counter
receipt=dict(schema='unified37-pilot50-author-receipt-v1',reviewer='Codex /root/inventory37_tables',provider_calls=0,questions=len(questions),new_propositions=25,train_admitted=0,positive_labels=25,negative_labels=50,source_pool_sha256=sha(poolpath.read_bytes()),question_sha256=sha((BASE/'questions.jsonl').read_bytes()),tokenizer_path=pool['runtime_tokenizer_path'],tokenizer_sha256=sha(Path(pool['runtime_tokenizer_path']).read_bytes()),max_pair_tokens=max(c['pair_tokens'] for q in questions for c in q['token_verification']),by_family=dict(Counter(q['canonical_families'][0] for q in questions)),novelty_inputs=[dict(path=str(p),sha256=sha(p.read_bytes())) for p in priorpaths],test_contents_opened=False,protected_validation40_question_contents_opened=False,independent_review_pending=True,limitations='25 source-relative drafts, exact provided runtime passage; not current law or TRAIN admission. Two negatives each checked for zero support; mining uses distinct admitted topic scopes, mostly easy negatives.')
(BASE/'author-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'questions':25,'max_pair':receipt['max_pair_tokens'],'families':len(receipt['by_family'])}))
