"""Read-only full structural audit plus explicit semantic findings for TRAIN332."""
from __future__ import annotations
import collections, hashlib, json, re, unicodedata
from pathlib import Path
from tokenizers import Tokenizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from tools.data.amendment_train_promotion import _verify_manifest

ROOT=Path(__file__).resolve().parents[2]
H=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
PACKAGE=H/'source-relative-question-wave9-train-admission-v2'
OUT=ROOT/'reports/train332-quality-audit-v3'
LEGACY_CORPUS=ROOT/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
TOKENIZER=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
def norm(s):return ' '.join(unicodedata.normalize('NFC',re.sub(r'<!--[\s\S]*?-->',' ',s)).split())
def key(s):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFC',s).casefold()))
def write(name,v):
 p=OUT/name
 p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def jsonl(name,v):(OUT/name).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in v),encoding='utf-8')
def passage(c):return c.get('candidate_passage_visible') or c.get('passage') or c.get('candidate_passage') or ''
def resolve_source(c):
 loc=c.get('source_locator') or {}; value=c.get('source_md') or loc.get('source_md')
 if not value:return None,'absent'
 p=Path(value)
 if not p.is_absolute():p=ROOT/p
 if p.is_file():return p,'direct'
 if not Path(value).is_absolute():
  sibling=ROOT.parent/'GP-corpus-clean-v2'/value
  if sibling.is_file():return sibling,'sibling_workspace_fallback'
 return p,'missing'

def main():
 if OUT.exists():raise FileExistsError(OUT)
 OUT.mkdir(parents=True)
 data=rows(PACKAGE/'train.jsonl');pairs=rows(PACKAGE/'training-pairs.jsonl')
 legacy_chunks={r['chunk_id']:r for r in rows(LEGACY_CORPUS)}
 issues=[]; audit=[]; source_cache={}; query_groups=collections.defaultdict(list);fact_groups=collections.defaultdict(list)
 tok=Tokenizer.from_file(str(TOKENIZER));tok.no_truncation()
 for r in data:
  qid=r['id'];q=r['query'];pos=r['positive'];ptext=passage(pos);facts=r.get('required_facts') or []
  query_groups[key(q)].append(qid)
  for f in facts:fact_groups[key(f['fact'])].append(qid)
  source,state=resolve_source(pos);expected=pos.get('source_revision_sha256') or pos.get('source_sha256')
  result={'id':qid,'canonical_family':r.get('canonical_family'),'query':q,'topic':r.get('topic') or pos.get('topic'),
          'source_resolution':state,'source_path':str(source) if source else None,'source_hash_expected':expected,
          'positive_tokens':len(tok.encode(q,ptext).ids),'fact_count':len(facts),'negative_count':len(r['verified_negatives'])}
  if state=='sibling_workspace_fallback':issues.append({'id':qid,'kind':'source_requires_sibling_workspace','severity':'provenance','path':str(source)})
  if source and source.is_file():
   if source not in source_cache:source_cache[source]=(source.read_text(encoding='utf-8'),sha(source))
   text,actual=source_cache[source]
   if pos.get('source_revision_sha256'):
    result['source_hash_kind']='markdown_file'
    result['source_hash_matches']=expected==actual
    if expected!=actual:issues.append({'id':qid,'kind':'source_file_hash_mismatch','severity':'high','expected':expected,'actual':actual,'path':str(source)})
   else:
    snapshot=legacy_chunks.get(pos.get('positive_chunk_id'))
    snapshot_text=(snapshot or {}).get('text','')
    result['source_hash_kind']='legacy_snapshot_chunk_text'
    result['source_hash_matches']=hashlib.sha256(snapshot_text.encode()).hexdigest()==expected
    result['positive_snapshot_exact_match']=ptext==snapshot_text
    if not result['source_hash_matches'] or not result['positive_snapshot_exact_match']:
     issues.append({'id':qid,'kind':'legacy_chunk_snapshot_mismatch','severity':'high'})
   textn=norm(text); pn=norm(ptext);at=textn.find(pn)
   result['positive_contiguous_in_source']=at>=0
   if at<0:
    if pos.get('source_revision_sha256'):
     all_quotes_present=all(norm(f.get('quote','')) in textn for f in facts)
     issues.append({'id':qid,'kind':'assembled_positive_requires_span_mapping' if all_quotes_present else 'positive_source_quote_recheck','severity':'review' if all_quotes_present else 'high'})
    else:issues.append({'id':qid,'kind':'legacy_markdown_locator_differs_from_pinned_snapshot','severity':'provenance'})
   if at>=0:
    # Locate using whitespace-normalized offsets; headings are normalized the same way.
    hs=[]
    for m in re.finditer(r'(?m)^\s*(?:#{1,6}\s*)?\u0110i\u1ec1u\s+(\d+[a-z]?)\.\s*[^\n]+',text):
     off=len(norm(text[:m.start()]));hs.append((off,m.group(1),m.group(0).strip()))
    owners=[h for h in hs if h[0]<=at]
    if owners:
     result['nearest_source_article']=owners[-1][2]
     family_no=re.search(r'::dieu_(\d+[a-z]?)',r.get('canonical_family',''))
     occurrences=[];start=0
     while True:
      found=textn.find(pn,start)
      if found<0:break
      oo=[h for h in hs if h[0]<=found]
      occurrences.append({'offset':found,'article':oo[-1][1] if oo else None})
      start=found+max(1,len(pn))
     result['source_span_occurrences']=occurrences
     if family_no and family_no.group(1) not in {x['article'] for x in occurrences}:
      issues.append({'id':qid,'kind':'no_occurrence_under_declared_article','severity':'high','family':r['canonical_family'],'occurrences':occurrences})
     elif len({x['article'] for x in occurrences})>1:
      issues.append({'id':qid,'kind':'same_source_span_under_multiple_articles','severity':'review','family':r['canonical_family'],'occurrences':occurrences})
    annex=[]
    for m in re.finditer(r'(?mi)^\s*(?:#{1,6}\s*)?(?:\*\*)?Ph\u1ee5 l\u1ee5c\s+[IVXLC0-9]+\s*(?:\*\*)?\s*$',text):
     annex.append((len(norm(text[:m.start()])),m.group(0).strip()))
    before=[a for a in annex if a[0]<=at]
    result['after_standalone_appendix_heading']=bool(before)
    if before:issues.append({'id':qid,'kind':'appendix_passage_with_article_family','severity':'high','family':r.get('canonical_family'),'appendix_heading':before[-1][1],'query':q})
  else:
   issues.append({'id':qid,'kind':'source_missing','severity':'high','path':str(source)})
  for fi,f in enumerate(facts):
   if norm(f.get('quote','')) not in norm(ptext):issues.append({'id':qid,'kind':'fact_quote_not_literal_in_positive','severity':'review','fact_index':fi})
   if pos.get('source_revision_sha256') and source and source.is_file() and norm(f.get('quote','')) not in norm(source_cache[source][0]):
    issues.append({'id':qid,'kind':'fact_quote_not_literal_in_source','severity':'high','fact_index':fi})
  if re.search(r'\u0111o\u1ea1n tr\u00edch|kho\u1ea3n n\u00e0y|\u0111i\u1ec3m n\u00e0y|Th\u00f4ng t\u01b0 n\u00e0y|Ngh\u1ecb \u0111\u1ecbnh n\u00e0y|theo quy \u0111\u1ecbnh n\u00e0y|theo kho\u1ea3n \d+ \u0111\u01b0\u1ee3c s\u1eeda',q,re.I):
   issues.append({'id':qid,'kind':'query_context_dependency_heuristic','severity':'review','query':q})
  if result['positive_tokens']>384:issues.append({'id':qid,'kind':'positive_pair_exceeds_384','severity':'high','tokens':result['positive_tokens']})
  for ni,n in enumerate(r['verified_negatives']):
   nt=passage(n)
   if norm(nt)==norm(ptext):issues.append({'id':qid,'kind':'negative_equals_positive','severity':'critical','negative_index':ni})
   for fi,f in enumerate(facts):
    quote=norm(f.get('quote',''))
    if len(quote)>=30 and quote in norm(nt):issues.append({'id':qid,'kind':'negative_contains_target_quote','severity':'high','negative_index':ni,'fact_index':fi,'candidate_family':n.get('canonical_family') or n.get('candidate_family')})
  audit.append(result)
 normalized=[key(r['query']) for r in data]
 matrix=cosine_similarity(TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5)).fit_transform(normalized))
 near=[]
 for i in range(len(data)):
  for j in range(i+1,len(data)):
   if matrix[i,j]>=0.85:near.append({'a':data[i]['id'],'b':data[j]['id'],'cosine':float(matrix[i,j]),'query_a':data[i]['query'],'query_b':data[j]['query']})
 pair_lengths=[len(tok.encode(x['query'],x['passage']).ids) for x in pairs]
 doccounts=collections.Counter(r['canonical_family'].split('::')[0] for r in data)
 effective=collections.Counter(r.get('topic') or r['positive'].get('topic') for r in data)
 confirmed=[
 {'id':'wave9-019','severity':'high','kind':'confirmed_wrong_actor','evidence':'The positive source is Article 36, Trách nhiệm Phòng Cảnh sát giao thông; the query incorrectly assigns the task to a commune reception officer. Repair the query and rejudge labels.'},
 {'id':'wave9-036','severity':'high','kind':'confirmed_appendix_mislabelled_as_article','evidence':'Physical PDF p58 is an appendix driving-test scoring table. Article 39 is Trách nhiệm thi hành at pp32-33. The 05-point fact is visible, but the canonical family/article locator is wrong. Repair locator/family and rerun protected-scope checks.'},
 {'id':'next50-015','severity':'high','kind':'confirmed_appendix_mislabelled_as_article','evidence':'The ambulance insurance premium fact is in Appendix I, PDF p54; the package labels it Article 78 (Trách nhiệm thi hành), with appendix=null. Preserve the fact but repair the source unit and rerun split isolation.'}]
 issues.extend(confirmed)
 corpus=json.loads((ROOT/'reports/corpus-unification37-v1/source-discovery.json').read_text(encoding='utf-8'))
 origins={x['canonical_instrument_id']:x['origin'] for x in corpus['rows']}
 missing_docs=sorted(set(origins)-set(doccounts))
 coverage_by_origin={o:{'represented_instruments':sum(d in doccounts for d,v in origins.items() if v==o),
                       'total_instruments':sum(v==o for v in origins.values()),
                       'questions':sum(n for d,n in doccounts.items() if origins.get(d)==o)} for o in sorted(set(origins.values()))}
 summary={'gate':'HOLD_SEMANTIC_AND_CITATION_CORRECTION_REQUIRED','package':str(PACKAGE.relative_to(ROOT)),
  'rows':len(data),'pairs':len(pairs),'unique_query_ids':len({r['id'] for r in data}),
  'unique_query_texts':len(query_groups),'unique_families':len({r['canonical_family'] for r in data}),
  'document_counts':dict(doccounts.most_common()),'represented_logical_instruments':len(doccounts),
  'corpus_logical_instruments':corpus['summary']['canonical_instruments'],'logical_document_coverage_pct':round(100*len(doccounts)/corpus['summary']['canonical_instruments'],2),
  'coverage_note':'Instrument presence only; not article, fact, page, or risk-weighted coverage. Corpus has 37 PDFs / 33 logical instruments.',
  'missing_logical_instruments':missing_docs,'coverage_by_origin':coverage_by_origin,
  'generation_scope_root_cause':{'allocator_inventory_instruments':15,'full_corpus_instruments':33,
    'finding':'The expansion allocator reads coverage-inventory-v2 (15 instruments), not the unified 33-instrument registry. The inherited 58-row core contributes 4/18 base instruments; later waves contribute 274 rows from 14/15 expansion instruments. No all33 minimum-coverage gate is enforced.'},
  'raw_top_level_topic_missing':sum(not r.get('topic') for r in data),'effective_topic_counts':dict(effective),
  'negative_count':sum(len(r['verified_negatives']) for r in data),
  'negative_difficulty_labels':dict(collections.Counter(n.get('difficulty') or n.get('mining_kind') or n.get('mining_method') or 'unspecified' for r in data for n in r['verified_negatives'])),
  'pair_tokens_max':max(pair_lengths),'pairs_over_384':sum(n>384 for n in pair_lengths),
  'source_resolution_counts':dict(collections.Counter(r['source_resolution'] for r in audit)),
  'source_hash_match_counts':dict(collections.Counter(str(r.get('source_hash_matches')) for r in audit)),
  'source_hash_kinds':dict(collections.Counter(r.get('source_hash_kind') for r in audit)),
  'legacy_snapshot_exact_matches':sum(r.get('positive_snapshot_exact_match') is True for r in audit),
  'direct_positive_pdf_receipts':sum(bool(r['positive'].get('source_pdf_receipt_sha256')) for r in data),
  'exact_duplicate_query_groups':sum(len(v)>1 for v in query_groups.values()),
  'repeated_exact_fact_groups':sum(len(v)>1 for v in fact_groups.values()),'near_duplicate_query_pairs_char_cosine_085':len(near),
  'issue_counts':dict(collections.Counter(x['kind'] for x in issues)),
  'confirmed_semantic_findings':confirmed,'package_manifest_errors':_verify_manifest(ROOT,PACKAGE),
  'review_scope':'All 332 rows and 1041 pairs structurally scanned; source context and high-risk semantic cases inspected. Not a blind independent semantic review of every row.',
  'independent_semantic_reviewer':False,'model_trained_or_quality_improvement_measured':False}
 jsonl('row-audit.jsonl',audit);jsonl('issues.jsonl',issues);jsonl('near-duplicate-queries.jsonl',near)
 write('repeated-facts.json',[{'normalized_fact':k,'question_ids':v} for k,v in fact_groups.items() if len(v)>1])
 write('summary.json',summary)
 (OUT/'report.md').write_text('# TRAIN332 quality audit\n\nGate: **HOLD_SEMANTIC_AND_CITATION_CORRECTION_REQUIRED**\n\n'+
  'The package passes its existing admission scripts, but a fresh audit found real actor and citation-structure errors. Do not equate admission PASS with zero semantic defects.\n\n'+
  f"- {len(data)} queries, {len(pairs)} pairs, {len(doccounts)}/33 logical instruments represented.\n"+
  '- Read summary.json for measured counts, issues.jsonl for actionable rows, row-audit.jsonl for source/token details, and near-duplicate-queries.jsonl for lexical duplicate candidates.\n'+
  '- The dataset can support a controlled pilot after correction, but gains in MRR/Recall must be measured against an unchanged held-out set.\n\n'+
  '## Confirmed findings\n\n'+'\n'.join(f"- **{f['id']}**: {f['evidence']}" for f in confirmed)+'\n\n'+
  '## Scope\n\n'+summary['review_scope']+'\n',encoding='utf-8')
 inputs=[PACKAGE/'manifest.json',PACKAGE/'train.jsonl',PACKAGE/'training-pairs.jsonl',TOKENIZER,LEGACY_CORPUS,Path(__file__).resolve()]
 write('manifest.json',{'inputs':{str(p):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file()},'source_package_mutated':False})
 print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
