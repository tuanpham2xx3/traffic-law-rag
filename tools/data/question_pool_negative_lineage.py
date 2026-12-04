"""Negative review lineage audit; retains legitimate Codex review identity."""
from __future__ import annotations
import argparse,hashlib,json
from collections import Counter
from pathlib import Path
from tools.data.question_pool_campaign import H,rows,digest,sha
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.verify_reranker_negatives import PROMPT,accepts_negative


def verify_llm_negative(row,negative,raw,request):
    provenance=negative.get('judge_provenance') or {};prompt=request.get('prompt','');valid=prompt.startswith(PROMPT)
    try:packets=json.loads(prompt[len(PROMPT):]) if valid else []
    except ValueError:packets=[]
    matches=[p for p in packets if isinstance(p,dict) and p.get('id')==negative.get('id')]
    packet=matches[0] if len(matches)==1 else {}
    expected={'id':negative.get('id'),'query':row['query'],'required_facts':[f['fact'] for f in row['required_facts']],
      'candidate_doc_id':negative.get('candidate_doc_id'),'candidate_passage_visible':negative.get('candidate_passage_visible')}
    phash=hashlib.sha256(prompt.encode()).hexdigest();model=provenance.get('model_requested')
    valid=valid and packet==expected and raw.get('ok') is True and model==raw.get('model')==request.get('model')
    valid=valid and provenance.get('prompt_sha256')==request.get('prompt_sha256')==phash
    reviews=(raw.get('response') or {}).get('verdicts',[]);vs=[v for v in reviews if isinstance(v,dict) and v.get('id')==negative.get('id')]
    valid=valid and len(vs)==1 and vs[0]==negative.get('verdict') and accepts_negative(vs[0])
    return {'verified':bool(valid),'method':'exact_llm_prompt_packet_raw_verdict_reconstruction','reviewer':model,'prompt_sha256':phash,'packet_sha256':digest(packet)}


def export(root,output):
    if output.exists():raise FileExistsError(output)
    admission=root/H/'source-relative-wave24-train-admission-v2';reuse=root/'reports/question-pool-label-reuse-audit-v2'
    input_paths=[];manifest_audit=[]
    folders=[admission,reuse,root/H/'train-negative-repair-v2',root/H/'source-relative-negative-wave-v1',root/H/'source-relative-wave24-labels-v1',root/H/'source-relative-train-admission-v2',root/H/'expansion-authoring-pilot-v3',root/H/'expansion-authoring-wave-v1']
    for folder in folders:
        issues=verify_manifest(root,folder);manifest_audit.append({'path':str(folder),'issues':issues})
        if issues:raise ValueError(manifest_audit)
        input_paths.append(folder/'manifest.json')
    admitted=rows(admission/'train.jsonl');compat={(r['question_id'],r['negative_index']):r for r in rows(reuse/'negative-reuse.jsonl')}
    repair_folder=root/H/'train-negative-repair-v2'
    repair_packets={r['id']:r for r in rows(repair_folder/'review-packets.jsonl')};repair_decisions={r['id']:r for r in rows(repair_folder/'codex-decisions.jsonl')}
    codex_sources={}
    for foldername in ['source-relative-negative-wave-v1','source-relative-wave24-labels-v1','expansion-authoring-pilot-v3','expansion-authoring-wave-v1']:
        path=root/H/foldername/'reviewed-rows.jsonl';input_paths.append(path)
        for row in rows(path):
            for candidate in row.get('candidates',[]):
                if candidate.get('label')=='negative':codex_sources[(row['id'],candidate['chunk_id'])]=(row,candidate,path)
    independent={}
    for foldername in ['source-relative-train-admission-v2','source-relative-wave24-train-admission-v2']:
        path=root/H/foldername/'negative-independent-reviews.jsonl';input_paths.append(path)
        for review in rows(path):independent[(review.get('query_id'),review.get('chunk_id'))]=(review,path)
    records=[];raw_files=list((root/'reports/reranker-rejudge-20261027/scope-v2/raw').glob('*.json'))
    raw_by_name={p.name:p for p in raw_files}
    for row in admitted:
        for index,negative in enumerate(row['verified_negatives']):
            compatible=compat[(row['id'],index)];proofs=[];verified=False;kind='lineage_missing';reviewer=None;details={}
            cid=negative.get('chunk_id') or negative.get('candidate_chunk_id')
            if negative.get('judge_provenance'):
                provenance=negative['judge_provenance'];rawpath=raw_by_name.get(Path(provenance['raw']).name)
                if rawpath:
                    requestpath=rawpath.with_name(rawpath.name.replace('.json','.request.json'))
                    if requestpath.exists():
                        raw=json.loads(rawpath.read_text(encoding='utf8'));request=json.loads(requestpath.read_text(encoding='utf8'))
                        details=verify_llm_negative(row,negative,raw,request);verified=details['verified'];kind='llm_raw_exact' if verified else 'llm_raw_mismatch';reviewer=details['reviewer'];proofs=[rawpath,requestpath]
            elif negative.get('id') in repair_decisions:
                decision=repair_decisions[negative['id']];packet=repair_packets[negative['id']]
                verified=(packet.get('query')==row['query'] and packet.get('required_facts')==row['required_facts'] and packet.get('candidate_passage_visible')==negative.get('candidate_passage_visible')
                  and decision.get('label')=='negative' and decision.get('supported_fact_indices')==[] and decision.get('uncertain') is False
                  and decision.get('reviewed_visible_sha256')==hashlib.sha256(negative['candidate_passage_visible'].encode()).hexdigest())
                kind='codex_exact_packet_decision' if verified else 'codex_packet_mismatch';reviewer=decision.get('reviewer');proofs=[repair_folder/'review-packets.jsonl',repair_folder/'codex-decisions.jsonl']
                details={'decision_record_sha256':digest(decision),'review_packet_sha256':digest(packet)}
            else:
                source=codex_sources.get((row['id'],cid))
                if source:
                    prior,candidate,path=source;facts=prior.get('required_facts');passage=candidate.get('passage')
                    verified=(prior.get('query')==row['query'] and facts==row['required_facts'] and passage==(negative.get('passage') or negative.get('candidate_passage'))
                       and candidate.get('label')=='negative' and candidate.get('uncertain') is False and candidate.get('supported_fact_indexes',candidate.get('supported_fact_indices'))==[])
                    proof=independent.get((row['id'],cid));proofs=[path]
                    if proof:
                        review,reviewpath=proof;proofs.append(reviewpath)
                        details['independent_review_record_sha256']=digest(review)
                        details['independent_reviewer']=review.get('reviewer');details['independent_reviewer_agent']=review.get('reviewer_agent')
                        # Candidate may gain admission metadata after independent
                        # review; exact prior candidate digest is the review input.
                        details['independent_candidate_hash_matches']=review.get('candidate_sha256')==digest(candidate)
                    verified=verified and bool(candidate.get('review_provenance'))
                    kind='codex_explicit_parent_candidate_review' if verified else 'codex_parent_candidate_mismatch';reviewer=candidate.get('reviewer') or prior.get('reviewer')
                    if isinstance(candidate.get('review_provenance'),dict):reviewer=candidate['review_provenance'].get('reviewer')
                    details.update({'parent_record_sha256':digest(prior),'candidate_record_sha256':digest(candidate),'review_provenance':candidate.get('review_provenance')})
            input_paths.extend(proofs)
            records.append({'question_id':row['id'],'negative_index':index,'negative_id':negative.get('id'),'chunk_id':cid,
              'negative_record_sha256':digest(negative),'lineage_kind':kind,'historical_review_verified':verified,'reviewer':reviewer,
              'source_payload_compatible':compatible['exact_payload_reuse_candidate'],'current_source_protected':compatible['protected'],
              'proofs':[{'path':str(p),'sha256':sha(p)} for p in proofs],'details':details,
              'same_query_facts_visible_source_verified':verified and compatible['exact_payload_reuse_candidate'],
              'current_protocol_negative_recertified':False,'next_action':'retain_verified_historical_review_and_rejudge_current_fact_hash_contract' if verified else 'trace_or_rejudge_missing_review_lineage',
              'note':'Historical explicit Codex review is valid provenance without a Gemini response. New subject/atomic protocol approval is not inferred.'})
    input_paths.extend([admission/'train.jsonl',reuse/'negative-reuse.jsonl',root/'tools/data/question_pool_negative_lineage.py'])
    inputs={str(p):sha(p) for p in input_paths}
    summary={'existing_train_rows':len(admitted),'negative_records':len(records),'historical_review_verified':sum(r['historical_review_verified'] for r in records),
      'lineage_kind_counts':dict(Counter(r['lineage_kind'] for r in records)),
      'same_query_facts_visible_source_verified':sum(r['same_query_facts_visible_source_verified'] for r in records),'current_protocol_negative_recertified':0,
      'api_calls':0,'labels_modified':False,'train_membership_modified':False,'manifest_checks':manifest_audit,
      'limitations':['Legacy negative protocol and explicit Codex reviews are preserved, not relabeled as current strict subject/atomic protocol.','Historical exact review evidence is separately assessed from the new fact/source hash contract.']}
    output.mkdir(parents=True)
    (output/'negative-lineage.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf8')
    (output/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (output/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return summary


def export_new_path_jobs(root,output):
    """Prepare unlabeled candidates only; held original revisions get no jobs."""
    if output.exists():raise FileExistsError(output)
    split=root/'reports/question-pool-split-resolution-v6';source=root/'reports/question-pool-source-rebind-v4'
    current=root/'reports/question-pool-semantic-current-verdicts-v4';admission=root/H/'source-relative-wave24-train-admission-v2'
    reuse=root/'reports/question-pool-label-reuse-audit-v2';lineage=root/'reports/question-pool-negative-lineage-v2'
    for folder in [split,source,current,admission,reuse,lineage]:
        if issues:=verify_manifest(root,folder):raise ValueError('job_input_manifest:'+str(issues))
    bindings={r['id']:r for r in rows(source/'source-rebind.jsonl')}
    semantic={r['id']:r for r in json.loads((current/'current-verdicts.json').read_text(encoding='utf8'))['reviews']}
    paths=[r for r in rows(split/'split-ledger.jsonl') if r['retained_current_train'] is False and r['split_status'] in {'verified_inherited_train_component','reconciled_inherited_train_component'}]
    if len(paths)!=32:raise ValueError('expected_32_new_component_paths')
    compat={(r['question_id'],r['negative_index']):r for r in rows(reuse/'negative-reuse.jsonl')}
    pool={}
    for r in rows(admission/'train.jsonl'):
        for index,n in enumerate(r['verified_negatives']):
            c=compat[(r['id'],index)]
            if not c['exact_payload_reuse_candidate'] or c['protected']:continue
            passage=n.get('candidate_passage') or n.get('passage')
            pool.setdefault(sha_text(passage),{'chunk_id':c['bound_chunk_ids'][0],'canonical_family':c['canonical_family'],
              'source_group':c['canonical_source_group'],'split':c['canonical_split'],'passage':passage,
              'source_parent_question_id':r['id'],'source_negative_record_sha256':digest(n),
              'prior_negative_label_applies_only_to_parent_query':True})
    from tokenizers import Tokenizer
    from tools.data.question_pool_semantic_review import capture
    tokenizer_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
    tokenizer=Tokenizer.from_file(str(tokenizer_path));jobs=[];dispositions=[]
    import re
    for path in paths:
        identifier=path['id'];review=semantic[identifier];binding=bindings[identifier]
        # Keep original independently rejected revisions out of current jobs.
        held=review.get('current_semantic_positive') is False
        if held:
            dispositions.append({'id':identifier,'row_sha256':path['row_sha256'],'status':'held_original_scope_revision_no_negative_jobs','jobs':0,'reason':review['independent_review']['reason']})
            continue
        query=review['independent_review'].get('query') if review.get('independent_review') else None
        # Exact current original packets, never a query inferred from a review.
        packets_path=root/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl'
        packet=next(p for p in rows(packets_path) if p['id']==identifier)
        query=packet['query'];facts=packet['facts'];positive_family=binding['destinations'][0]['canonical_family']
        terms=set(re.findall(r'\w+',query.casefold()))
        candidates=[p for p in pool.values() if p['canonical_family']!=positive_family]
        candidates.sort(key=lambda p:(-len(terms&set(re.findall(r'\w+',p['passage'].casefold()))),sha_text(p['passage'])))
        selected=candidates[:2]
        if len(selected)<2:raise ValueError('insufficient_sourcebound_candidate_pool:'+identifier)
        for index,candidate in enumerate(selected):
            v=capture(tokenizer,query,candidate['passage'])
            jobs.append({'id':identifier+'::new-negative-draft::'+str(index+1),'query_id':identifier,'row_sha256':path['row_sha256'],
              'query':query,'required_facts':facts,'fact_revision_sha256':packet['fact_revision_sha256'],'positive_packet_sha256':packet['packet_sha256'],
              'candidate':candidate,'candidate_visible':v['positive_visible'],'pair_tokens':v['pair_tokens'],
              'query_complete':v['query_complete'],'tokenizer_sha256':sha(tokenizer_path),'max_length':384,
              'label':'unlabeled','supported_fact_indexes':None,'review_pending':True,'verdict':None,
              'positive_independent_review_pending':review.get('current_semantic_positive') is not True,
              'mining_method':'word_overlap_diagnostic_over_verified_source_bound_pool_not_production_retrieval',
              'train_admitted':False,'source_family_protected':False})
        dispositions.append({'id':identifier,'row_sha256':path['row_sha256'],'status':'two_unlabeled_candidates_prepared','jobs':2,
          'positive_independent_review_pending':review.get('current_semantic_positive') is not True})
    inputs={str(folder/'manifest.json'):sha(folder/'manifest.json') for folder in [split,source,current,admission,reuse,lineage]}
    for p in [split/'split-ledger.jsonl',current/'current-verdicts.json',admission/'train.jsonl',reuse/'negative-reuse.jsonl',source/'source-rebind.jsonl',root/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl',tokenizer_path]:inputs[str(p)]=sha(p)
    summary={'new_component_paths':32,'paths_with_two_unlabeled_candidates':sum(d['jobs']==2 for d in dispositions),'held_original_paths':sum(d['jobs']==0 for d in dispositions),
      'negative_draft_jobs':len(jobs),'verified_negative_labels':0,'api_calls':0,'train_admitted':0,'note':'Source/split eligibility is not semantic permission. All drafted candidate labels remain unlabeled until exact current facts are reviewed.'}
    output.mkdir(parents=True)
    for name,values in [('negative-draft-jobs.jsonl',jobs),('path-dispositions.jsonl',dispositions)]:
        (output/name).write_text(''.join(json.dumps(v,ensure_ascii=False)+'\n' for v in values),encoding='utf8')
    (output/'audit.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    (output/'manifest.json').write_text(json.dumps({'inputs':inputs,'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True},indent=2)+'\n',encoding='utf8')
    return summary


def sha_text(value):return hashlib.sha256(value.encode()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--new-path-jobs',action='store_true');a=p.parse_args()
    operation=export_new_path_jobs if a.new_path_jobs else export
    print(json.dumps(operation(Path.cwd(),a.output.resolve()),indent=2))
if __name__=='__main__':main()
