"""Read-only candidate payload reuse diagnostic; no negative verdict transfer."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import hashlib,json
from pathlib import Path
from tools.data.question_pool_campaign import H,digest,rows,sha
from tools.data.question_pool_source_rebind import CORE,OLD,PROTECTED,admitted_boundary,bind_source,norm,source_index,verify_manifest
from tools.data.question_pool_semantic_review import capture,PROTOCOL,verify_packet_integrity


def negative_contract(row,negative,visible):
    facts=row.get('required_facts') or [];strings=[f['fact'] for f in facts]
    stored_facts=negative.get('required_facts');stored_strings=negative.get('fact_strings')
    legacy_string_facts=isinstance(stored_facts,list) and all(isinstance(f,str) for f in stored_facts)
    facts_equal=(stored_facts==strings if legacy_string_facts else stored_facts==facts if stored_facts is not None else stored_strings==strings if stored_strings is not None else True)
    source='stored_required_fact_strings' if legacy_string_facts else 'stored_required_facts' if stored_facts is not None else 'stored_fact_strings' if stored_strings is not None else 'parent_admitted_row_binding_only'
    stored_visible=negative.get('candidate_passage_visible')
    if stored_visible is None:stored_visible=negative.get('passage')
    supported=negative.get('supported_fact_indexes',negative.get('supported_fact_indices'))
    valid=negative.get('label')=='negative' and (negative.get('verified_negative') is True or negative.get('verified') is True) and negative.get('uncertain') is False and supported==[]
    return {'query_equal':negative.get('query',row['query'])==row['query'],'query_binding':'stored_query' if 'query' in negative else 'parent_admitted_row_binding_only',
      'facts_content_equal':facts_equal,'facts_binding':source,'legacy_fact_hash_equal':bool(row.get('fact_revision_sha256')) and negative.get('fact_revision_sha256')==row.get('fact_revision_sha256'),
      'visible_bytes_equal':stored_visible==visible['positive_visible'],'stored_visible_present':stored_visible is not None,
      'query_complete':visible['query_complete'],'pair_tokens':visible['pair_tokens'],'legacy_negative_contract_valid':valid,
      'legacy_pair_tokens_equal':negative.get('pair_tokens')==visible['pair_tokens']}


def export(root,output):
    if output.exists():raise FileExistsError(output)
    source=root/'reports/question-pool-source-rebind-v4';census=root/'reports/question-pool-reconciliation-v2'
    admission=root/H/'source-relative-wave24-train-admission-v2';packet_root=root/'reports/question-pool-semantic-review-v1/packets-v2'
    folders=[source,census,admission,root/CORE,root/H/'train-chunk-revision-v2',root/H/'train-split-v2',root/'reports/reranker-balanced-v1/P1-split-v3',packet_root]
    verified=[{'folder':str(f),'issues':verify_manifest(root,f)} for f in folders]
    if any(v['issues'] for v in verified):raise ValueError(verified)
    admitted=rows(admission/'train.jsonl');bindings={r['id']:r for r in rows(source/'source-rebind.jsonl')};packets={r['id']:r for r in rows(packet_root/'packets.jsonl')}
    registry={r['id']:r for r in rows(census/'registry.jsonl')}
    current=rows(root/CORE/'source-corpus.candidate.jsonl')+rows(root/H/'train-chunk-revision-v2/chunks.jsonl')
    current+=[c for r in admitted if (c:=admitted_boundary(r))]
    old=rows(root/OLD);indices=(source_index(old),source_index(current))
    mappings={r['old_id']:r for r in json.loads((root/CORE/'chunk-mapping.json').read_text(encoding='utf8'))}
    decisions={r['chunk_id']:r for r in json.loads((root/CORE/'conservative-split-rebind.json').read_text(encoding='utf8'))['rows']}
    expansion=json.loads((root/H/'train-split-v2/split-decisions.json').read_text(encoding='utf8'))
    decisions.update({r['chunk_id']:r for r in expansion})
    authority=json.loads((admission/'split-decisions.json').read_text(encoding='utf8'))
    authority_by_chunk={r['chunk_id']:r for r in authority}
    gold={d['canonical_family'] for b in bindings.values() for d in b['destinations'] if d.get('protected')}
    # Preserve all protected families in the source audit, including families not used by positive rows.
    p1=json.loads((root/'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json').read_text(encoding='utf8'))
    gold|={r['canonical_family'] for r in p1+expansion if r.get('canonical_family') and r.get('split') in PROTECTED}
    rb=json.loads((root/CORE/'conservative-split-rebind.json').read_text(encoding='utf8'))
    import re
    for item in rb['gold_inputs']:
        for m in re.finditer(r'[A-Z0-9-]+::dieu_\d+',(root/item['path']).read_text(encoding='utf-8-sig')):
            gold.add(re.sub(r'-(?:P[12]|PART[12])(?=::)','',m.group()))
    tokenizer_path=next(Path(p) for p in json.loads((packet_root/'manifest.json').read_text())['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizer_path));tokenizer_hash=sha(tokenizer_path)
    positives=[];negatives=[];per_question=[]
    for row in admitted:
        identifier=row['id'];packet=packets[identifier];binding=bindings[identifier];dest=binding['destinations'][0]
        if digest(row)!=registry[identifier]['selected_revision']['raw_row_sha256'] or not verify_packet_integrity(packet):raise ValueError('row_packet_drift:'+identifier)
        positive=row['positive'];pcapture=capture(tokenizer,row['query'],positive['passage'])
        positives.append({'id':identifier,'row_sha256':registry[identifier]['row_sha256'],'query_equal_new_packet':row['query']==packet['query'],
          'facts_equal_new_packet':row['required_facts']==packet['facts'],'existing_runtime_passage_equal_source':positive['passage']==dest['passage'],
          'new_packet_visible_equal_recomputed':pcapture['positive_visible']==packet['positive_visible'],
          'new_packet_token_ids_equal_recomputed':pcapture['pair_token_ids']==packet['pair_token_ids'],
          'tokenizer_equal_new_packet':tokenizer_hash==packet['tokenizer_sha256'],'legacy_tokenizer_equal':row.get('tokenizer_sha256')==tokenizer_hash,
          'legacy_max_length_384':row.get('max_length')==384,'legacy_fact_hash_equal_new_packet':row.get('fact_revision_sha256')==packet['fact_revision_sha256'],
          'required_quotes_visible':all(f['quote'] in pcapture['positive_visible'] for f in row['required_facts']),
          'packet_deterministic_errors':packet['deterministic_errors'],'semantic_verdict_reused':False})
        start=len(negatives)
        for n,negative in enumerate(row.get('verified_negatives') or []):
            passage=negative.get('candidate_passage') or negative.get('passage') or ''
            cid=negative.get('candidate_chunk_id') or negative.get('chunk_id')
            family=negative.get('canonical_family') or negative.get('candidate_family')
            v=capture(tokenizer,row['query'],passage);contract=negative_contract(row,negative,v)
            source_row={'id':identifier+'::negative::'+str(n),'row_sha256':registry[identifier]['row_sha256'],'query':row['query'],
              'required_facts':row['required_facts'],'source_chunk_id':cid,'passage':passage,'source_family_claim':family,'selected_revision':registry[identifier]['selected_revision'],'current_admitted_membership_verified':False}
            bound=bind_source(source_row,{'source':{'text':passage}},old,current,mappings,decisions,gold_families=gold,indices=indices)
            ds=bound['destinations'];unique=len(ds)==1;d=ds[0] if unique else {}
            actual_family=d.get('canonical_family');actual_split=d.get('split');actual_group=d.get('source_group')
            authoritative=authority_by_chunk.get(d.get('chunk_id'),{})
            if authoritative.get('canonical_family')==actual_family and authoritative.get('split')=='train':
                actual_split='train';actual_group=authoritative.get('component_id') or actual_group
            exact_span=unique and bool(passage) and passage in d.get('source_body','')
            whitespace_span=unique and bool(norm(passage)) and norm(passage) in norm(d.get('source_body',''))
            source_safe=unique and not d.get('protected') and bool(actual_family) and bool(actual_split) and bool(actual_group)
            payload=source_safe and (exact_span or whitespace_span) and contract['query_equal'] and contract['facts_content_equal'] and contract['visible_bytes_equal'] and contract['query_complete'] and contract['legacy_negative_contract_valid']
            negatives.append({'question_id':identifier,'negative_index':n,'existing_negative_sha256':digest(negative),'chunk_id_claim':cid,'canonical_family_claim':family,
              'source_disposition':bound['disposition'],'bound_chunk_ids':[x['chunk_id'] for x in ds],'canonical_family':actual_family,
              'canonical_family_claim_equal':bool(actual_family) and actual_family==family,'canonical_split':actual_split,'canonical_source_group':actual_group,
              'protected':any(x.get('protected') for x in ds),'source_exact_span':exact_span,'source_whitespace_span':whitespace_span,
              'missing_canonical_family':not actual_family,'missing_split':not actual_split,'missing_source_group':not actual_group,
              'raw_source_mapping_evidence':bound['mapping_evidence'],**contract,
              'exact_payload_reuse_candidate':payload,'verdict_reused':False,
              'next_action':'verify_raw_judge_lineage_or_rejudge_current_protocol' if payload else 'rebind_or_rejudge_before_reuse',
              'visible_sha256':hashlib.sha256(v['positive_visible'].encode()).hexdigest(),'pair_token_ids_sha256':digest(v['pair_token_ids'])})
        ns=negatives[start:];distinct={r.get('visible_sha256') for r in ns if r['exact_payload_reuse_candidate']}
        per_question.append({'id':identifier,'existing_negative_count':len(ns),'exact_payload_reuse_candidates':sum(r['exact_payload_reuse_candidate'] for r in ns),
          'content_distinct_reuse_candidates':len(distinct),'has_at_least_two_content_distinct_reuse_candidates':len(distinct)>=2,'negative_verdicts_recertified':0})
    inputs={str(f/'manifest.json'):sha(f/'manifest.json') for f in folders}
    for p in [admission/'train.jsonl',source/'source-rebind.jsonl',packet_root/'packets.jsonl',tokenizer_path]:inputs[str(p)]=sha(p)
    summary={'protocol':PROTOCOL,'read_only':True,'existing_train_rows':len(admitted),'negative_records':len(negatives),'positive_checks':{k:sum(p.get(k) is True for p in positives) for k in positives[0] if type(positives[0][k]) is bool},
      'negative_checks':{k:sum(n.get(k) is True for n in negatives) for k in negatives[0] if type(negatives[0][k]) is bool},
      'negative_source_dispositions':dict(Counter(n['source_disposition'] for n in negatives)),
      'negative_facts_binding':dict(Counter(n['facts_binding'] for n in negatives)),
      'questions_with_two_distinct_payload_candidates':sum(q['has_at_least_two_content_distinct_reuse_candidates'] for q in per_question),
      'current_train_membership_modified':False,'labels_modified':False,'api_calls':0,'negative_verdicts_recertified':0,
      'limitations':['Exact payload compatibility does not certify zero supported facts or transferable judge provenance.','Existing metadata missing facts/query is explicitly parent-row bound, not presented as an originally stored nested field.','A corpus snapshot source binding is not a legal-effect or PDF-page fidelity certification.']}
    output.mkdir(parents=True)
    for name,values in [('positive-reuse.jsonl',positives),('negative-reuse.jsonl',negatives),('per-question.jsonl',per_question)]:
        (output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in values),encoding='utf8')
    (output/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (output/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True},indent=2)+'\n',encoding='utf8')
    return summary


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(json.dumps(export(Path.cwd(),a.output.resolve()),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
