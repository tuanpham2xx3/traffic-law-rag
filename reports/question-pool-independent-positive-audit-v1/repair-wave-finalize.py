import json,re
from pathlib import Path
from tools.data.question_pool_campaign import rows,digest,sha
from tools.data.question_pool_semantic_review import capture
from tokenizers import Tokenizer
root=Path('reports/question-pool-independent-positive-audit-v1');old=json.loads((root/'repair-wave-v2/drafts.json').read_text(encoding='utf-8'));b={x['id']:x for x in rows(Path('reports/question-pool-source-rebind-v4/source-rebind.jsonl'))};p={x['id']:x for x in rows(Path('reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl'))};tok=Tokenizer.from_file('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
queries={
'authoring-wave-10':'Quy định chỉ cấp biển số cho người trúng đấu giá dẫn chiếu ngoại lệ tại điểm, khoản, điều nào của Luật Trật tự, an toàn giao thông đường bộ năm2024?',
'authoring-wave-13':'Quy định bãi bỏ Nghị định39/2023/NĐ-CP dẫn chiếu ngoại lệ tại điều nào của Nghị định156/2024/NĐ-CP?',
's500_0293':'Khi thực hiện nhiệm vụ tuần tra, kiểm soát, chỉ huy, điều khiển hoặc giải quyết tai nạn giao thông, trong tình huống cấp bách để bảo vệ an ninh quốc gia, trật tự, an toàn xã hội hoặc ngăn chặn thiệt hại đang/có nguy cơ xảy ra, người chỉ huy CSGT tại hiện trường được huy động những ai và tài sản gì?',
's500_0323':'Trong trường hợp cấp bách nhằm bảo vệ an ninh quốc gia, trật tự, an toàn xã hội hoặc ngăn chặn thiệt hại đang/có nguy cơ xảy ra khi thực hiện các nhiệm vụ giao thông được nêu trong đoạn trích, ai được huy động người, phương tiện, thiết bị dân sự?',
's500_0408':'Riêng biện pháp cảnh báo cho người tham gia giao thông khi phát hiện tình huống đột xuất có thể gây mất an toàn, phải thực hiện thế nào?',
's500_0440':'Đoạn quy định về đề nghị tổ chức, cá nhân nước ngoài hỗ trợ của người chỉ huy CSGT dẫn chiếu trường hợp cấp bách tại khoản nào và yêu cầu tuân theo các căn cứ pháp luật nào?',
's500_0018':'Đoạn quy định về đề nghị tổ chức, cá nhân nước ngoài hỗ trợ của người chỉ huy CSGT dẫn chiếu trường hợp cấp bách tại khoản nào và cho phép đề nghị những đối tượng nào?',
's500_0448':'Chỉ theo điểm a trong đoạn trích, khi nhận tin hư hỏng hạ tầng hoặc phát hiện nguy cơ mất an toàn công trình, CSGT phải xử lý, khắc phục hoặc kiến nghị thế nào?',
's500_0478':'Khi nhận thông tin nguy cơ hư hỏng hạ tầng hoặc phát hiện nguy cơ mất an toàn công trình, nếu cần thiết và không bảo đảm trật tự, an toàn giao thông, CSGT có được tạm đình chỉ hoạt động giao thông tuyến đường không?',
's500_0494':'Chỉ theo điểm a trong đoạn trích, người gây tai nạn phải dừng xe, cảnh báo, bảo vệ hiện trường, trợ giúp và báo tin thế nào, cho những nơi nào?',
's500_0138':'Theo câu đầu của đoạn trích, khi phát hiện tình huống được dẫn chiếu tại khoản1 thì cơ quan, tổ chức, cá nhân phải kịp thời báo cho những cơ quan nào?'}
for d in old:
 id=d['id'];original=p[id];binding=b[id];dest=binding['destinations'][0]
 d['source_family_gate']={'canonical_family':dest['canonical_family'],'protected':dest.get('protected'),'disposition':binding['disposition'],'train_admitted':False}
 if id in queries:d['query']=queries[id];d['blocker']=None;d['repair_classification']='bounded_query_and_fact_revision_no_new_coverage'
 if d.get('blocker') in ['unique_parent_article_heading_missing','body_not_exact_in_verified_article']:
  md=Path(dest['source_md_verified_path']);assert sha(md)==dest['source_file_sha256'];lines=md.read_text(encoding='utf-8').splitlines();art=dest['article_path']['article']
  heads=[(i,re.sub(r'^#+\s*','',line)) for i,line in enumerate(lines) if re.match(r'^(?:#+\s*)?'+re.escape(art)+r'[.\s]',line)]
  assert len(heads)==1,(id,heads)
  i,heading=heads[0];end=next((n for n in range(i+1,len(lines)) if re.match(r'^(?:#+\s*)?Điều \d+[.\s]',lines[n])),len(lines));article=re.sub(r'<!--.*?-->','','\n'.join(lines[i:end]),flags=re.S)
  assert ' '.join(original['source_context_for_scope_only'].split()) in ' '.join(article.split()),id
  d['passage']=heading+'\n\n'+original['source_context_for_scope_only'];d['source_proof']={'path':str(md),'sha256':sha(md),'heading_line':i+1,'heading_exact':heading,'body_verified_whitespace_equivalent_same_article':True,'source_not_mutated':True,'new_runtime_contract':'verified-parent-heading-plus-pinned-original-body-v1'};d['blocker']=None
 if id=='authoring-wave-10':d['facts']=[{'fact':'Ngoại lệ được dẫn chiếu tại điểm c khoản1 Điều38 Luật Trật tự, an toàn giao thông đường bộ năm2024.','quote':original['source_context_for_scope_only']}]
 if id=='authoring-wave-13':d['facts']=[{'fact':'Ngoại lệ được dẫn chiếu tại Điều28 của Nghị định156/2024/NĐ-CP.','quote':original['source_context_for_scope_only']}]
 captured=capture(tok,d['query'],d['passage']);d.update(captured);d['all_quotes_visible']=all(f['quote'] in captured['positive_visible'] for f in d['facts']);d['fact_revision_sha256']=digest({'query':d['query'],'facts':d['facts']});d['negative_labels_invalidated']=True;d['independent_review_pending']=True
 if not d['all_quotes_visible']:d['blocker']='quote_visibility_after_query_context_revision'
 d['draft_sha256']=digest({k:v for k,v in d.items() if k!='draft_sha256'})
out=root/'repair-wave-v3';out.mkdir();(out/'drafts.json').write_text(json.dumps(old,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'summary.json').write_text(json.dumps({'drafts':len(old),'pending_root_review':len(old),'quarantined':[{ 'id':d['id'],'blocker':d.get('blocker')} for d in old if d.get('blocker')],'revised_query_ids':list(queries),'source_family_all_unprotected':all(d['source_family_gate']['protected'] is False for d in old),'drafts_sha256':sha(out/'drafts.json'),'no_new_coverage_claim':True,'no_train_admission':True},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'drafts':len(old),'blocked':[d['id'] for d in old if d.get('blocker')],'all_quotes_visible':all(d['all_quotes_visible'] for d in old)}))
