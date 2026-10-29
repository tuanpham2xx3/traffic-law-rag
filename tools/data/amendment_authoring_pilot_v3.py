"""Codex-authored and reviewed pilot from exact v2 source packets."""
from __future__ import annotations

import argparse, hashlib, json, re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from tools.data.amendment_train_labels import audit_pair_rows, fact_revision

SHA256_RE=re.compile(r"^[0-9a-f]{64}$")

def _key(value): return " ".join(value.casefold().split())

def validate_reviewed_rows(rows:list[dict[str,Any]],tokenizer:Any,*,tokenizer_sha256:str,
                           expected_tokenizer_sha256:str,expected_rows:int=12)->dict[str,Any]:
    global_issues=[]
    if tokenizer_sha256!=expected_tokenizer_sha256 or not SHA256_RE.fullmatch(str(tokenizer_sha256)):
        global_issues.append("tokenizer_hash_mismatch")
    if len(rows)!=expected_rows or len({r.get('id') for r in rows})!=len(rows):
        global_issues.append("reviewed_row_count_or_id_mismatch")
    row_issues=[]; label_counts=Counter()
    for row in rows:
        issues=[]; facts=row.get('required_facts') or []
        if row.get('fact_revision_sha256')!=fact_revision(facts):issues.append('fact_revision_mismatch')
        if row.get('author')!='Codex' or row.get('reviewer')!='Codex':issues.append('truthful_codex_provenance_missing')
        if row.get('train_admitted') is not False:issues.append('pilot_must_remain_unadmitted')
        positive_support=set();positive_quotes=set();negative_keys=set()
        for c in row.get('candidates') or []:
            label=c.get('label');label_counts[label]+=1;supported=c.get('supported_fact_indexes')
            if not isinstance(supported,list) or any(type(i) is not int or i<0 or i>=len(facts) for i in supported):
                issues.append('supported_fact_indexes_invalid');supported=[]
            if c.get('authoring_eligible') is not True:issues.append('candidate_not_authoring_eligible')
            if not SHA256_RE.fullmatch(str(c.get('source_revision_sha256'))):issues.append('candidate_source_revision_invalid')
            if c.get('reviewer')!='Codex' or not c.get('review_provenance'):issues.append('candidate_review_provenance_missing')
            passage=c.get('passage') or ''
            if label=='positive':
                if c.get('verified') is not True or c.get('uncertain') is not False or not supported:issues.append('positive_semantics_invalid')
                positive_support.update(supported)
                positive_quotes.update(q for q in c.get('quotes') or [] if isinstance(q,str) and q in passage)
            elif label=='negative':
                if c.get('verified') is not True or c.get('uncertain') is not False or supported!=[] or not c.get('reason'):
                    issues.append('negative_semantics_invalid')
                else:negative_keys.add(_key(passage))
            elif label=='partial':
                if not supported:issues.append('partial_semantics_invalid')
            elif label=='unlabeled':
                if c.get('verified') is not False or c.get('uncertain') is not True:issues.append('unlabeled_semantics_invalid')
            else:issues.append('label_invalid')
        if set(range(len(facts)))-positive_support:issues.append('required_fact_without_positive')
        if any(f.get('quote') not in positive_quotes for f in facts):issues.append('positive_quote_not_visible')
        if len(negative_keys)<2:issues.append('fewer_than_two_distinct_verified_negatives')
        if issues:row_issues.append({'id':row.get('id'),'issues':sorted(set(issues))})
    pair_rows=[{'query_id':r.get('id'),'query':r.get('query'),'required_facts':r.get('required_facts'),'candidates':r.get('candidates')} for r in rows]
    pair=audit_pair_rows(pair_rows,tokenizer,tokenizer_sha256=tokenizer_sha256,expected_tokenizer_sha256=expected_tokenizer_sha256)
    if not pair['passed']:global_issues.append('pair384_failed')
    passed=not row_issues and not global_issues and len(rows)==expected_rows
    return {'schema':'amendment-authoring-review-audit-v3','gate':'PASS_AUTHORING_REVIEW_PILOT' if passed else 'STOP_NOT_MET_AUTHORING_REVIEW_PILOT',
            'passed':passed,'rows_total':len(rows),'rows_pass':len(rows)-len(row_issues),'row_issues':row_issues,
            'global_issues':sorted(set(global_issues)),'label_counts':dict(label_counts),'pair384':pair,
            'remaining_family_authoring_authorized':passed,'remaining_family_count':26 if passed else 0,'train_admitted':False}

def _jsonl(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
def _sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def _resolve(unit_id,units,chunks_by_text,eligible):
    unit=units[unit_id];family=unit['article_family']
    if family not in eligible:raise ValueError('unit_family_not_eligible:'+unit_id)
    exact=[c for c in chunks_by_text.get(unit['text'],[]) if c.get('doc_id')==unit['instrument']]
    if not exact:raise ValueError('unit_exact_chunk_missing:'+unit_id)
    return unit,sorted(exact,key=lambda c:c['chunk_id'])[0]

def _candidate(unit,chunk,*,label,supported,quotes,reason):
    return {'chunk_id':chunk['chunk_id'],'canonical_family':unit['article_family'],'label':label,
            'passage':chunk['text'],'supported_fact_indexes':supported,'quotes':quotes,'verified':True,'uncertain':False,
            'reason':reason,'source_revision_sha256':chunk['source_revision_sha256'],'source_edition':chunk.get('source_edition'),
            'source_md':chunk.get('source_md'),'page_start':chunk.get('page_start'),'page_end':chunk.get('page_end'),
            'authoring_eligible':True,'eligibility_split':'quarantine',
            'train_safe_meaning':'eligible family; no protected/Gold overlap; not yet TRAIN-admitted',
            'reviewer':'Codex','review_provenance':'Codex semantic review of exact pair384-visible source passage'}

def build_rows(specs,units_rows,chunks,eligible_rows):
    units={r['unit_id']:r for r in units_rows};eligible={r['canonical_family']:r for r in eligible_rows if r.get('disposition')=='eligible_for_authoring_review'}
    bytext=defaultdict(list)
    for c in chunks:bytext[c.get('text','')].append(c)
    rows=[]
    for spec in specs:
        unit,chunk=_resolve(spec['source_unit_id'],units,bytext,eligible);facts=spec['required_facts']
        if any(f['quote'] not in chunk['text'] for f in facts):raise ValueError('authored_quote_not_exact:'+spec['id'])
        cs=[_candidate(unit,chunk,label='positive',supported=list(range(len(facts))),quotes=[f['quote'] for f in facts],reason='Exact source quote supports all required facts')]
        for nid in spec['negative_unit_ids']:
            nu,nc=_resolve(nid,units,bytext,eligible)
            cs.append(_candidate(nu,nc,label='negative',supported=[],quotes=[],reason='Codex verified this passage supports zero required facts for this query'))
        rows.append({'schema':'amendment-authored-reranker-row-v3','id':spec['id'],'supersedes_packet_id':spec.get('supersedes_packet_id'),
                     'source_unit_id':spec['source_unit_id'],'canonical_family':unit['article_family'],'query':spec['query'],
                     'intent':spec['intent'],'topic':spec['topic'],'style':spec['style'],'required_facts':facts,
                     'fact_revision_sha256':fact_revision(facts),'candidates':cs,'author':'Codex',
                     'authoring_provenance':'Codex source-relative authoring from exact frozen passage','reviewer':'Codex',
                     'review_provenance':'Independent Codex contract and semantic review; no Gemini call claimed',
                     'review_status':'codex_reviewed','train_admitted':False})
    return rows

def export_pilot(*,root:Path,output:Path,specs_path:Path):
    if output.exists():raise FileExistsError('create_only_output_exists:'+str(output))
    harness=root/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
    v2=harness/'expansion-authoring-pilot-v2';coverage=harness/'coverage-inventory-v2'
    eligibility=harness/'authoring-eligibility-v1';chunks_dir=harness/'train-chunk-revision-v2'
    specs=json.loads(specs_path.read_text(encoding='utf-8'))
    rows=build_rows(specs,_jsonl(coverage/'answer-units.jsonl'),_jsonl(chunks_dir/'chunks.jsonl'),_jsonl(eligibility/'eligible-authoring-families.jsonl'))
    tokenizer_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
    tokenizer_hash=_sha(tokenizer_path)
    from tokenizers import Tokenizer
    audit=validate_reviewed_rows(rows,Tokenizer.from_file(str(tokenizer_path)),tokenizer_sha256=tokenizer_hash,
        expected_tokenizer_sha256='344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7')
    if not audit['passed']:raise RuntimeError('authoring_review_pilot_failed:'+json.dumps(audit,ensure_ascii=False))
    output.mkdir(parents=True)
    rows_path=output/'reviewed-rows.jsonl';rows_path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows),encoding='utf-8')
    audit_path=output/'audit.json';audit_path.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    sources=[specs_path,v2/'manifest.json',v2/'authoring-packets.jsonl',coverage/'manifest.json',coverage/'answer-units.jsonl',
             eligibility/'manifest.json',eligibility/'eligible-authoring-families.jsonl',chunks_dir/'manifest.json',chunks_dir/'chunks.jsonl',tokenizer_path]
    manifest={'schema':'amendment-authoring-review-manifest-v3','create_only':True,
              'parent':{'path':str(v2.resolve()),'manifest_sha256':_sha(v2/'manifest.json')},
              'outputs':{rows_path.name:_sha(rows_path),audit_path.name:_sha(audit_path)},
              'sources':{str(p.resolve()):_sha(p) for p in sources},'gate':audit['gate'],
              'remaining_family_authoring_authorized':True,'remaining_family_count':26,'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return audit

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]);p.add_argument('--output',type=Path,required=True);p.add_argument('--specs',type=Path,required=True);a=p.parse_args()
    r=export_pilot(root=a.root.resolve(),output=a.output.resolve(),specs_path=a.specs.resolve())
    print(json.dumps({k:r[k] for k in ('gate','rows_total','rows_pass','label_counts','remaining_family_authoring_authorized','remaining_family_count','train_admitted')},ensure_ascii=False))

if __name__=='__main__':main()
