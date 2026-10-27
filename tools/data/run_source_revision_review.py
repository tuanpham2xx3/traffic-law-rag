"""Bounded source-revision scope/negative stages; raw evidence stays separate."""
import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace
from tokenizers import Tokenizer
from tools.data.revision_review_client import RevisionClient
from tools.data.prepare_source_revision_review import OUT, CORRECTION, BASE, OLD, read, lines, jsonl, sha
from tools.data import coverage_scope_review as scope
from tools.data import coverage_negatives as negatives
from tools.data.repair_reranker_dataset import runtime_text_function, TOKENIZER

BASE_SCOPE_PROMPT=scope.PROMPT
OPTIONAL_ANSWER_POLICY='''Protocol clarification for reranker data: prose answer is OPTIONAL and may be null or absent. When it is absent, audit whether the query and every required_fact are fully supported and complete in source_visible; do NOT reject solely for missing prose answer and do NOT invent an answer. When a prose answer is present, it must also satisfy all source/scope constraints. Required facts are reference claims to verify, never independent evidence. Missing source subject/conditions/exceptions still require rejection.\n'''


def scope_prompt(contract):
    return BASE_SCOPE_PROMPT+(OPTIONAL_ANSWER_POLICY if contract.get('optional_prose_answer') is True else '')


def configure(root):
    root=Path(root);client=RevisionClient(root)
    scope.CORPUS=CORRECTION/'candidate-v5/source-corpus.candidate.jsonl'
    scope.campaign=client
    contract=read(Path(root)/'review-contract.json') if (Path(root)/'review-contract.json').exists() else {}
    scope.PROMPT=scope_prompt(contract)
    return client


def historical_candidates(jobs):
    result={}
    for job in jobs:result.setdefault(job['query_id'],set()).add(job['candidate_chunk_id'])
    return result


def run_scope(root=OUT):
    client=configure(root)
    result=scope.run(root)
    errors,_=scope.verify_scope(root)
    client.write(Path(root)/'scope-integrity.json',{'errors':errors,'gate':'PASS_RAW_SCOPE_INTEGRITY' if not errors else 'STOP_SCOPE_INTEGRITY'})
    if errors:raise ValueError('Scope integrity:'+str(errors))
    return result


def run_negatives(root=OUT):
    root=Path(root);client=configure(root)
    errors,reviews=scope.verify_scope(root)
    if errors:raise ValueError('Scope integrity:'+str(errors))
    selected=[p for p in lines(root/'positives-new.jsonl') if reviews[p['id']]['admitted']]
    if not selected:raise ValueError('No scope-supported positives')
    stage=root/'negative-stage';stage.mkdir(exist_ok=True)
    # Separate immutable positive set: never rewrite the scope-stage input.
    payload=''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in selected)
    dest=stage/'positives-new.jsonl'
    if dest.exists() and dest.read_text(encoding='utf-8')!=payload:raise ValueError('Negative positive input changed')
    dest.write_text(payload,encoding='utf-8')
    inv=stage/'source-inventory.jsonl'
    inv_bytes=(root/'source-inventory.jsonl').read_bytes()
    if inv.exists() and inv.read_bytes()!=inv_bytes:raise ValueError('Negative inventory changed')
    inv.write_bytes(inv_bytes)
    def request(prompt,kind,attempt=0):
        raw,prov=client.request(prompt,kind,attempt)
        return raw,{**prov,'raw':os.path.relpath(root/prov['raw'],stage).replace('\\','/')}
    negatives.ROOT=stage;negatives.CORPUS=scope.CORPUS
    negatives.campaign=SimpleNamespace(ROOT=stage,digest=client.digest,write=client.write,request=request,usage=client.usage)
    # Rejudge mapped historical pairs first; rejected/excluded sources remain
    # quarantined without being sent as train negatives.
    byquery={p['id']:p for p in selected}
    inventory={s['source_id']:s for s in lines(inv)}
    mapping={m['old_id']:m for m in read(CORRECTION/'candidate-v5/chunk-mapping.json')}
    old_pairs=lines(BASE/'frozen-negatives.jsonl')+lines(OLD/'negative-new.jsonl')
    state_path=stage/'negative-new-state.json'
    state=read(state_path) if state_path.exists() else {'rows':{}}
    jobs=[];excluded=[];seen=set();tok=Tokenizer.from_file(str(TOKENIZER))
    for pair in old_pairs:
        qid=pair['query_id'];m=mapping.get(pair['candidate_chunk_id'],{})
        ids=m.get('new_ids',[])
        if qid not in byquery or len(ids)!=1 or ids[0] not in inventory:
            excluded.append({'id':pair['id'],'query_id':qid,'reason':'query_or_rebound_negative_source_excluded_or_ambiguous'});continue
        key=(qid,ids[0])
        if key in seen:continue
        seen.add(key)
        p=byquery[qid];s=inventory[ids[0]]
        if ids[0]==p['positive_chunk_id'] or s['runtime_passage']==p['passage']:
            excluded.append({'id':pair['id'],'query_id':qid,'reason':'candidate_equals_rebound_positive'});continue
        jobs.append(negatives.build_job(p,s,pair.get('lexical_score') or 0,'historical_revision_rejudge_diagnostic',tok))
    client.write(stage/'historical-pair-dispositions.json',{'old_pairs':len(old_pairs),'rejudge_jobs':len(jobs),'excluded':excluded,'train_admitted':0})
    try:
        negatives._execute(jobs,state)
        client.write(state_path,state)
    except Exception:
        client.write(state_path,state)
        raise
    original_select=negatives.select_candidates
    prior_ids=historical_candidates(jobs)
    def select_new(positive,pool,scores,attempted=frozenset(),replacement=False):
        # Same candidate ID with a new mining_kind would invalidate the saved
        # historical job. Mine genuinely unattempted candidates instead.
        return original_select(positive,pool,scores,set(attempted)|prior_ids.get(positive['id'],set()),replacement)
    negatives.select_candidates=select_new
    # The bounded diagnostic miner fills missing pairs and checks distinct body
    # support. It does not import old verdicts or invent artificial negatives.
    try:return negatives.run()
    finally:negatives.select_candidates=original_select


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['scope','negatives','all'])
    parser.add_argument('--root',type=Path,default=OUT);args=parser.parse_args()
    if args.stage in ('scope','all'):run_scope(args.root)
    if args.stage in ('negatives','all'):run_negatives(args.root)
