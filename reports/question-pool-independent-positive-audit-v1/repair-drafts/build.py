import json,re
from pathlib import Path
from tools.data.question_pool_campaign import rows,digest,sha
from tools.data.question_pool_semantic_review import capture
from tokenizers import Tokenizer
root=Path('reports/question-pool-independent-positive-audit-v1');out=root/'repair-drafts';out.mkdir(exist_ok=True)
packets={p['id']:p for p in rows(Path('reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl'))};bindings={b['id']:b for b in rows(Path('reports/question-pool-source-rebind-v4/source-rebind.jsonl'))}
tokpath=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json');tok=Tokenizer.from_file(str(tokpath));drafts=[]
for identifier in ['s500_0102','s500_0165','coverage_309dd7981b2d544d','s500_0109','authoring-v3-02','s500_0098']:
 old=packets[identifier];facts=old['facts'];passage=old['source_context_for_scope_only'];proof={}
 if identifier=='s500_0102':
  types=['giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường xe cơ giới','giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường xe máy chuyên dùng','giấy chứng nhận kiểm định khí thải xe mô tô, xe gắn máy']
  facts=[{'fact':'Giấy chứng nhận kiểm định bao gồm '+t+'.','quote':t} for t in types]
 elif identifier=='s500_0165':
  d=bindings[identifier]['destinations'][0];md=Path(d['source_md_verified_path']);assert sha(md)==d['source_file_sha256']
  lines=md.read_text(encoding='utf-8').splitlines();heading=lines[485].removeprefix('## ');assert heading=='Điều 26. Trách nhiệm của cơ sở đăng kiểm';assert passage==lines[495]
  passage=heading+'\n\n'+passage
  proof={'verified_source_path':str(md),'verified_source_sha256':sha(md),'heading_line':486,'clause_line':496,'heading_exact':heading,'body_exact_substring_in_same_article':True,'new_runtime_contract':'verified-parent-article-heading-plus-current-body-v1'}
 elif identifier=='coverage_309dd7981b2d544d':
  facts=[{'fact':'Bộ trưởng Bộ Giao thông vận tải quy định hình thức, nội dung, chương trình đào tạo lái xe, thời gian lái xe an toàn cho từng hạng giấy phép theo khoản 4, trừ cơ sở/tổ chức đào tạo cho lực lượng quân đội, công an làm nhiệm vụ quốc phòng, an ninh.','quote':old['facts'][0]['quote']},
  {'fact':'Đối với cơ sở đào tạo, tổ chức đào tạo lái xe cho lực lượng quân đội, công an làm nhiệm vụ quốc phòng, an ninh, Bộ trưởng Bộ Quốc phòng và Bộ trưởng Bộ Công an quy định.','quote':'đối với cơ sở đào tạo, tổ chức đào tạo lái xe cho lực lượng quân đội, công an làm nhiệm vụ quốc phòng, an ninh do Bộ trưởng Bộ Quốc phòng, Bộ trưởng Bộ Công an quy định.'}]
 elif identifier=='s500_0109':
  facts=[{'fact':'Khi bị thu hồi, cơ sở đăng kiểm phải nộp lại giấy chứng nhận đủ điều kiện hoạt động kiểm định xe cơ giới cho Sở Giao thông vận tải.','quote':old['facts'][0]['quote']}]
 elif identifier=='authoring-v3-02':
  facts=[dict(f) for f in facts];facts[1]={'fact':'Ca đêm từ đủ 04 giờ trở lên, trong thời gian từ22h00 đêm hôm trước đến6h00 sáng hôm sau, được chi không quá200.000 đồng/người/ca.','quote':'đối với ca đêm không quá 200.000 đồng/người/ca (01 ca từ đủ 04 giờ trở lên, thời gian làm đêm từ 22h00 đêm hôm trước đến 6h00 sáng hôm sau)'}
 else:
  facts=[{'fact':'Khách hàng phải thanh toán thêm khoản chênh lệch tiền lương phát sinh cho cơ sở đăng kiểm để chi trả chi phí nhân công kiểm định tương ứng với thời gian làm việc thực tế có xác nhận của khách hàng.','quote':facts[0]['quote']}]
 captured=capture(tok,old['query'],passage)
 drafts.append({'id':identifier,'parent_packet_sha256':old['packet_sha256'],'parent_fact_revision_sha256':old['fact_revision_sha256'],'query':old['query'],'facts':facts,'passage':passage,**captured,'fact_revision_sha256':digest({'query':old['query'],'facts':facts}),'tokenizer_sha256':sha(tokpath),'all_quotes_visible':all(f['quote'] in captured['positive_visible'] for f in facts),'source_proof':proof,'reviewer':'Codex /root/pool_semantic_worker draft author','independent_review_pending':True,'train_admitted':False,'old_verdict_invalidated':True})
(out/'drafts.json').write_text(json.dumps(drafts,ensure_ascii=False,indent=2),encoding='utf-8')
flags=[]
for identifier,p in packets.items():
 if bindings[identifier]['disposition'] not in ('source_equal','rebound'):continue
 for i,f in enumerate(p['facts']):
  fact=f['fact'].strip()
  if re.search(r'^(?:Các loại|Những loại|Danh sách|Nội dung|Quy cách|Yêu cầu|Điều kiện|Quy định về|Các yêu cầu|Thành phần hồ sơ)\b',fact,re.I):flags.append({'id':identifier,'packet_sha256':p['packet_sha256'],'fact_revision_sha256':p['fact_revision_sha256'],'fact_index':i,'fact':fact,'classification':'potential_generic_topic_fact_requires_contextual_review','verdict':None})
(root/'broader-generic-screen.json').write_text(json.dumps({'eligible_screened':235,'flags':flags,'not_a_semantic_verdict':True},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'drafts':len(drafts),'quote_visible':[d['all_quotes_visible'] for d in drafts],'generic_flags':len(flags)}))
