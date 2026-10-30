"""Source-verified repair drafts. Never approves semantic or TRAIN status."""
from __future__ import annotations
import argparse
import hashlib,json,re
from pathlib import Path
from tools.data.question_pool_campaign import digest,rows,sha
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import capture,verify_packet_integrity


def verified_parent_assembly(markdown,article,body):
    number=re.fullmatch(r'Điều\s+(\d+[a-zđ]?)',article)
    if not number:raise ValueError('invalid_canonical_article')
    pattern=r'(?m)^(?:#{1,6}\s+)?Điều\s+'+re.escape(number.group(1))+r'\.[^\r\n]*'
    matches=list(re.finditer(pattern,markdown))
    if len(matches)!=1:raise ValueError('actual_parent_heading_not_unique')
    heading=matches[0]
    next_heading=re.search(r'(?m)^(?:#{1,6}\s+)?Điều\s+\d+[a-zđ]?\.',markdown[heading.end():])
    article_end=heading.end()+next_heading.start() if next_heading else len(markdown)
    spans=[]
    def append(start,end,role,runtime_text):
        spans.append({'start':start,'end':end,'text':markdown[start:end],'runtime_text':runtime_text,
          'line_start':markdown.count('\n',0,start)+1,'line_end':markdown.count('\n',0,end)+1,
          'role':role,'match_kind':'exact' if markdown[start:end]==runtime_text else 'whitespace_only'})
    append(heading.start(),heading.end(),'verified_parent_article',heading.group())
    cursor=heading.end()
    for segment in re.split(r'\n\s*\n',body):
        segment=segment.strip()
        if not segment:continue
        regex=r'\s+'.join(re.escape(word) for word in re.split(r'\s+',segment))
        found=re.search(regex,markdown[cursor:article_end])
        if not found:raise ValueError('body_span_not_in_canonical_article')
        start=cursor+found.start();end=cursor+found.end()
        append(start,end,'canonical_body_segment',segment);cursor=end
    return {'passage':heading.group()+'\n\n'+body,'source_spans':spans,
      'verified_parent_heading':heading.group(),'canonical_article_start':heading.start(),'canonical_article_end':article_end}


def cargo_facts():
    subject='Hàng hóa vận chuyển trên xe mô tô, xe gắn máy, xe thô sơ '
    pairs=[('phải được sắp xếp gọn gàng.','Hàng hóa vận chuyển trên xe phải được sắp xếp gọn gàng'),
      ('phải được chằng buộc chắc chắn.','chằng buộc chắc chắn'),
      ('phải bảo đảm không gây nguy hiểm cho người và phương tiện tham gia giao thông đường bộ.','bảo đảm không gây nguy hiểm cho người và phương tiện tham gia giao thông đường bộ'),
      ('không được cản trở tầm nhìn của người lái xe.','không cản trở tầm nhìn của người lái xe'),
      ('không được che khuất đèn, biển số xe.','không được che khuất đèn, biển số xe')]
    return [{'fact':subject+fact,'quote':quote} for fact,quote in pairs]


def export(root,output):
    if output.exists():raise FileExistsError(output)
    rejection_path=root/'reports/question-pool-scope-screen-v1/root-independent-rejections.json'
    packet_root=root/'reports/question-pool-semantic-review-v1/packets-v2'
    source=root/'reports/question-pool-source-rebind-v4';census=root/'reports/question-pool-reconciliation-v2'
    for folder in [source,census,packet_root]:
        if issues:=verify_manifest(root,folder):raise ValueError('manifest_failed:'+str(issues))
    rejected=json.loads(rejection_path.read_text(encoding='utf-8'))['reviews']
    if len(rejected)!=10 or len({r['id'] for r in rejected})!=10:raise ValueError('rejection_set_changed')
    bindings={r['id']:r for r in rows(source/'source-rebind.jsonl')};packets={r['id']:r for r in rows(packet_root/'packets.jsonl')}
    registry={r['id']:r for r in rows(census/'registry.jsonl')}
    tokenizer_path=next(Path(p) for p in json.loads((packet_root/'manifest.json').read_text())['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer_hash=sha(tokenizer_path)
    inputs={str(p):sha(p) for p in [rejection_path,source/'manifest.json',source/'source-rebind.jsonl',census/'manifest.json',census/'registry.jsonl',packet_root/'manifest.json',packet_root/'packets.jsonl',tokenizer_path]}
    drafts=[]
    for rejection in rejected:
        identifier=rejection['id'];original=packets[identifier];binding=bindings[identifier];row=registry[identifier]
        if row['current_admitted_membership_verified'] is not False:raise ValueError('current_train_repair_not_authorized')
        if not verify_packet_integrity(original) or original['packet_sha256']!=rejection['packet_sha256']:raise ValueError('rejection_packet_changed')
        if len(binding['destinations'])!=1:raise ValueError('source_not_unique')
        dest=binding['destinations'][0];path=Path(dest['source_md_verified_path'])
        if sha(path)!=dest['source_file_sha256']:raise ValueError('source_md_hash_changed')
        inputs[str(path)]=sha(path);markdown=path.read_text(encoding='utf-8-sig')
        body=dest['passage'];facts=row['required_facts'];assembly_error=None
        try:
            assembly=verified_parent_assembly(markdown,dest['article_path']['article'],body)
            if identifier=='s500_0472':
                facts=cargo_facts();assembly['passage']=body
                assembly['source_spans']=[s for s in assembly['source_spans'] if s['role']!='verified_parent_article']
                repair_kind='atomic_fact_revision'
            else:
                authority='Cục Đăng kiểm Việt Nam' if dest['canonical_family'].endswith('::dieu_22') else 'Sở Giao thông vận tải'
                if authority not in assembly['verified_parent_heading']:raise ValueError('authority_not_in_actual_parent_heading')
                repair_kind='verified_parent_context_assembly'
        except ValueError as error:
            assembly_error=str(error);assembly={'passage':body,'source_spans':[]};repair_kind='quarantined_no_authority_proof'
        passage=assembly['passage'];visible=capture(tokenizer,row['query'],passage)
        missing_quotes=[i for i,f in enumerate(facts) if f['quote'] not in visible['positive_visible']]
        authority_visible=True if identifier=='s500_0472' else bool(assembly.get('verified_parent_heading')) and assembly['verified_parent_heading'] in visible['positive_visible']
        ready=assembly_error is None and visible['query_complete'] and not missing_quotes and authority_visible
        source_revision={'source_file':str(path),'source_file_sha256':sha(path),'source_spans':assembly['source_spans'],
          'assembly_policy':'verified_actual_parent_header_plus_same_article_canonical_segments_v1' if identifier!='s500_0472' else 'unchanged_canonical_body_with_atomic_facts_v1',
          'canonical_chunk_id':dest['chunk_id'],'canonical_family':dest['canonical_family'],'parent_source_binding_sha256':digest(binding),
          'passage_sha256':hashlib.sha256(passage.encode()).hexdigest()}
        revision_hash=digest(source_revision)
        draft={'id':identifier,'parent_row_sha256':row['row_sha256'],'parent_packet_sha256':original['packet_sha256'],
          'parent_fact_revision_sha256':original['fact_revision_sha256'],'query':row['query'],'query_changed':False,
          'required_facts':facts,'facts_changed':facts!=row['required_facts'],'passage':passage,'source_revision':source_revision,
          'source_assembly_revision_sha256':revision_hash,'fact_revision_sha256':digest({'query':row['query'],'facts':facts,'source_assembly_revision_sha256':revision_hash}),
          'protocol':'question-pool-verified-parent-pair384-draft-v1','fact_revision_policy':'query_facts_and_source_assembly_revision',
          'tokenizer_sha256':tokenizer_hash,**visible,'quote_visibility_failures':missing_quotes,'authority_runtime_visible':authority_visible,
          'repair_kind':repair_kind,'assembly_error':assembly_error,'disposition':'repair_draft_ready_for_independent_review' if ready else 'quarantined_scope',
          'draft_author':'Codex source repair worker','independent_review_pending':True,'semantic_verdict':None,
          'prior_verdict_invalidated':True,'negative_verdicts_invalidated':True,'train_admitted':False,'current_train_modified':False,
          'current_law_certified':False}
        draft['draft_sha256']=digest(draft);drafts.append(draft)
    if any(sha(Path(p))!=h for p,h in inputs.items()):raise ValueError('input_changed_during_draft_export')
    summary={'draft_rows':len(drafts),'ready_for_independent_review':sum(d['disposition']=='repair_draft_ready_for_independent_review' for d in drafts),
      'quarantined_scope':sum(d['disposition']=='quarantined_scope' for d in drafts),'authority_context_assemblies':sum(d['repair_kind']=='verified_parent_context_assembly' for d in drafts),
      'atomic_fact_repairs':sum(d['repair_kind']=='atomic_fact_revision' for d in drafts),'queries_changed':0,'api_calls':0,'train_admitted':0,'semantic_reviews_fabricated':0,
      'note':'Drafts only. Actual MD parent spans are verified; independent semantic/scope review and all negative rejudges remain required.'}
    output.mkdir(parents=True)
    (output/'repair-drafts.jsonl').write_text(''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in drafts),encoding='utf-8')
    (output/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    print(json.dumps(export(Path.cwd(),a.output.resolve()),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
