import json,re
from pathlib import Path
from tools.data.question_pool_campaign import rows,digest,sha
from tools.data.question_pool_semantic_review import capture
from tokenizers import Tokenizer
root=Path('reports/question-pool-independent-positive-audit-v1');out=root/'repair-wave-v2';out.mkdir(exist_ok=False)
packets={p['id']:p for p in rows(Path('reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl'))};bindings={b['id']:b for b in rows(Path('reports/question-pool-source-rebind-v4/source-rebind.jsonl'))}
reviews=json.loads((root/'all223-positive-candidate-audit.json').read_text(encoding='utf-8'))['reviews'];old6={d['id']:d for d in json.loads((root/'repair-drafts/drafts.json').read_text(encoding='utf-8'))}
tokpath=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json');tok=Tokenizer.from_file(str(tokpath));drafts=[]
actor={'s500_0210','s500_0216','s500_0252','s500_0387','s500_0465','s500_0095','s500_0282','s500_0322','s500_0372','s500_0407','s500_0425','authoring-v3-07','authoring-wave-manual-02'}
quarantine={'authoring-wave-10','authoring-wave-13','s500_0293','s500_0323','s500_0440','s500_0018','s500_0408','s500_0448','s500_0494','s500_0478','s500_0138'}
for r in reviews:
 if r['positive_pass']:continue
 identifier=r['id'];p=packets[identifier];d=bindings[identifier]['destinations'][0]
 if identifier in old6:draft={**old6[identifier],'repair_classification':'draft_existing_six'};drafts.append(draft);continue
 passage=p['source_context_for_scope_only'];query=p['query'];proof={};blocked=None
 if identifier in actor:
  mdname=d.get('source_md_verified_path');md=Path(mdname) if mdname else None
  if md is None or not md.is_file() or sha(md)!=d.get('source_file_sha256'):blocked='verified_parent_markdown_missing'
  else:
   lines=md.read_text(encoding='utf-8').splitlines();joined='\n'.join(lines);article_no=d['article_path']['article'];heads=[(i,line) for i,line in enumerate(lines) if re.match(r'^#{1,6}\s+'+re.escape(article_no)+r'[.\s]',line)]
   if len(heads)!=1:blocked='unique_parent_article_heading_missing'
   else:
    n,h=heads[0];following=next((i for i in range(n+1,len(lines)) if lines[i].startswith('## ')),len(lines));article='\n'.join(lines[n:following])
    if passage not in article:blocked='body_not_exact_in_verified_article'
    else:
     heading=re.sub(r'^#+\s*','',h);passage=heading+'\n\n'+passage
     proof={'path':str(md),'sha256':sha(md),'heading_line':n+1,'heading_exact':heading,'body_in_same_article':True,'new_runtime_contract':'verified-parent-heading-plus-exactbody-v1'}
 if identifier in quarantine:blocked='query_scope_or_unseen_reference_requires_targeted_context_revision'
 if identifier=='wave-b-06':query='Biển số định dạng AAAAA (A>4) hoặc ABCDE (A<B<C<D<E, A>4) đấu giá lại sau lần thứ hai có giá khởi điểm bao nhiêu cho ô tô và xe mô tô, xe gắn máy?'
 if identifier in {'coverage_309dd7981b2d544d','s500_0476','s500_0032'}:
  facts=[{'fact':passage.removeprefix('8. '),'quote':passage}]
 elif identifier=='s500_0102' or identifier=='s500_0198' or identifier=='s500_0277':
  types=['giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường xe cơ giới','giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường xe máy chuyên dùng','giấy chứng nhận kiểm định khí thải xe mô tô, xe gắn máy'];facts=[{'fact':'Giấy chứng nhận kiểm định bao gồm '+t+'.','quote':t} for t in types]
 else:
  # Detailed exact normative clauses, never labels like 'requirements concerning X'.
  body=p['source_context_for_scope_only'];parts=[x.strip() for x in body.split(';') if x.strip()]
  facts=[{'fact':re.sub(r'^\d+\.\s*','',part).strip(),'quote':part} for part in parts]
  if len(facts)>6:blocked=blocked or 'atomic_fact_split_exceeds_draft_six_requires_targeted_review'
 captured=capture(tok,query,passage)
 visible=all(f['quote'] in captured['positive_visible'] for f in facts)
 if not visible:blocked=blocked or 'full_condition_or_quote_not_visible_after_parent_capture'
 drafts.append({'id':identifier,'parent_packet_sha256':p['packet_sha256'],'parent_fact_revision_sha256':p['fact_revision_sha256'],'query':query,'facts':facts,'passage':passage,**captured,'fact_revision_sha256':digest({'query':query,'facts':facts}),'tokenizer_sha256':sha(tokpath),'source_proof':proof,'all_quotes_visible':visible,'repair_classification':'quarantined_scope_draft' if blocked else 'source_relative_draft','blocker':blocked,'reason':r['reason'],'independent_review_pending':True,'old_verdict_invalidated':True,'train_admitted':False,'author':'Codex /root/pool_semantic_worker'})
(out/'drafts.json').write_text(json.dumps(drafts,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'manifest.json').write_text(json.dumps({'drafts':len(drafts),'candidate_unblocked':sum(not d.get('blocker') for d in drafts),'quarantined':sum(bool(d.get('blocker')) for d in drafts),'inputs':{'audit':sha(root/'all223-positive-candidate-audit.json'),'source_binding':sha(Path('reports/question-pool-source-rebind-v4/source-rebind.jsonl'))},'drafts_sha256':sha(out/'drafts.json'),'independent_review_pending':True,'no_source_edit':True,'no_api_calls':True},indent=2),encoding='utf-8')
print(json.dumps({'drafts':len(drafts),'unblocked':sum(not d.get('blocker') for d in drafts),'quarantined':sum(bool(d.get('blocker')) for d in drafts)}))
