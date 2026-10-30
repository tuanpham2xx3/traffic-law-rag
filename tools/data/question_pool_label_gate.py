"""Current fact/negative/split preparedness audit, never admission by legacy flag."""
from __future__ import annotations
import argparse,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
from tools.data.question_pool_campaign import H,rows,sha,digest
from tools.data.question_pool_source_rebind import verify_manifest
from tools.data.question_pool_semantic_review import capture

def current_negative(positive,packet,review):
    facts=[f['fact'] for f in positive['facts']]
    return (review.get('id')==packet.get('id') and review.get('query_id')==positive['id']
      and packet.get('query')==positive['query'] and review.get('query',packet['query'])==positive['query']
      and packet.get('required_facts')==facts and review.get('required_facts',packet['required_facts'])==facts
      and packet.get('fact_revision_sha256')==positive['fact_revision_sha256']==review.get('fact_revision_sha256')
      and review.get('packet_sha256')==packet.get('packet_sha256',digest(packet))
      and review.get('label')=='negative' and review.get('support')=='none' and review.get('supported_fact_indices')==[]
      and review.get('uncertain') is False and review.get('needs_external_context') is False
      and isinstance(review.get('reviewer'),str) and review['reviewer'].startswith('Codex /root')
      and isinstance(review.get('reason'),str) and bool(review['reason'].strip()))

def export(root,output):
    if output.exists():raise FileExistsError(output)
    names=['question-pool-reconciliation-v2','question-pool-source-rebind-v4','question-pool-label-reuse-audit-v2',
           'question-pool-negative-lineage-v2','question-pool-negative-independent-review-v1','question-pool-new-path-negative-jobs-v1',
           'question-pool-new-path-negative-review-v1','question-pool-split-resolution-v6']
    folders=[root/'reports'/n for n in names]
    for folder in folders:
        if issues:=verify_manifest(root,folder):raise ValueError('input_manifest:'+str(issues))
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    pr=root/'reports/question-pool-semantic-review-v1/packets-v2';auditpath=root/'reports/question-pool-independent-positive-audit-v1/all235-independent-audit.json'
    packets={p['id']:p for p in rows(pr/'packets.jsonl')};audit={r['id']:r for r in load(auditpath)['reviews']}
    split={r['id']:r for r in rows(folders[-1]/'split-ledger.jsonl')}
    registry={r['id']:r for r in rows(folders[0]/'registry.jsonl')}
    lineage=rows(folders[3]/'negative-lineage.jsonl');historical=Counter(r['question_id'] for r in lineage if r['historical_review_verified'] is True)
    reviews=load(folders[4]/'reviews.json')['reviews'];replacement=load(folders[4]/'replacement.json')
    newpackets={p['id']:p for p in load(folders[6]/'packets.json')};newpackets[replacement['packet']['id']]=replacement['packet'];reviews.append(replacement['review'])
    jobs={r['id']:r for r in rows(folders[5]/'negative-draft-jobs.jsonl')}
    tokenizerpath=next(Path(p) for p in load(pr/'manifest.json')['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizerpath))
    verified=defaultdict(list);rejected=[]
    for review in reviews:
        candidate=newpackets[review['id']];qid=review['query_id'];positive=packets[qid]
        if not current_negative(positive,candidate,review):rejected.append({'id':review['id'],'status':'partial_or_stale_not_negative'});continue
        visible=capture(tokenizer,positive['query'],candidate['candidate_passage_visible'])
        if not visible['query_complete'] or visible['positive_visible']!=candidate['candidate_passage_visible']:raise ValueError('negative_runtime_changed')
        job=jobs.get(review['id']);source=job['candidate'] if job else replacement['candidate_source']
        if job and job.get('source_family_protected') is not False:raise ValueError('negative_protected_source')
        if not source.get('canonical_family') or not source.get('source_group') or source.get('split')!='train':raise ValueError('negative_split_missing')
        if review.get('candidate_visible_sha256') and hashlib.sha256(candidate['candidate_passage_visible'].encode()).hexdigest()!=review['candidate_visible_sha256']:raise ValueError('visible_review_changed')
        verified[qid].append({'negative_id':review['id'],'packet_sha256':digest(candidate),'fact_revision_sha256':positive['fact_revision_sha256'],
          'visible_sha256':hashlib.sha256(candidate['candidate_passage_visible'].encode()).hexdigest(),'pair_tokens':visible['pair_tokens'],
          'canonical_family':source['canonical_family'],'source_group':source['source_group'],'reviewer':review['reviewer']})
    ledger=[]
    for identifier,review in sorted(audit.items()):
        p=packets[identifier];s=split[identifier]
        if review.get('packet_sha256')!=p['packet_sha256'] or review.get('fact_revision_sha256')!=p['fact_revision_sha256'] or type(review.get('positive_pass')) is not bool:raise ValueError('positive_audit_changed')
        negatives=verified[identifier];distinct=len({n['visible_sha256'] for n in negatives})
        reasons=[]
        if not review['positive_pass']:reasons.append('positive_revision_required')
        if s['split_status'] not in {'verified_inherited_train_component','reconciled_inherited_train_component'}:reasons.append('split_relation_pending')
        if distinct<2:reasons.append('current_fact_negative_reviews_missing')
        if p['deterministic_errors']:reasons.append('runtime384_or_fact_source_error')
        ledger.append({'id':identifier,'row_sha256':registry[identifier]['row_sha256'],'positive_packet_sha256':p['packet_sha256'],
          'fact_revision_sha256':p['fact_revision_sha256'],'original_positive_supported':review['positive_pass'],
          'retained_current_train_membership':registry[identifier]['current_admitted_membership_verified'],
          'split_status':s['split_status'],'current_verified_distinct_negatives':distinct,'historical_negative_records':historical[identifier],
          'prepared_current_original':not reasons,'deficits':reasons,'negatives':negatives,'train_admitted':False})
    output.mkdir(parents=True)
    write=lambda p,v:p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'per-question.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in ledger),encoding='utf-8')
    summary={'original_questions':len(ledger),'prepared_current_originals':sum(r['prepared_current_original'] for r in ledger),
      'current_negative_reviews':sum(len(v) for v in verified.values()),'excluded_partial_or_stale':rejected,
      'deficit_counts':dict(Counter(reason for r in ledger for reason in r['deficits'])),
      'historical_negative_reviews':sum(historical.values()),'historical_reviews_auto_recertified':0,
      'train_admitted':0,'label_stage_passed':False,
      'note':'Prepared originals can proceed to a new admission adapter. Historical exact payload/lineage stays valid provenance, but current fact-revision recertification is not inferred. Repairs need new fact-bound negative jobs.'}
    write(output/'summary.json',summary)
    paths=[f/'manifest.json' for f in folders]+[auditpath,pr/'manifest.json',pr/'packets.jsonl',tokenizerpath]
    write(output/'manifest.json',{'inputs':{str(p):sha(p) for p in paths},'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'create_only':True})
    return summary

def repair_jobs(root,output):
    """Draft two source-bound contrasts per approved repair, all unlabeled."""
    if output.exists():raise FileExistsError(output)
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    ten=root/'reports/question-pool-semantic-repair-drafts-v1';forty=root/'reports/question-pool-independent-positive-audit-v1/repair-wave-v5'
    tenrows=rows(ten/'repair-drafts.jsonl');fortyrows=load(forty/'drafts.json')
    reviews={r['id']:r for r in load(ten/'root-independent-review.json')['reviews']+load(forty/'root-independent-acceptance.json')['reviews']}
    parents=tenrows+fortyrows
    if len(parents)!=57 or len({r['id'] for r in parents})!=57:raise ValueError('repair_parent_set')
    jobsfolder=root/'reports/question-pool-new-path-negative-jobs-v1'
    if issues:=verify_manifest(root,jobsfolder):raise ValueError(issues)
    pool={}
    for job in rows(jobsfolder/'negative-draft-jobs.jsonl'):
        c=job['candidate']
        if job.get('source_family_protected') is not False or c.get('split')!='train' or not c.get('source_group'):raise ValueError('candidate_source_authority')
        pool[digest(c['passage'])]=c
    packetroot=root/'reports/question-pool-semantic-review-v1/packets-v2'
    if issues:=verify_manifest(root,packetroot):raise ValueError(issues)
    tokenizerpath=next(Path(p) for p in load(packetroot/'manifest.json')['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizerpath));jobs=[]
    for p in parents:
        review=reviews[p['id']]
        if review.get('positive_pass') is not True or review.get('reviewer')!='Codex /root' or review.get('fact_revision_sha256')!=p['fact_revision_sha256']:raise ValueError('repair_root_review_binding')
        if review.get('draft_sha256') not in {p.get('draft_sha256'),digest(p)}:raise ValueError('repair_draft_hash')
        facts=p.get('facts',p.get('required_facts'));family=p.get('source_family_gate',{}).get('canonical_family') or p['source_revision']['canonical_family']
        possible=[c for c in pool.values() if c['canonical_family']!=family and c['passage']!=p['passage']]
        # Deterministic lexical contrast mining only. Every selected pair needs a
        # fresh zero-support judge; unrelatedness is never inferred from ranking.
        querywords=set(p['query'].casefold().split())
        possible.sort(key=lambda c:(-len(querywords&set(c['passage'].casefold().split())),c['chunk_id']))
        picks=[possible[0],possible[-1]]
        for n,c in enumerate(picks,1):
            captured=capture(tokenizer,p['query'],c['passage'])
            packet={'id':p['id']+'::repair-negative::'+str(n),'query_id':p['id'],'query':p['query'],
              'required_facts':[f['fact'] for f in facts],'fact_revision_sha256':p['fact_revision_sha256'],
              'positive_repair_sha256':digest(p),'candidate_source':c,'candidate_passage_visible':captured['positive_visible'],
              'candidate_visible_sha256':hashlib.sha256(captured['positive_visible'].encode()).hexdigest(),
              'pair_tokens':captured['pair_tokens'],'query_complete':captured['query_complete'],'tokenizer_sha256':sha(tokenizerpath),
              'mining_method':'deterministic_lexical_contrast_not_production_retrieval','label':None,'review_pending':True,'train_admitted':False}
            packet['packet_sha256']=digest(packet);jobs.append(packet)
    output.mkdir(parents=True)
    (output/'jobs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in jobs),encoding='utf-8')
    summary={'approved_repairs':57,'unlabeled_negative_jobs':len(jobs),'model_review_required':True,'new_census_revision_required':True,'train_admitted':0}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    paths=[ten/'repair-drafts.jsonl',ten/'root-independent-review.json',forty/'drafts.json',forty/'root-independent-acceptance.json',jobsfolder/'manifest.json',tokenizerpath]
    (output/'manifest.json').write_text(json.dumps({'inputs':{str(p):sha(p) for p in paths},'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()}},indent=2)+'\n',encoding='utf-8')
    return summary

def historical_rejudge_jobs(root,output):
    """Rejudge exact unchanged old pairs under current facts, not new mining."""
    if output.exists():raise FileExistsError(output)
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    admission=root/H/'source-relative-wave24-train-admission-v2';lineage=root/'reports/question-pool-negative-lineage-v2'
    reuse=root/'reports/question-pool-label-reuse-audit-v2';gate=root/'reports/question-pool-label-gate-v1'
    for folder in (admission,lineage,reuse,gate):
        if issues:=verify_manifest(root,folder):raise ValueError(issues)
    eligible={r['id'] for r in rows(gate/'per-question.jsonl') if r['retained_current_train_membership'] and r['original_positive_supported'] and r['split_status'] in {'verified_inherited_train_component','reconciled_inherited_train_component'}}
    allrows=rows(admission/'train.jsonl');proofs={(r['question_id'],r['negative_index']):r for r in rows(lineage/'negative-lineage.jsonl')}
    compat={(r['question_id'],r['negative_index']):r for r in rows(reuse/'negative-reuse.jsonl')}
    packetpath=root/'reports/question-pool-semantic-review-v1/packets-v2/packets.jsonl';positives={p['id']:p for p in rows(packetpath)}
    if issues:=verify_manifest(root,packetpath.parent):raise ValueError(issues)
    packetmanifest=load(packetpath.parent/'manifest.json');tokenizerpath=next(Path(p) for p in packetmanifest['inputs'] if p.endswith('tokenizer.json'))
    from tokenizers import Tokenizer
    tokenizer=Tokenizer.from_file(str(tokenizerpath));jobs=[];seen=set()
    for r in allrows:
        if r['id'] not in eligible:continue
        p=positives[r['id']]
        if r['query']!=p['query'] or r['required_facts']!=p['facts']:raise ValueError('positive_query_fact_content_changed')
        for n,negative in enumerate(r['verified_negatives']):
            key=(r['id'],n);proof=proofs[key];c=compat[key]
            if proof['historical_review_verified'] is not True or not proof['same_query_facts_visible_source_verified'] or not c['exact_payload_reuse_candidate'] or c['protected']:raise ValueError('historical_lineage_or_source')
            visible=negative.get('candidate_passage_visible') or negative.get('passage');captured=capture(tokenizer,p['query'],visible)
            if visible!=captured['positive_visible'] or not captured['query_complete']:raise ValueError('old_payload_runtime_changed')
            content=hashlib.sha256(visible.encode()).hexdigest()
            if (r['id'],content) in seen:continue
            seen.add((r['id'],content))
            packet={'id':r['id']+'::historical-rejudge::'+str(n),'query_id':r['id'],'query':p['query'],
              'required_facts':[f['fact'] for f in p['facts']],'fact_revision_sha256':p['fact_revision_sha256'],
              'parent_positive_packet_sha256':p['packet_sha256'],'candidate_passage_visible':visible,
              'candidate_visible_sha256':content,'pair_tokens':captured['pair_tokens'],'query_complete':True,'tokenizer_sha256':sha(tokenizerpath),
              'candidate_source':{'canonical_family':c['canonical_family'],'chunk_ids':c['bound_chunk_ids'],
                 'source_group':c['canonical_source_group'],'split':c['canonical_split'],'protected':False},
              'historical_review_proof':proof,'label':None,'review_pending':True,'train_admitted':False,
              'mining_method':'existing_exact_historical_pair_no_new_mining'}
            packet['packet_sha256']=digest(packet);jobs.append(packet)
    output.mkdir(parents=True)
    (output/'jobs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in jobs),encoding='utf-8')
    summary={'unchanged_supported_train_questions':len(eligible),'current_fact_rejudge_jobs':len(jobs),
      'original_scope_held_train_questions_excluded':132-len(eligible),'duplicate_visible_pairs_removed':sum(len(r['verified_negatives']) for r in allrows if r['id'] in eligible)-len(jobs),
      'repair_jobs_separate':114,'new22_manual_negatives_not_repeated':44,'train_admitted':0,'labels_verified_by_job_creation':0}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    paths=[admission/'manifest.json',lineage/'manifest.json',reuse/'manifest.json',gate/'manifest.json',admission/'train.jsonl',packetpath,tokenizerpath]
    (output/'manifest.json').write_text(json.dumps({'inputs':{str(p):sha(p) for p in paths},'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()}},indent=2)+'\n',encoding='utf-8')
    return summary

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--repair-jobs',action='store_true');p.add_argument('--historical-jobs',action='store_true');a=p.parse_args()
    action=historical_rejudge_jobs if a.historical_jobs else repair_jobs if a.repair_jobs else export
    print(json.dumps(action(Path.cwd(),a.output.resolve()),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
