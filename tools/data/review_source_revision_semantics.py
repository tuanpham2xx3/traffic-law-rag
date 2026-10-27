"""Finite semantic/Gold-neighbor review for a corrected-source Silver revision.

No old baseline is added as a comparison pool: those queries already appear in
the rejudge queue, and comparing them to their earlier selves would falsely
exclude the entire baseline. No inherited generation novelty verdict is reused.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer

from tools.data import review_coverage_edition as protocol
from tools.data import coverage_negatives as negative_protocol
from tools.data.coverage_campaign import digest, lock_json, write
from tools.data.improve_synthetic_pilot import gold_inventory
from tools.data.prepare_source_revision_review import CORRECTION, OUT, read, lines, jsonl, sha
from tools.data.repair_reranker_dataset import TOKENIZER
from tools.data.revision_review_client import RevisionClient

POLICY='corrected-source-no-old-self-pool-all-samegroup-cross2-gold2-initial-hard2-v1'


def valid_negative_schema(verdict,job):
    if not isinstance(verdict,dict) or verdict.get('id')!=job['id']:return False
    indices=verdict.get('supported_fact_indices')
    return (verdict.get('support') in ('none','partial','full','uncertain')
            and isinstance(indices,list) and all(type(i) is int and 0<=i<len(job['required_facts']) for i in indices)
            and len(set(indices))==len(indices) and type(verdict.get('uncertain')) is bool
            and type(verdict.get('needs_external_context')) is bool
            and isinstance(verdict.get('reason'),str) and bool(verdict['reason'].strip()))


def verify_negative_stage(root):
    """Rebuild negative export from raw packets; flags alone never certify it."""
    root=Path(root);stage=root/'negative-stage'
    positive_rows=lines(stage/'positives-new.jsonl');positives={p['id']:p for p in positive_rows}
    from tools.data.run_source_revision_review import configure as configure_scope
    from tools.data import coverage_scope_review
    configure_scope(root)
    scope_errors,scope_reviews=coverage_scope_review.verify_scope(root)
    if scope_errors:raise ValueError('Prior scope raw integrity failed:'+repr(scope_errors))
    expected_scope_positives=[p for p in lines(root/'positives-new.jsonl') if scope_reviews[p['id']]['admitted']]
    if positive_rows!=expected_scope_positives:raise ValueError('Negative-stage positives differ from raw scope-admitted set')
    inventory={s['source_id']:s for s in lines(stage/'source-inventory.jsonl')}
    if sha(stage/'source-inventory.jsonl')!=sha(root/'source-inventory.jsonl'):
        raise ValueError('Negative inventory differs from pinned corrected inventory')
    state=read(stage/'negative-new-state.json');tokenizer=Tokenizer.from_file(str(TOKENIZER))
    prior_root=negative_protocol.ROOT
    rows=[];seen_visible=set()
    try:
        negative_protocol.ROOT=stage
        for entry in state['rows'].values():
            j=entry['job'];p=positives[j['query_id']];source=inventory.get(j['candidate_chunk_id'])
            if not source or source.get('split')!='train' or source.get('status')!='structural_pending_semantic':
                raise ValueError('Negative is outside corrected train-source pool')
            rebuilt=negative_protocol.build_job(p,source,j['lexical_score'],j['mining_kind'],tokenizer)
            if j!=rebuilt or entry['job_sha256']!=digest(rebuilt):raise ValueError('Negative runtime/fact packet changed')
            for a in entry['attempts'].values():
                raw=(stage/a['provenance']['raw']).resolve()
                if not raw.is_relative_to(root.resolve()):raise ValueError('Negative raw outside current revision')
                if type(a.get('schema_valid')) is not bool or a['schema_valid']!=valid_negative_schema(a.get('verdict'),j):
                    raise ValueError('Negative schema flag differs from actual verdict')
            negative_protocol._validate_cached(entry,j)
            attempt=next((a for a in entry['attempts'].values() if a['schema_valid']),None)
            verdict=attempt['verdict'] if attempt else None
            accepted=bool(attempt and negative_protocol.accept_verdict(verdict,j['id'],len(j['required_facts'])))
            key=(j['query_id'],j['visible_sha256']);duplicate=accepted and key in seen_visible
            if duplicate:accepted=False
            if accepted:seen_visible.add(key)
            rows.append({**j,'verdict':verdict,'verified_negative':accepted,'label':0 if accepted else None,
                         'status':'silver_negative' if accepted else 'duplicate_visible_content' if duplicate else 'unlabeled_review',
                         'judge_provenance':attempt['provenance'] if attempt else None})
    finally:
        negative_protocol.ROOT=prior_root
    expected_verified=sorted([r for r in rows if r['verified_negative']],key=lambda r:r['id'])
    expected_unlabeled=[r for r in rows if not r['verified_negative']]
    if lines(stage/'negative-new.jsonl')!=expected_verified:raise ValueError('Negative export differs from raw state')
    if read(stage/'negative-new-unlabeled.json')!=expected_unlabeled:raise ValueError('Unlabeled export differs from raw state')
    summary=read(stage/'negative-new-summary.json');counts=Counter(r['query_id'] for r in expected_verified)
    expected_gate='PASS_LOCAL_NEGATIVES' if positive_rows and all(counts[p['id']]>=2 for p in positive_rows) else 'STOP_NOT_MET_NEGATIVES'
    if summary.get('gate')!=expected_gate or summary.get('verified_negatives')!=len(expected_verified):
        raise ValueError('Negative summary differs from verified raw disposition')
    return {'gate':'PASS_RAW_NEGATIVE_INTEGRITY','pairs':len(rows),'verified_none':len(expected_verified),
            'negative_source_pool_sha256':sha(root/'source-inventory.jsonl'),'train_admitted':0}


def build_neighbor_jobs(positives,gold,tokenizer):
    peers=[protocol.query_row(p,'new',tokenizer) for p in positives]
    gs=[protocol.query_row({**g,'id':str(i)+':'+g['id'],'original_id':g['id']},'gold',tokenizer)
        for i,g in enumerate(gold)]
    rows=peers+gs
    if not rows:return {}
    vec=TfidfVectorizer(analyzer='char',ngram_range=(3,5))
    try:matrix=vec.fit_transform([r['query'] for r in rows])
    except ValueError:
        # Short test/diagnostic inputs may have no char3 grams. Word/character
        # fallback remains an explicit lexical selector, not a semantic proof.
        vec=TfidfVectorizer(analyzer='char',ngram_range=(1,2))
        matrix=vec.fit_transform([r['query'] for r in rows])
    jobs={}
    for p,left in zip(positives,peers):
        scores=(vec.transform([left['query']])@matrix.T).toarray()[0]
        selected={i for i,r in enumerate(rows) if r['id']!=left['id'] and left['source_group']
                  and r['source_group']==left['source_group']}
        for is_gold in (False,True):
            neighbors=[i for i in sorted(range(len(rows)),key=lambda i:(-scores[i],rows[i]['id']))
                       if rows[i]['id']!=left['id'] and rows[i]['source_group']!=left['source_group']
                       and (rows[i]['kind']=='gold')==is_gold]
            selected.update(neighbors[:2])
        for i in selected:
            a,b=sorted((left,rows[i]),key=lambda r:r['id'])
            j=protocol.job('dedup',{'left':a,'right':b});jobs[j['id']]=j
    return jobs


def initial_hard_jobs(positives,candidates):
    jobs={}
    for p in positives:
        ns=[n for n in candidates if n['query_id']==p['id'] and n.get('verified_negative') is True]
        ns.sort(key=lambda n:(not str(n.get('mining_kind','')).startswith('hard'),
                              -float(n.get('lexical_score',0)),n['id']))
        for n in ns[:2]:
            j=protocol.hard_job(p,n);jobs[j['id']]=j
    return jobs


def configure(root):
    root=Path(root);stage=root/'semantic-stage';stage.mkdir(exist_ok=True)
    client=RevisionClient(root)
    def request(prompt,kind,attempt=0):
        result,prov=client.request(prompt,kind,attempt)
        return result,{**prov,'raw':os.path.relpath(root/prov['raw'],stage).replace('\\','/')}
    protocol.ROOT=stage
    protocol.CORPUS=CORRECTION/'candidate-v5/source-corpus.candidate.jsonl'
    protocol.campaign=SimpleNamespace(ROOT=stage,digest=digest,write=write,request=request,usage=client.usage)
    return client,stage


def verify_gold_inputs(root):
    relation=CORRECTION/'relations-v2/manifest.json'
    manifest=read(relation)
    expected={str(Path(r['path'])).replace('\\','/'):r['sha256'] for r in manifest['gold_inputs']}
    for name,h in expected.items():
        if sha(name)!=h:raise ValueError('Pinned Gold input changed:'+name)
    gold,_,inputs=gold_inventory()
    actual={str(Path(r['path'])).replace('\\','/'):r['sha256'] for r in inputs}
    if actual!=expected:raise ValueError('Gold input set differs from relation audit')
    return gold,inputs


def prepare(root=OUT):
    root=Path(root);client,stage=configure(root);client.check_gate()
    negative=root/'negative-stage'
    if not (negative/'negative-new-summary.json').exists():raise ValueError('Negative stage missing')
    summary=read(negative/'negative-new-summary.json')
    if summary.get('gate') not in ('PASS_LOCAL_NEGATIVES','STOP_NOT_MET_NEGATIVES'):
        raise ValueError('Unknown negative gate')
    raw_negative_audit=verify_negative_stage(root)
    write(stage/'negative-raw-integrity-audit.json',raw_negative_audit)
    all_positives=lines(negative/'positives-new.jsonl')
    verified=lines(negative/'negative-new.jsonl');unlabeled=read(negative/'negative-new-unlabeled.json')
    counts=Counter(n['query_id'] for n in verified)
    positives=[p for p in all_positives if counts[p['id']]>=2]
    kept={p['id'] for p in positives};candidates=[n for n in verified+unlabeled if n['query_id'] in kept]
    if len({n['id'] for n in candidates})!=len(candidates):raise ValueError('Duplicate negative candidate IDs')
    byid={p['id']:p for p in positives}
    for n in candidates:
        p=byid[n['query_id']]
        if n['query']!=p['query'] or n['fact_revision_sha256']!=digest(p['required_facts']):
            raise ValueError('Negative fact/query revision changed')
    gold,gold_inputs=verify_gold_inputs(root)
    fixed={'policy':POLICY,'corpus_sha256':sha(protocol.CORPUS),'tokenizer_sha256':sha(TOKENIZER),
           'model_requested':protocol.MODEL,'gold_inputs':gold_inputs,
           'code_sha256':{str(p):sha(p) for p in (Path(__file__),Path(protocol.__file__))},
           'prompt_hashes':{k:protocol.textsha(v) for k,v in protocol.PREFIXES.items()},
           'batch_sizes':protocol.BATCH_SIZES,
           'inputs':{str(p):sha(p) for p in [root/'admission-gate.json',negative/'positives-new.jsonl',
                      negative/'negative-new.jsonl',negative/'negative-new-unlabeled.json',
                      negative/'negative-new-summary.json']}}
    scope={'fixed':fixed,'positive_hashes':{p['id']:digest(p) for p in positives},
           'negative_hashes':{n['id']:digest(n) for n in candidates}}
    lock_json(stage/'edition-semantic-input.json',scope)
    jsonl(stage/'positives-new.jsonl',positives)
    write(stage/'excluded-insufficient-negatives.json',[p['id'] for p in all_positives if p['id'] not in kept])
    tokenizer=Tokenizer.from_file(str(TOKENIZER))
    initial=build_neighbor_jobs(positives,gold,tokenizer)
    initial.update(initial_hard_jobs(positives,candidates))
    state_path=stage/'edition-semantic-state.json'
    state=read(state_path) if state_path.exists() else {'records':{}}
    oldpath=stage/'edition-semantic-jobs.json'
    jobs=protocol.merge_jobs(read(oldpath) if oldpath.exists() else {},initial)
    # Every old job will also be rebuilt/validated from the same revision in audit.
    for jid,entry in state['records'].items():
        if jid not in jobs:raise ValueError('Unknown semantic state ID')
        protocol.verify_cached(jobs[jid],entry)
    write(oldpath,jobs);write(stage/'edition-semantic-reused.json',{})
    estimate={'gate':'PREPARED','queries':len(positives),'excluded_min2':len(all_positives)-len(positives),
              'dedup_pairs':sum(j['kind']=='dedup' for j in jobs.values()),
              'initial_hard_jobs':sum(j['kind']=='hard' for j in jobs.values()),
              'first_attempt_requests_initial':sum((sum(j['kind']==k for j in jobs.values())+protocol.BATCH_SIZES[k]-1)//protocol.BATCH_SIZES[k]
                                                   for k in ('dedup','hard')),
              'policy':POLICY,'train_admitted':0,'train_ready':False}
    write(stage/'edition-semantic-estimate.json',estimate)
    return positives,candidates,jobs,state,scope,estimate


def add_exemption_jobs(positives,candidates,jobs,state):
    result=dict(jobs)
    for p in positives:
        relevant=[j for j in jobs.values() if j['kind']=='hard' and j['packet']['query_id']==p['id']]
        hs={j['packet']['negative_id']:protocol.final_verdict(state['records'].get(j['id'],{})) for j in relevant}
        all_ids={n['id'] for n in candidates if n['query_id']==p['id']}
        if not relevant or set(hs)!=all_ids or any(v is None for v in hs.values()):continue
        eligible={n['id'] for n in candidates if n['query_id']==p['id'] and n.get('verified_negative') is True}
        if any(v['confusable'] and v['none_support_confirmed'] and nid in eligible for nid,v in hs.items()):continue
        j=protocol.job('exemption',{'query_id':p['id'],'query':p['query'],'required_facts':p['required_facts'],
            'candidates':[{'candidate':j['packet'],'review':hs[j['packet']['negative_id']]} for j in relevant],
            'finite_mining_scope_only':True})
        result[j['id']]=j
    return result


def audit(root=OUT):
    root=Path(root);client,stage=configure(root);client.check_gate()
    verify_negative_stage(root)
    positives=lines(stage/'positives-new.jsonl');scope=read(stage/'edition-semantic-input.json')
    expected_fixed={'policy':POLICY,'corpus_sha256':sha(protocol.CORPUS),'tokenizer_sha256':sha(TOKENIZER),
                    'model_requested':protocol.MODEL,'prompt_hashes':{k:protocol.textsha(v) for k,v in protocol.PREFIXES.items()},
                    'batch_sizes':protocol.BATCH_SIZES,
                    'code_sha256':{str(p):sha(p) for p in (Path(__file__),Path(protocol.__file__))}}
    if any(scope['fixed'].get(k)!=v for k,v in expected_fixed.items()):raise ValueError('Semantic fixed policy/model/tokenizer/source changed')
    if {p['id']:digest(p) for p in positives}!=scope['positive_hashes']:raise ValueError('Positive revision changed')
    for name,h in scope['fixed']['inputs'].items():
        if sha(name)!=h:raise ValueError('Semantic input changed:'+name)
    gold,gold_inputs=verify_gold_inputs(root)
    if gold_inputs!=scope['fixed']['gold_inputs']:raise ValueError('Gold provenance changed')
    candidates=lines(root/'negative-stage/negative-new.jsonl')+read(root/'negative-stage/negative-new-unlabeled.json')
    keep={p['id'] for p in positives};candidates=[n for n in candidates if n['query_id'] in keep]
    if {n['id']:digest(n) for n in candidates}!=scope['negative_hashes']:raise ValueError('Negative revision changed')
    state=read(stage/'edition-semantic-state.json');jobs=read(stage/'edition-semantic-jobs.json')
    initial=build_neighbor_jobs(positives,gold,Tokenizer.from_file(str(TOKENIZER)))
    initial.update(initial_hard_jobs(positives,candidates))
    # Lazy expansion is conditional on raw-verified first proofs. Preserve all
    # reserved hard jobs, but verify each packet against current real candidates.
    by_positive={p['id']:p for p in positives};by_negative={n['id']:n for n in candidates}
    for jid,j in jobs.items():
        if j['kind']=='hard':
            expected=protocol.hard_job(by_positive[j['packet']['query_id']],by_negative[j['packet']['negative_id']])
            if j!=expected:raise ValueError('Hard packet changed')
            initial[jid]=expected
    for jid,entry in state['records'].items():
        if jid not in jobs:raise ValueError('Unknown state job')
        for attempt in entry.get('attempts',{}).values():
            path=(stage/attempt['provenance']['raw']).resolve()
            if not path.is_relative_to(root.resolve()):raise ValueError('Semantic raw outside current revision')
        protocol.verify_cached(jobs[jid],entry)
    expected=add_exemption_jobs(positives,candidates,initial,state)
    if jobs!=expected:raise ValueError('Derived semantic packet scope changed')
    actual=read(stage/'edition-semantic-review.json')
    if actual.get('scope')!=scope or actual.get('reviewer_type')!='Gemini_Silver':raise ValueError('Semantic export provenance changed')
    # Re-export using only verified raw state, then compare exact content.
    original_write=protocol.campaign.write
    try:
        protocol.campaign.write=lambda path,value:None
        rebuilt=protocol.export(positives,candidates,jobs,{},state,scope)
    finally:
        protocol.campaign.write=original_write
    if actual!=rebuilt:raise ValueError('Semantic export differs from raw')
    result={'gate':'PASS_RAW_SEMANTIC_INTEGRITY','jobs':len(jobs),'queries':len(positives),
            'all_jobs_have_valid_verdict':set(state['records'])==set(jobs) and all(protocol.final_verdict(e) is not None for e in state['records'].values()),
            'train_admitted':0,'train_ready':False}
    if not result['all_jobs_have_valid_verdict']:result['gate']='STOP_SEMANTIC_INCOMPLETE'
    write(stage/'raw-integrity-audit.json',result)
    return result


def run(root=OUT):
    root=Path(root);client,stage=configure(root)
    positives,candidates,jobs,state,scope,estimate=prepare(root)
    if not positives:raise ValueError('No positive with minimum2 negatives for semantic review')
    try:
        protocol.execute(jobs,state)
        jobs=protocol.expand_hard_jobs(positives,candidates,jobs,state)
        write(stage/'edition-semantic-jobs.json',jobs);protocol.execute(jobs,state)
        jobs=add_exemption_jobs(positives,candidates,jobs,state)
        write(stage/'edition-semantic-jobs.json',jobs);protocol.execute(jobs,state)
        write(stage/'edition-semantic-state.json',state)
        result=protocol.export(positives,candidates,jobs,{},state,scope)
        audit(root)
        return result
    except Exception as exc:
        write(stage/'edition-semantic-state.json',state)
        write(stage/'edition-semantic-errors.json',{'gate':'STOP_NOT_MET','error':type(exc).__name__,'detail':str(exc)[:400]})
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=OUT)
    parser.add_argument('--prepare',action='store_true');parser.add_argument('--audit',action='store_true')
    args=parser.parse_args()
    result=prepare(args.root)[-1] if args.prepare else audit(args.root) if args.audit else run(args.root)
    print(json.dumps(result,ensure_ascii=False))
