"""Read-only, byte-evidenced source rebinding; never admits or rejudges labels."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from tools.data.question_pool_campaign import H, digest, rows, sha

CORE=Path('reports/reranker-source-correction-20261027/candidate-v5')
OLD=Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')
PROTECTED={'gold_blocked','heldout','validation','test'}


def norm(text):
    """Whitespace only: preserve numbers, operators, punctuation and Vietnamese letters."""
    return ' '.join(str(text or '').split())


def packet(chunk):
    headings='\n'.join(chunk.get('heading_chain') or [])
    return headings+'\n\n'+chunk['text'] if headings else chunk['text']


def canonical_family(chunk):
    article=(chunk.get('article_path') or {}).get('article')
    if not isinstance(article,str) or not re.fullmatch(r'Điều\s+\d+[a-zđ]?',article):return None
    doc=re.sub(r'-(?:P[12]|PART[12])$','',chunk['doc_id'])
    number=re.search(r'\d+[a-zđ]?',article).group()
    expected=doc+'::dieu_'+number
    cid=chunk['chunk_id']
    if '::dieu_'+number+'::' not in cid:raise ValueError('canonical_id_article_disagreement:'+cid)
    return expected


def source_index(chunks):
    index=defaultdict(list)
    for chunk in chunks:
        for value in {norm(chunk['text']),norm(packet(chunk))}:
            index[value].append(chunk)
    return index


def bind_source(row,raw,old_chunks,current_chunks,mappings,decisions,*,gold_families,indices=None):
    if gold_families is None:raise ValueError('gold_registry_missing')
    old_index,current_index=indices or (source_index(old_chunks),source_index(current_chunks))
    by_current={c['chunk_id']:c for c in current_chunks}
    source=raw.get('source') or {};positive=raw.get('positive') or {}
    source_text=source.get('text') or row.get('passage') or ''
    variants={norm(source_text)}
    start=source.get('body_start')
    if type(start) is int and 0<=start<len(source_text):variants.add(norm(source_text[start:]))
    # body_sha is only used when recomputed from visible source bytes.
    lines=source_text.split('\n\n',1)
    if len(lines)==2:variants.add(norm(lines[1]))
    old_matches={c['chunk_id']:c for value in variants if value for c in old_index.get(value,[])}
    current_matches={c['chunk_id']:c for value in variants if value for c in current_index.get(value,[])}
    # Current admitted runtime may be a verified exact extract of a larger chunk.
    # This requires exact declared ID plus passage containment, never ID alone.
    declared=row.get('source_chunk_id')
    candidate=by_current.get(declared)
    if candidate and norm(source_text) and norm(source_text) in norm(packet(candidate)):
        current_matches[candidate['chunk_id']]=candidate
    target_ids=set(current_matches)
    evidence=[]
    for old_id,old in sorted(old_matches.items()):
        mapping=mappings.get(old_id) or {}
        evidence.append({'old_chunk_id':old_id,'old_body_sha256':hashlib.sha256(old['text'].encode()).hexdigest(),
                         'old_article_path':old.get('article_path'),'mapping_status':mapping.get('status'),
                         'new_ids':mapping.get('new_ids',[])})
        for cid in mapping.get('new_ids',[]):
            if cid in by_current:target_ids.add(cid)
        if not mapping.get('new_ids'):
            # Exact legal-byte span only, within the document established by the
            # old source fingerprint. Changed parser boundaries may drop chapter
            # tails or split an old paragraph; no question/fact keyword retrieval.
            old_body=norm(old['text'])
            contained=[c for c in current_chunks if c['doc_id']==old['doc_id']
                       and len(norm(c['text']))>=80
                       and (norm(c['text']) in old_body or old_body in norm(c['text']))]
            for c in contained:target_ids.add(c['chunk_id'])
            evidence[-1]['exact_span_boundary_candidates']=[c['chunk_id'] for c in contained]
    destinations=[]
    for cid in sorted(target_ids):
        chunk=by_current[cid];family=canonical_family(chunk);decision=decisions.get(cid) or {}
        if decision.get('canonical_family') and family!=decision['canonical_family']:
            raise ValueError('split_canonical_disagreement:'+cid)
        passage=chunk['text']
        if row.get('current_admitted_membership_verified') is True and norm(source_text) and norm(source_text) in norm(chunk['text']):
            passage=source_text
        diagnostics=[]
        for i,fact in enumerate(row.get('required_facts') or []):
            quote=fact.get('quote') if isinstance(fact,dict) else None
            diagnostics.append({'fact_index':i,'quote':quote,'exact_substring':isinstance(quote,str) and bool(quote) and quote in passage,
              'whitespace_substring':isinstance(quote,str) and bool(norm(quote)) and norm(quote) in norm(passage)})
        protected=family in gold_families or decision.get('split') in PROTECTED or decision.get('proposed_prior_split') in PROTECTED
        destinations.append({'chunk_id':cid,'passage':passage,'source_body':chunk['text'],
          'passage_sha256':hashlib.sha256(passage.encode()).hexdigest(),'source_body_sha256':hashlib.sha256(chunk['text'].encode()).hexdigest(),
          'canonical_family':family,'article_path':chunk.get('article_path'),'source_group':decision.get('component_id') or decision.get('frozen_group_id'),
          'split':decision.get('split') or decision.get('proposed_prior_split'),'split_status':decision.get('status') or decision.get('reason'),
          'protected':protected,'source_md':chunk.get('source_md'),'source_revision_sha256':chunk.get('source_revision_sha256'),
          'supplementary_authority':chunk.get('supplementary_authority'),
          'page_provenance':chunk.get('page_provenance') or 'canonical_chunk_metadata_not_new_pdf_page_verification',
          'source_edition':chunk.get('source_edition') or 'candidate-v5','page_start':chunk.get('page_start'),'page_end':chunk.get('page_end'),
          'url':chunk.get('source_url') or chunk.get('url'),'quote_diagnostics':diagnostics,
          'scope_context_unverified_not_runtime':chunk.get('heading_chain') or [],
          'canonical_record_sha256':digest(chunk)})
    protected_families=sorted({d['canonical_family'] for d in destinations if d['protected'] and d['canonical_family']})
    if not destinations:disposition='unmatched'
    elif len(destinations)>1:disposition='ambiguous'
    elif destinations[0]['protected']:disposition='protected'
    elif destinations[0]['chunk_id']==declared and destinations[0]['canonical_family']==row.get('source_family_claim') and norm(destinations[0]['passage'])==norm(source_text):disposition='source_equal'
    else:disposition='rebound'
    eligibility='protected_not_train' if disposition=='protected' else 'quarantined_source' if disposition in {'unmatched','ambiguous'} else 'pending_semantic_label_split'
    return {'id':row['id'],'row_sha256':row['row_sha256'],'query':row['query'],'required_facts':row.get('required_facts'),
      'selected_revision':row['selected_revision'],'old_source':{'chunk_id':declared,'passage':row.get('passage'),
        'source_text':source_text,'source_text_sha256':hashlib.sha256(source_text.encode()).hexdigest(),
        'source_hash_claim':row.get('source_hash_claim'),'family_claim':row.get('source_family_claim')},
      'mapping_evidence':evidence,'destinations':destinations,'disposition':disposition,'source_eligibility':eligibility,
      'source_binding_verified':len(destinations)==1,'protected_families':protected_families,
      'next_action':'semantic_review_current_revision' if disposition in {'source_equal','rebound'} else 'exclude_train_protected_source' if disposition=='protected' else 'quarantine_source_mapping',
      'retained_current_train_not_recertified':row.get('current_admitted_membership_verified') is True,
      'semantic_protocol_recertified':False,'labels_recertified':False,'reviewer':'Codex deterministic source binding'}


def verify_manifest(root,folder):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'));issues=[]
    for group in ('inputs','outputs','sources'):
        for name,value in (manifest.get(group) or {}).items():
            expected=value.get('sha256') if isinstance(value,dict) else value
            raw=value.get('path',name) if isinstance(value,dict) else name
            path=folder/name if group=='outputs' else Path(raw)
            if not path.is_absolute():path=root/path
            if not path.is_file() or sha(path)!=expected:issues.append(group+':'+name)
    return issues


def admitted_boundary(raw):
    """Recover an existing admitted boundary repair from hashed actual MD text."""
    positive=raw.get('positive') or {}
    if raw.get('train_admitted') is not True or '::boundary_repair_' not in positive.get('chunk_id',''):return None
    path=Path(positive['source_md'])
    if not path.is_file() or sha(path)!=positive.get('source_revision_sha256'):raise ValueError('boundary_source_hash')
    markdown=path.read_text(encoding='utf-8-sig')
    # Strip Markdown heading markup only; retain every legal character and number.
    plain=re.sub(r'(?m)^#{1,6}\s+','',markdown)
    passage=positive['passage']
    if norm(passage) not in norm(plain):raise ValueError('boundary_source_span_absent')
    heading=re.match(r'Điều\s+(\d+[a-zđ]?)\.',passage)
    if not heading or not re.search(r'(?m)^(?:#{1,6}\s+)?Điều\s+'+re.escape(heading.group(1))+r'\.',markdown):
        raise ValueError('boundary_actual_article_heading_absent')
    cid=positive['chunk_id'];doc=cid.split('::')[0]
    result={'chunk_id':cid,'doc_id':doc,'article_path':{'article':'Điều '+heading.group(1)},
      'text':passage,'heading_chain':[],'source_md':str(path),'source_revision_sha256':sha(path),
      'source_edition':positive.get('source_edition'),'page_start':positive.get('page_start'),'page_end':positive.get('page_end'),
      'supplementary_authority':'existing_admitted_boundary_repair_exact_hashed_md_span',
      'page_provenance':'existing_admission_metadata_not_new_pdf_page_verification'}
    if canonical_family(result)!=positive.get('canonical_family'):raise ValueError('boundary_canonical_family_conflict')
    return result


def export(root,output):
    if output.exists():raise FileExistsError(output)
    census=root/'reports/question-pool-reconciliation-v2'
    folders=[census,root/CORE,root/H/'train-chunk-revision-v2',root/'reports/reranker-balanced-v1/P1-split-v3',root/H/'train-split-v2',root/H/'source-relative-wave24-train-admission-v2']
    verification=[{'folder':str(f.relative_to(root)),'manifest_sha256':sha(f/'manifest.json'),'issues':verify_manifest(root,f)} for f in folders]
    if any(v['issues'] for v in verification):raise ValueError(verification)
    locked={str(f/'manifest.json'):sha(f/'manifest.json') for f in folders}
    registry=rows(census/'registry.jsonl');raws={r['raw_row_sha256']:r['row'] for r in rows(census/'raw-rows.jsonl')}
    old=rows(root/OLD);current=rows(root/CORE/'source-corpus.candidate.jsonl')+rows(root/H/'train-chunk-revision-v2/chunks.jsonl')
    supplements=[admitted_boundary(raws[r['selected_revision']['raw_row_sha256']]) for r in registry if r.get('current_admitted_membership_verified')]
    current += [c for c in supplements if c]
    by_current={c['chunk_id']:c for c in current}
    if len(by_current)!=len(current):raise ValueError('duplicate_canonical_id')
    mappings={r['old_id']:r for r in json.loads((root/CORE/'chunk-mapping.json').read_text(encoding='utf-8'))}
    rebind=json.loads((root/CORE/'conservative-split-rebind.json').read_text(encoding='utf-8'))
    decisions={r['chunk_id']:r for r in rebind['rows']}
    direct=json.loads((root/'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json').read_text(encoding='utf-8'))
    expansion=json.loads((root/H/'train-split-v2/split-decisions.json').read_text(encoding='utf-8'))
    decisions.update({r['chunk_id']:r for r in expansion})
    for c in supplements:
        if c:
            decisions[c['chunk_id']]={'canonical_family':canonical_family(c),'split':'train','component_id':canonical_family(c),'reason':'existing_authoritative_admitted_boundary_repair'}
    gold=set();witnesses=defaultdict(list)
    for r in direct+expansion:
        if r.get('split') in PROTECTED and r.get('canonical_family'):
            gold.add(r['canonical_family'])
            witnesses[r['canonical_family']].append({'type':'frozen_split_registry','chunk_id':r['chunk_id'],'split':r['split'],'source_group':r.get('component_id'),'record_sha256':digest(r),'path':str(root/('reports/reranker-balanced-v1/P1-split-v3/split-decisions.json' if r in direct else H/'train-split-v2/split-decisions.json'))})
    # Recompute explicit Gold families from every pinned Gold source, not old exclusion labels.
    for item in rebind['gold_inputs']:
        path=root/item['path']
        if not path.is_file() or sha(path)!=item['sha256']:raise ValueError('gold_input_hash_mismatch:'+str(path))
        locked[str(path)]=sha(path)
        for match in re.finditer(r'[A-Z0-9-]+::dieu_\d+',path.read_text(encoding='utf-8-sig')):
            family=re.sub(r'-(?:P[12]|PART[12])(?=::)','',match.group());gold.add(family)
            witness={'type':'explicit_gold_reference','path':str(path),'sha256':item['sha256'],'match':match.group()}
            if witness not in witnesses[family]:witnesses[family].append(witness)
    for p in [census/'registry.jsonl',census/'raw-rows.jsonl',census/'revision-history.jsonl',root/OLD,root/CORE/'chunk-mapping.json',root/CORE/'source-corpus.candidate.jsonl',root/CORE/'conservative-split-rebind.json',root/H/'train-chunk-revision-v2/chunks.jsonl']:
        locked[str(p)]=sha(p)
    indices=(source_index(old),source_index(current));results=[]
    source_paths={}
    for folder in folders:
        m=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
        for name,value in m.get('inputs',{}).items():
            raw=value.get('path',name) if isinstance(value,dict) else name
            expected=value.get('sha256') if isinstance(value,dict) else value
            source_paths[str(Path(raw)).replace('\\','/')]=(str(Path(raw)),expected)
    for row in registry:
        raw=raws[row['selected_revision']['raw_row_sha256']]
        if digest(raw)!=row['selected_revision']['raw_row_sha256']:raise ValueError('selected_row_drift')
        result=bind_source(row,raw,old,current,mappings,decisions,gold_families=gold,indices=indices)
        for dest in result['destinations']:
            dest['protected_registry_witnesses']=witnesses.get(dest['canonical_family'],[])
            md=dest.get('source_md')
            choices=[(p,h) for n,(p,h) in source_paths.items() if md and (n==md.replace('\\','/') or n.endswith('/'+md.replace('\\','/')))]
            if len(choices)==1:
                p,h=choices[0];dest['source_md_verified_path']=p;dest['source_file_sha256']=h
            elif md and (root/md).is_file():
                p=root/md;dest['source_md_verified_path']=str(p);dest['source_file_sha256']=sha(p);locked[str(p)]=sha(p)
            else:dest['source_md_verified_path']=None;dest['source_file_sha256']=None
            if dest['source_file_sha256']:
                dest['source_revision_sha256']=dest['source_file_sha256']
                dest['source_revision_kind']='source_markdown_file'
                dest['source_revision_path']=dest['source_md_verified_path']
            else:
                corpus=root/CORE/'source-corpus.candidate.jsonl'
                dest['source_revision_sha256']=sha(corpus)
                dest['source_revision_kind']='corpus_snapshot'
                dest['source_revision_path']=str(corpus)
            dest['split_assignment_verified']=bool(dest['split'])
            dest['source_group_assignment_verified']=bool(dest['source_group'])
        results.append(result)
    if len(results)!=661 or len({r['id'] for r in results})!=661:raise ValueError('census_cardinality_drift')
    summary={'schema':'question-pool-source-rebind-v3','stage':'SOURCE_REBIND','passed':True,'total_rows':len(results),
      'disposition_counts':dict(Counter(r['disposition'] for r in results)),
      'retained_current_train_not_recertified':sum(r['retained_current_train_not_recertified'] for r in results),
      'protected_family_count':len(gold),'source_binding_unique':sum(r['source_binding_verified'] for r in results),
      'ambiguous_or_unmatched':sum(r['disposition'] in {'unmatched','ambiguous'} for r in results),
      'retained_disposition_counts':dict(Counter(r['disposition'] for r in results if r['retained_current_train_not_recertified'])),
      'semantic_review_performed':False,'train_admitted':0,'production_modified':False,
      'registry_sha256':digest(registry),'raw_registry_file_sha256':sha(census/'registry.jsonl'),
      'manifest_verification':verification,
      'note':'Source dispositions account for every row; passed means source census completed, never semantic acceptance or TRAIN permission.'}
    if any(sha(Path(p))!=h for p,h in locked.items()):raise ValueError('input_changed_during_export')
    output.mkdir(parents=True)
    (output/'source-rebind.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in results),encoding='utf-8')
    (output/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest={'inputs':locked,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True}
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(export(Path.cwd(),args.output.resolve()),ensure_ascii=False,indent=2))

if __name__=='__main__':main()
