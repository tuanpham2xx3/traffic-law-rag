"""Create a source-bound corrective derivative; never mutate admitted parents."""
from __future__ import annotations
import argparse, copy, hashlib, json, re, unicodedata
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data.amendment_train_split import audit_split
from tools.data.source_relative_split_audit import graph_components,base_doc

ROOT=Path(__file__).resolve().parents[2]
H=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
PARENT=H/'source-relative-question-wave9-train-admission-v2'
OUT=ROOT/'reports/train332-recovery-v4'
TOKENIZER=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
CORE=ROOT/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
P1=ROOT/'reports/reranker-balanced-v1/P1-split-v3'
PROTECTED={'gold_blocked','heldout','validation','test'}

QUERY_EDITS={
 'coverage_7693d9d003e094a7':'Cơ quan nào chủ trì, phối hợp với các bộ, ngành liên quan thực hiện hợp tác quốc tế về trật tự, an toàn giao thông đường bộ?',
 's500_0018':'Trong trường hợp cấp bách, người chỉ huy trực tiếp của Cảnh sát giao thông tại hiện trường được đề nghị đối tượng nào hỗ trợ thực hiện nhiệm vụ?',
 's500_0048':'Khi khách hàng yêu cầu kiểm định xe ngoài cơ sở đăng kiểm, các chi phí phát sinh thêm được xác định trên cơ sở nào?',
 's500_0068':'Vụ tai nạn giao thông chưa xác định có dấu hiệu tội phạm thì kiểm tra những chất gì đối với người lái xe liên quan?',
 's500_0248':'Xe mô tô, xe gắn máy chở hàng xếp vượt phía trước và phía sau xe thì ban ngày và ban đêm phải báo hiệu ra sao?',
 's500_0278':'Cơ quan nào chủ trì lồng ghép kiến thức pháp luật về trật tự, an toàn giao thông đường bộ vào chương trình giảng dạy mầm non, phổ thông?',
 's500_0318':'Khi xảy ra tai nạn giao thông đường bộ có người chết, cần phải làm gì với hiện trường và thi thể?',
 's500_0468':'Khi phương tiện, thiết bị dân sự được huy động bị thiệt hại, ai giải quyết đền bù và người chỉ huy phải hoàn trả khi nào?',
 'wave-b-05':'Những loại biển số xe nào được đưa ra đấu giá theo Nghị định 156/2024/NĐ-CP?',
 'next50-004':'Các báo cáo khảo sát đường bộ và hoàn thành gia cường được lập trước khi Thông tư 19/2026/TT-BXD có hiệu lực có tiếp tục dùng để cấp giấy phép lưu hành xe không?',
 'next50-006':'Theo Nghị định 67/2023/NĐ-CP, doanh nghiệp bảo hiểm phải hạch toán tách biệt những khoản nào liên quan đến bảo hiểm bắt buộc?',
 'wave6-train-043':'Nếu văn bản được Thông tư 12/2025/TT-BXD dẫn chiếu bị sửa đổi, bổ sung hoặc thay thế thì áp dụng quy định nào?',
 'wave8b-006':'Những xe nào được xếp vào nhóm xe làm nhiệm vụ trong tình trạng khẩn cấp khi lắp đặt, sử dụng thiết bị phát tín hiệu ưu tiên?',
 'wave8b-026':'Quy trình điện tử được bổ sung tại khoản 7 Điều 64 bởi Điều 34 Nghị định 218/2026/NĐ-CP dùng để cấp những loại giấy phép nào?',
 'wave9-013':'Khi cấp Giấy phép liên vận giữa Việt Nam, Lào và Campuchia, Cục Đường bộ Việt Nam cấp phép cho những loại phương tiện thương mại nào?',
 'wave9-019':'Phòng Cảnh sát giao thông thực hiện những nhiệm vụ gì trong quy trình cấp IDP?',
 'wave9-021':'Việc hướng dẫn chế độ, chính sách khi sử dụng dịch vụ vận tải bằng ô tô nhắc tới những nhóm hành khách nào?',
 'wave9-022':'Theo Điều 19 Nghị định 218/2026/NĐ-CP sửa đổi khoản 4 Điều 43, đơn vị kinh doanh vận tải có thể nộp hồ sơ theo những hình thức nào?',
 'wave9-028':'Trong quản lý đơn vị cung cấp phần mềm hỗ trợ kết nối vận tải, Bộ Thông tin và Truyền thông phối hợp với những bộ nào?',
 'wave9-032':'Theo Nghị định 67/2023/NĐ-CP, các bộ, cơ quan phối hợp với Bộ Tài chính để hướng dẫn, tuyên truyền thực hiện nội dung gì?',
 'wave9-039':'Theo Nghị định 67/2023/NĐ-CP, Bộ Tư lệnh Bộ đội Biên phòng phối hợp với Bộ Tài chính để tổ chức thực hiện chương trình nào?',
 'wave9-044':'Theo Điều 24 Thông tư 12/2025/TT-BXD, điều kiện về địa chỉ của tổ chức, cá nhân đề nghị cấp giấy phép lưu hành xe là gì?',
 'wave9-047':'Trong thực hiện bảo hiểm bắt buộc trách nhiệm dân sự chủ xe cơ giới, việc kiểm tra, giám sát doanh nghiệp bảo hiểm được phối hợp với cơ quan nào?',
 'wave9-048':'Giấy phép lái xe quốc gia bị tẩy xóa làm thiếu thông tin hoặc khác biệt về nhận dạng có được dùng để cấp IDP không?',
}
FACT_EDITS={'wave9-019':'Phòng Cảnh sát giao thông tiếp nhận hồ sơ cấp IDP, chuyển dữ liệu đến Cục Cảnh sát giao thông, in và trả IDP.'}
UNITS={
 'wave9-036':{'kind':'appendix_table','doc':'TT-12-2025-BCA','appendix':'IV',
   'family':'TT-12-2025-BCA::appendix_IV::bai_sat_hach_ket_thuc',
   'chunk_id':'TT-12-2025-BCA::appendix_IV::bai_sat_hach_ket_thuc::loi_5a::verified_p58',
   'section':'k) Bài sát hạch: kết thúc','item':'5(a)','page':58},
 'next50-015':{'kind':'appendix_table','doc':'ND-67-2023','appendix':'I',
   'family':'ND-67-2023::appendix_I::xe_oto_chuyen_dung',
   'chunk_id':'ND-67-2023::appendix_I::xe_oto_chuyen_dung::xe_cuu_thuong::verified_p54',
   'section':'3. Xe ô tô chuyên dùng','item':'a','page':54},
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def textsha(x):return hashlib.sha256(x.encode()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def jsonl(p,x):p.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in x),encoding='utf-8')
def norm(x):return ' '.join(unicodedata.normalize('NFC',re.sub(r'<!--[\s\S]*?-->',' ',x)).split())
def passage(c):return c.get('candidate_passage_visible') or c.get('passage') or c.get('candidate_passage') or ''
def cid(c):return c.get('chunk_id') or c.get('candidate_chunk_id') or c.get('positive_chunk_id')
def family(c):return c.get('canonical_family') or c.get('candidate_family')

def appendix_location(c):
 md=c.get('source_md')
 if not md:return None
 s=(ROOT/md).read_text(encoding='utf-8');body=norm(passage(c));sn=norm(s)
 if not body or body not in sn:return None
 boundaries=[]
 for m in re.finditer(r'(?mi)^\s*(?:#{1,6}\s*)?Phụ lục\s+([IVXLC0-9]+)\b([^\n]*)',s):
  rest=m.group(2).strip().strip('*').strip()
  if not rest or (rest.split()[0].isupper() and len(rest.split()[0])>1):boundaries.append((len(norm(s[:m.start()])),m.group(1).upper()))
 if not boundaries:return None
 at=sn.find(body)
 if at<boundaries[0][0]:return None
 eligible=[b for b in boundaries if b[0]<=at]
 return eligible[-1][1] if eligible else None

def context_gate(row):
 errors=[];positive=row['positive'];qid=row['id']
 if qid in UNITS:
  u=UNITS[qid];ap=positive.get('article_path') or {}
  if row.get('canonical_family')!=u['family'] or ap.get('article') or ap.get('appendix')!=f"Phụ lục {u['appendix']}":
   errors.append('appendix_has_wrong_article_or_family')
 if qid=='wave9-019':
  s=Path(positive['source_md']).read_text(encoding='utf-8')
  if not re.search(r'(?m)^Điều 36\. Trách nhiệm Phòng Cảnh sát giao thông',s):errors.append('source_actor_heading_missing')
  if 'cấp xã' in row['query'] or not row['query'].startswith('Phòng Cảnh sát giao thông '):errors.append('question_actor_does_not_match_source')
 return errors

def source_receipt(row,core):
 c=row['positive'];text=passage(c);q=row['id']
 if not c.get('source_revision_sha256'):
  snap=core.get(cid(c))
  if not snap or snap['text']!=text or textsha(snap['text'])!=c.get('source_sha256'):raise ValueError('legacy_snapshot:'+q)
  return {'id':q,'kind':'pinned_chunk_snapshot','chunk_id':cid(c),'text_sha256':textsha(text),'snapshot':str(CORE.relative_to(ROOT)),'verdict':'PASS'}
 source=ROOT/c['source_md'];s=source.read_text(encoding='utf-8')
 if sha(source)!=c['source_revision_sha256']:raise ValueError('source_hash:'+q)
 if q in UNITS:
  u=UNITS[q];matches=list(re.finditer(r'(?mi)^\s*(?:#{1,6}\s*)?Phụ lục\s+([IVXLC0-9]+)\s*$',s))
  m=next(m for m in matches if m.group(1).upper()==u['appendix']);end=next((x.start() for x in matches if x.start()>m.start()),len(s));section=s[m.start():end]
  if norm(text) not in norm(section):raise ValueError('appendix_span:'+q)
  return {'id':q,'kind':'appendix_table','source_md':c['source_md'],'source_sha256':sha(source),'appendix':u['appendix'],'physical_pdf_page':u['page'],'section':u['section'],'item':u['item'],'quote_sha256':textsha(text),'verdict':'PASS'}
 number=re.search(r'::dieu_(\d+[a-z]?)',row['canonical_family'])
 if not number:raise ValueError('article_family:'+q)
 headings=list(re.finditer(r'(?m)^\s*(?:#{1,6}\s*)?Điều\s+(\d+[a-z]?)\.\s*[^\n]+',s))
 matching=[(i,m) for i,m in enumerate(headings) if m.group(1)==number.group(1)]
 witnesses=[]
 for i,m in matching:
  end=headings[i+1].start() if i+1<len(headings) else len(s);section=s[m.start():end]
  if all(norm(f['quote']) in norm(section) for f in row['required_facts']):
   witnesses.append({'heading':m.group(0).strip(),'raw_start':m.start(),'raw_end':end,'all_fact_quotes_in_article':True,'full_passage_contiguous':norm(text) in norm(section)})
 if not witnesses:raise ValueError('facts_not_in_declared_article:'+q)
 return {'id':q,'kind':'normative_article','source_md':c['source_md'],'source_sha256':sha(source),'article':number.group(1),'witnesses':witnesses,'verdict':'PASS'}

def run():
 if OUT.exists():raise FileExistsError(OUT)
 if _verify_manifest(ROOT,PARENT):raise ValueError('parent_manifest')
 originals=rows(PARENT/'train.jsonl');core={r['chunk_id']:r for r in rows(CORE)}
 mining=ROOT/'reports/train332-negative-mining-v2'
 slate=rows(mining/'review-slate50.jsonl');mined_chunks={r['chunk_id']:r for r in rows(mining/'train-only-chunks.jsonl')}
 replacement=mined_chunks[slate[7]['candidate_chunk_id']]
 if replacement['canonical_family']!='ND-218-2026::dieu_34' or 'quy trình điện tử' not in replacement['text']:raise ValueError('positive_repair_witness')
 tokenizer=Tokenizer.from_file(str(TOKENIZER));tokenizer.no_truncation()
 regression={qid:context_gate(next(r for r in originals if r['id']==qid)) for qid in ['wave9-019',*UNITS]}
 if any(not errors for errors in regression.values()):raise ValueError('regression_did_not_detect_parent_defects')
 protected={r['canonical_family'] for r in read(P1/'split-decisions.json') if r.get('canonical_family') and r['split'] in PROTECTED}
 for component in read(P1/'component-registry.json'):
  protected.update(component.get('gold_members',[]))
  if component.get('split') in PROTECTED:protected.update(component.get('families',[]))
 evalrows=rows(H/'eval-rebind-v8/candidate-pairs.jsonl')
 owners,_=graph_components(read(H/'final-acceptance-v13/all-edge-dispositions.json'))
 protected.update(c['canonical_family'] for r in evalrows for c in r.get('candidates',[]) if c.get('canonical_family'))
 old_to_unit={cid(next(r for r in originals if r['id']==qid)['positive']):u for qid,u in UNITS.items()}
 corrected=[];changes=[];receipts=[];pairs=[];candidate_rebindings=[];candidate_sources=[];unit_migrations={}
 topic_alias={'road_infrastructure':'infrastructure_safety','inspection':'inspection_technical','fees':'fees_finance'}
 for old in originals:
  r=copy.deepcopy(old);qid=r['id'];r.pop('original_label_row',None)
  r['lineage']={'parent_package':str(PARENT.relative_to(ROOT)),'parent_row_sha256':digest(old),'parent_question_id':qid}
  r['schema']='source-relative-reranker-corrective-row-v1';r['admission_revision']=OUT.name
  if qid in QUERY_EDITS:r['query']=QUERY_EDITS[qid]
  if qid in FACT_EDITS:r['required_facts'][0]['fact']=FACT_EDITS[qid]
  if qid=='wave8b-026':
   oldid=cid(r['positive']);r['positive'].update({k:v for k,v in replacement.items() if k not in {'text','doc_role'}})
   r['positive'].update(passage=replacement['text'],candidate_passage_visible=replacement['text'],passage_sha256=textsha(replacement['text']),prior_misbound_chunk_id=oldid)
   r['required_facts'][0]['quote']=replacement['text']
  oldtopic=r.get('topic') or r['positive'].get('topic');r['topic']=topic_alias.get(oldtopic,oldtopic)
  if qid in UNITS:r['canonical_family']=UNITS[qid]['family']
  facts=r['required_facts'];revision=digest(facts)
  current_candidates=[r['positive'],*r['verified_negatives']]
  for i,c in enumerate(current_candidates):
   c['query']=r['query'];c['fact_revision_sha256']=revision;c['fact_strings']=[f['fact'] for f in facts]
   c['current_split']='train';c['candidate_split']='train';c['train_admitted']=True
   if cid(c) in old_to_unit:
    u=old_to_unit[cid(c)];previous_id=cid(c)
    c['chunk_id']=u['chunk_id'];c['canonical_family']=u['family']
    for k in ['candidate_chunk_id','positive_chunk_id']:
     if k in c:c[k]=u['chunk_id']
    if 'candidate_family' in c:c['candidate_family']=u['family']
    c['article_path']={'appendix':f"Phụ lục {u['appendix']}",'article':None,'chapter':None,'clause':None,'point':None,'section':u['section'],'table':u['section'],'appendix_item':u['item']}
    c['source_unit_kind']='appendix_table';c['prior_mislabelled_chunk_id']=previous_id
    candidate_rebindings.append({'query_id':qid,'candidate_index':i,'old_chunk_id':previous_id,'new_chunk_id':u['chunk_id']})
    unit_migrations[previous_id]=u
   elif appendix_location(c):
    if i==0:raise ValueError('unexpected_appendix_positive_requires_manual_review:'+qid)
    roman=appendix_location(c);previous_id=cid(c);doc=(family(c) or r['canonical_family']).split('::')[0];unit_hash=textsha(passage(c))[:12]
    u={'kind':'appendix_form_or_table','family':f'{doc}::appendix_{roman}::source_unit_{unit_hash}','chunk_id':f'{doc}::appendix_{roman}::source_unit_{unit_hash}::source_bound','appendix':roman,'section':'exact_literal_negative_source_unit'}
    c.update(chunk_id=u['chunk_id'],canonical_family=u['family'],source_unit_kind=u['kind'],prior_mislabelled_chunk_id=previous_id,
             article_path={'appendix':f'Phụ lục {roman}','article':None,'chapter':None,'clause':None,'point':None,'section':u['section'],'table':None})
    for k in ['candidate_chunk_id','positive_chunk_id']:
     if k in c:c[k]=u['chunk_id']
    if 'candidate_family' in c:c['candidate_family']=u['family']
    unit_migrations[previous_id]=u
    candidate_rebindings.append({'query_id':qid,'candidate_index':i,'old_chunk_id':previous_id,'new_chunk_id':u['chunk_id'],'kind':u['kind']})
   f=family(c) or (r['canonical_family'] if i==0 else None)
   if not f:raise ValueError('candidate_family_missing:'+qid+':'+str(i))
   if f in protected:raise ValueError('protected_candidate:'+qid+':'+f)
   c['canonical_family']=f
   source_doc=base_doc(f.split('::')[0]);c['source_group']=owners.get(source_doc,'source-doc-group::'+source_doc)
   c['source_group_basis']='actual_candidate_document_relation_component'
   text=passage(c);c['pair_tokens']=len(tokenizer.encode(r['query'],text).ids)
   md=c.get('source_md') or c.get('candidate_source_md')
   if md:
    source=ROOT/md;st=source.read_text(encoding='utf-8');expected=c.get('source_revision_sha256')
    if expected and sha(source)!=expected:raise ValueError('candidate_source_file_hash:'+qid)
    pieces=[norm(x) for x in re.split(r'\n\s*\n',text) if norm(x)]
    if norm(text) not in norm(st) and not all(x in norm(st) for x in pieces):raise ValueError('candidate_source_span:'+qid+':'+str(i))
    sourceproof={'source_md':str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else str(source),'source_file_sha256':sha(source),'whole_passage_contiguous':norm(text) in norm(st),'assembled_literal_source_segments':len(pieces)}
   else:
    source=core.get(cid(c))
    if not source or norm(text) not in norm(source['text']):raise ValueError('candidate_legacy_snapshot:'+qid+':'+str(i))
    sourceproof={'snapshot':str(CORE.relative_to(ROOT)),'snapshot_chunk_id':cid(c),'snapshot_chunk_text_sha256':textsha(source['text'])}
   candidate_sources.append({'query_id':qid,'candidate_index':i,'chunk_id':cid(c),'canonical_family':f,'passage_sha256':textsha(text),'source_proof':sourceproof,'verdict':'PASS_SOURCE_BINDING'})
   if c['pair_tokens']>384:raise ValueError('pair384:'+qid+':'+str(i))
   if i and any(len(norm(x['quote']))>30 and norm(x['quote']) in norm(text) for x in facts):raise ValueError('negative_contains_fact:'+qid)
   pairs.append({'query_id':qid,'query':r['query'],'passage':text,'label':1.0 if i==0 else 0.0})
  r['candidates']=copy.deepcopy(current_candidates);r['fact_revision_sha256']=revision
  if context_gate(r):raise ValueError({'context_gate':qid,'errors':context_gate(r)})
  receipt=source_receipt(r,core);receipts.append(receipt)
  r['source_context_receipt_sha256']=digest(receipt)
  if r['query']!=old['query'] or r['canonical_family']!=old['canonical_family'] or r['required_facts']!=old['required_facts']:
   changes.append({'id':qid,'old_query':old['query'],'new_query':r['query'],'old_family':old['canonical_family'],'new_family':r['canonical_family'],'facts_changed':r['required_facts']!=old['required_facts'],'verdict':'PASS_SOURCE_CONTEXT_REVIEW'})
  corrected.append(r)
 # Merge the core and expansion ledgers rather than silently omitting the core.
 decisions={r['chunk_id']:copy.deepcopy(r) for r in read(P1/'split-decisions.json')}
 for r in read(PARENT/'split-decisions.json'):
  if r['chunk_id'] in decisions and decisions[r['chunk_id']]['split']!=r['split']:raise ValueError('core_expansion_split_collision')
  decisions[r['chunk_id']]=copy.deepcopy(r)
 for oldid,u in unit_migrations.items():
  if oldid in decisions:
   if decisions[oldid]['split'] in PROTECTED:raise ValueError('protected_old_unit_migration')
   decisions[oldid].update(canonical_family=None,split='excluded_noncanonical',train_admitted=False,reason='misclassified_appendix_source_unit_rebound',replacement_chunk_id=u['chunk_id'])
 stale={next(r for r in originals if r['id']==qid)['canonical_family'] for qid in UNITS}
 if stale & {r['canonical_family'] for r in corrected}:raise ValueError('stale_family_still_used')
 demoted=0
 for d in decisions.values():
  if d.get('canonical_family') in stale:
   if d['split'] in PROTECTED:raise ValueError('cannot_revert_protected')
   demoted+=d['split']=='train';d.update(split='quarantine',train_admitted=False,reason='mislabelled_appendix_query_rebound_to_exact_source_unit',admission_revision=OUT.name)
 components=copy.deepcopy(read(PARENT/'family-component-registry.json'))
 for c in components:
  if set(c.get('families',[]))&stale:
   if not set(c['families'])<=stale:raise ValueError('stale_family_has_shared_component')
   c.update(split='quarantine',train_admitted=False)
 for u in UNITS.values():
  comp='verified-source-unit::'+u['family']
  decisions[u['chunk_id']]={'chunk_id':u['chunk_id'],'canonical_family':u['family'],'component_id':comp,'split':'train','train_admitted':True,'reason':'label_bound_pdf_verified_appendix_unit','admission_revision':OUT.name}
  components.append({'component_id':comp,'families':[u['family']],'split':'train','train_admitted':True,'gold_members':[]})
 # Earlier admission branches preserved labels but did not merge all prior
 # label-bound split promotions. Reconcile only the current reviewed examples,
 # after source proofs and protected-family checks above, not all quarantine.
 required_families={family(c) for r in corrected for c in [r['positive'],*r['verified_negatives']]}
 reconciliations=[]
 for r in corrected:
  for c in [r['positive'],*r['verified_negatives']]:
   k=cid(c);f=family(c)
   if k not in decisions:
    decisions[k]={'chunk_id':k,'canonical_family':f,'component_id':'new::'+f,'split':'quarantine','train_admitted':False,'reason':'literal_source_bound_derived_chunk_from_prior_admission'}
   if decisions[k].get('canonical_family')!=f:raise ValueError('candidate_ledger_family_mismatch:'+r['id'])
 for d in decisions.values():
  if d.get('canonical_family') in required_families and d['split']!='train':
   if d['split'] in PROTECTED:raise ValueError('cannot_reconcile_protected_family')
   reconciliations.append({'chunk_id':d['chunk_id'],'canonical_family':d['canonical_family'],'previous_split':d['split']})
   d.update(split='train',train_admitted=True,reason='reconciled_existing_source_and_label_bound_dataset',admission_revision=OUT.name)
 for c in components:
  fs=set(c.get('families',[]))
  if fs & required_families:
   if c.get('gold_members') or c.get('split') in PROTECTED:raise ValueError('protected_component_reconciliation')
   c.update(split='train',train_admitted=True)
 covered={f for c in components for f in c.get('families',[])}
 for f in sorted(required_families-covered):
  components.append({'component_id':'new::'+f,'families':[f],'split':'train','train_admitted':True,'gold_members':[]})
 for r in corrected:
  for c in [r['positive'],*r['verified_negatives']]:
   if decisions[cid(c)]['split']!='train':raise ValueError('final_candidate_not_train:'+r['id'])
 split=audit_split(list(decisions.values()),components)
 if not split['passed']:raise ValueError({'split':split})
 if len(corrected)!=332 or len(pairs)!=1041:raise ValueError('counts')
 OUT.mkdir(parents=True)
 jsonl(OUT/'train.jsonl',corrected);jsonl(OUT/'training-pairs.jsonl',pairs);jsonl(OUT/'source-context-receipts.jsonl',receipts)
 jsonl(OUT/'change-ledger.jsonl',changes);jsonl(OUT/'candidate-source-rebindings.jsonl',candidate_rebindings)
 jsonl(OUT/'candidate-source-receipts.jsonl',candidate_sources);jsonl(OUT/'prior-admission-split-reconciliation.jsonl',reconciliations)
 write(OUT/'split-decisions.json',list(decisions.values()));write(OUT/'family-component-registry.json',components);write(OUT/'split-isolation-audit.json',split)
 write(OUT/'regression-checks.json',{'parent_rejected':regression,'corrected_errors':{qid:context_gate(next(r for r in corrected if r['id']==qid)) for qid in regression}})
 summary={'gate':'PASS_TRAIN332_SOURCE_CORRECTION','train_queries':len(corrected),'pairs':len(pairs),'changed_questions':len(changes),'source_context_passes':len(receipts),'candidate_source_bindings':len(candidate_sources),'prior_admission_chunk_splits_reconciled':len(reconciliations),'appendix_positive_units_rebound':2,'appendix_source_units_rebound':len(unit_migrations),'candidate_rebindings':len(candidate_rebindings),'incorrect_family_train_chunk_promotions_reverted':demoted,'max_pair_tokens':max(c['pair_tokens'] for r in corrected for c in [r['positive'],*r['verified_negatives']]),'pair_truncations':0,'protected_candidate_families':0,'all_actual_candidate_chunks_train':True,'ascii_only_queries':sum(r['query'].isascii() for r in corrected),'topic_counts':dict(Counter(r['topic'] for r in corrected)),'model_trained':False,'next_gate':'UNIFIED33_ELIGIBILITY_AND_NEGATIVE_RETRIEVAL_REVIEW','parent_mutated':False}
 write(OUT/'summary.json',summary)
 generator=OUT/'generator.py';generator.write_bytes(Path(__file__).read_bytes())
 inputs=[PARENT/'manifest.json',PARENT/'train.jsonl',PARENT/'split-decisions.json',CORE,TOKENIZER,P1/'manifest.json',P1/'split-decisions.json',P1/'component-registry.json',H/'eval-rebind-v8/manifest.json',H/'eval-rebind-v8/candidate-pairs.jsonl',H/'final-acceptance-v13/all-edge-dispositions.json',generator]
 inputs.extend([mining/'manifest.json',mining/'review-slate50.jsonl',mining/'train-only-chunks.jsonl'])
 inputs.extend({ROOT/r['positive']['source_md'] for r in corrected if r['positive'].get('source_md')})
 write(OUT/'manifest.json',{'inputs':{str(p.resolve()):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file()},'train_data_corrected':True,'model_trained':False})
 if _verify_manifest(ROOT,OUT):raise ValueError('output_manifest')
 print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':run()
