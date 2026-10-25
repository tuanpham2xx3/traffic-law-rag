"""Prepare immutable Tier-B atom scopes without API calls or Tier-A mutations.

Integration seam (not implemented here): factor coverage_atoms.main's body into
run_jobs(jobs, artifact_root, raw_root, source_inventory_path, scope_label).
Keep campaign.request unchanged, so raw receipts,400 requests/6M token budget
and max2 API threads remain shared at the campaign root. Give verify_provenance
an explicit raw_root and audit_artifacts an explicit job scope/inventory path;
never repoint module globals or copy the corpus into a pretend campaign.

This module only prepares those arguments. It deliberately has no API runner
until the shared engine is factored and independently tested by the main agent.
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict,deque
from pathlib import Path

from tokenizers import Tokenizer
from tools.data import coverage_campaign as campaign
from tools.data.coverage_atoms import PREVIEW_QUERY,EXTRACT,JUDGE,audit_artifacts
from tools.data.repair_reranker_dataset import CORPUS,TOKENIZER
from tools.data.verify_reranker_negatives import visible_passage


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path,default=None):return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default
def lines(path):return [json.loads(l) for l in path.read_text(encoding='utf-8').splitlines() if l.strip()]


def select_sources(inventory,limit=100,excluded=frozenset()):
    if type(limit) is not int or not 1<=limit<=100:raise ValueError('TierB batch must be1..100 sources')
    eligible=[s for s in inventory if s.get('status')=='structural_pending_semantic'
              and s.get('split')=='train' and s.get('source_group')
              and s.get('legacy_structural_pool') is False and s['source_id'] not in excluded]
    if len({s['source_id'] for s in inventory})!=len(inventory):raise ValueError('Duplicate inventory source IDs')
    selected=[]
    for used in (False,True):
        groups=defaultdict(deque)
        for source in sorted(eligible,key=lambda s:s['source_id']):
            if bool(source.get('source_used')) is used:groups[source['source_group']].append(source)
        while any(groups.values()) and len(selected)<limit:
            for key in sorted(groups):
                if groups[key] and len(selected)<limit:selected.append(groups[key].popleft())
    return selected


def capacity_evidence(atom_summary,atom_errors,slot_count,slot_summary,audit_summary):
    if atom_summary.get('gate')!='PASS_ATOM_SCOPE' or atom_errors:raise ValueError('TierA atom qualification/integrity must pass first')
    if not isinstance(slot_summary,dict) or type(slot_summary.get('slots')) is not int or slot_summary['slots']!=slot_count:raise ValueError('Actual slot capacity differs from summary')
    if slot_count<172:
        return {'branch':'qualified_slot_capacity','actual_tier_a_slots':slot_count,
                'target_new_accepted':172,'remaining_minimum_capacity':172-slot_count,
                'reason':'Even perfect TierA slot yield cannot supply172 new accepted questions.'}
    if (isinstance(audit_summary,dict) and audit_summary.get('gate')=='STOP_NOT_MET_TARGET550'
        and audit_summary.get('baseline_retained')==378
        and type(audit_summary.get('new_audit_accepted')) is int and 0<=audit_summary['new_audit_accepted']<172
        and audit_summary.get('final_draft')==378+audit_summary['new_audit_accepted']
        and all(audit_summary.get(k)==[] for k in ('baseline_errors','p0_errors','final_review_errors'))):
        return {'branch':'audited_final_deficit','tier_a_accepted':audit_summary['new_audit_accepted'],
                'remaining_minimum_capacity':172-audit_summary['new_audit_accepted'],
                'reason':'Fully audited retained edition is below550; no failed review gate is being bypassed.'}
    raise ValueError('TierB not justified: TierA capacity is sufficient or final audit is incomplete')


def build_jobs(sources,questions,tokenizer):
    jobs=[]
    for s in sources:
        ids={s['source_id'],*s.get('equivalent_source_ids',[])}
        neighbors=[q for q in questions if q['positive_chunk_id'] in ids or q['source_group']==s['source_group']]
        visible,_,_=visible_passage(tokenizer,PREVIEW_QUERY,s['runtime_passage'])
        jobs.append({'id':s['source_id'],'source_group':s['source_group'],'doc_id':s['doc_id'],
                     'full_passage':s['runtime_passage'],'visible_passage':visible,'passage_truncated':visible!=s['runtime_passage'],
                     'existing_questions':[{'id':q['id'],'query':q['query'],'facts':[f['fact'] for f in q['required_facts']]} for q in neighbors]})
    return jobs


def check_files(files):
    for name,expected in files.items():
        path=Path(name)
        if not path.exists() or sha(path)!=expected:raise ValueError('Immutable TierB input changed: '+name)


def prepare(root=campaign.ROOT,edition='tier-b-001',limit=100,baseline_path=None,atom_auditor=audit_artifacts):
    root=Path(root)
    if not re.fullmatch(r'tier-b-[0-9]{3}',edition) or int(edition[-3:])<1:raise ValueError('Edition must be tier-b-NNN, NNN>=001')
    if type(limit) is not int or not 1<=limit<=100:raise ValueError('TierB batch must be1..100 sources')
    out=root/edition;manifest_path=out/'atom-input.json';old=read(manifest_path)
    inventory_path=root/'source-inventory.jsonl';inventory=lines(inventory_path)
    if old:
        if old.get('limit')!=limit:raise ValueError('TierB batch limit changed on resume')
        check_files(old['files'])
        jobs=read(out/'atom-jobs.json')
        if campaign.digest(jobs)!=old['jobs_sha256']:raise ValueError('TierB job packets changed')
        if old.get('raw_root')!=str(root):raise ValueError('TierB shared raw root changed')
        if old.get('model_requested')!=campaign.api.MODEL:raise ValueError('TierB provider model changed')
        expected_prompts={'extract_sha256':hashlib.sha256(EXTRACT.encode()).hexdigest(),'judge_sha256':hashlib.sha256(JUDGE.encode()).hexdigest()}
        if read(out/'atom-prompts.json')!=expected_prompts:raise ValueError('TierB prompt revision changed')
        return {'jobs':jobs,'artifact_root':out,'raw_root':root,'source_inventory_path':inventory_path,
                'scope_label':old['scope'],'engine_integration_required':False}
    atom_summary=read(root/'atom-summary.json',{})
    slots=read(root/'slots.json',[]);slot_summary=read(root/'slots-summary.json');audit=read(root/'audit-summary.json')
    evidence=capacity_evidence(atom_summary,atom_auditor(root),len(slots),slot_summary,audit)
    structural=read(root/'source-summary.json',{})
    if not structural.get('hashes'):raise ValueError('Missing structural source/split inputs')
    check_files(structural['hashes'])
    if structural.get('source_inventory_sha256') and structural['source_inventory_sha256']!=sha(inventory_path):raise ValueError('Source inventory changed')
    audited_baseline=(isinstance(audit,dict) and audit.get('gate')=='STOP_NOT_MET_TARGET550'
                      and audit.get('baseline_retained')==378 and all(audit.get(k)==[] for k in ('baseline_errors','p0_errors','final_review_errors')))
    if baseline_path is None:
        baseline_path=root/'final-draft.jsonl' if audited_baseline else campaign.BASE/'frozen-draft.jsonl'
    baseline_path=Path(baseline_path);baseline=lines(baseline_path)
    if len(baseline)<378 or len(baseline)>=550 or len({q['id'] for q in baseline})!=len(baseline):raise ValueError('Prior accepted question snapshot is invalid or target already met')
    if evidence['branch']=='audited_final_deficit' and len(baseline)!=audit['final_draft']:raise ValueError('Prior accepted snapshot differs from audited final count')
    questions=[{k:q[k] for k in ('id','query','positive_chunk_id','source_group','required_facts')} for q in baseline]
    anchors=[Path(p) for p in structural['hashes'] if Path(p).name=='frozen-draft.jsonl']
    if len(anchors)!=1:raise ValueError('Missing unique frozen378 baseline anchor')
    anchor=lines(anchors[0]);anchor_questions=[{k:q[k] for k in ('id','query','positive_chunk_id','source_group','required_facts')} for q in anchor]
    current={q['id']:q for q in questions}
    if len(anchor_questions)!=378 or any(current.get(q['id'])!=q for q in anchor_questions):raise ValueError('Accepted snapshot dropped or changed frozen378 questions')
    if len(questions)>378 and (not audited_baseline or len(questions)!=audit.get('final_draft')
        or not (root/'final-draft.jsonl').exists() or sha(baseline_path)!=sha(root/'final-draft.jsonl')):
        raise ValueError('Additional accepted questions lack matching successful final audit provenance')
    prior=[];excluded=set()
    for path in sorted(root.glob('tier-b-[0-9][0-9][0-9]/atom-input.json')):
        other=read(path);prior.append({'edition':path.parent.name,'manifest_sha256':sha(path)})
        excluded.update(other.get('selected_source_ids',[]))
    selected=select_sources(inventory,limit,excluded)
    if not selected:raise ValueError('STOP_NOT_MET_SOURCE_CAPACITY: no unreviewed train-only TierB sources remain')
    tokenizer=Tokenizer.from_file(str(TOKENIZER));jobs=build_jobs(selected,questions,tokenizer)
    out.mkdir(parents=True,exist_ok=True)
    # Small immutable question/evidence snapshots survive later changes to the
    # campaign's mutable aggregate exports. No source corpus/inventory is copied.
    evidence={'capacity':evidence,'atom_summary':atom_summary,'slot_summary':slot_summary,
              'audit_summary':audit,'prior_editions':prior,
              'origin_hashes':{str(p):sha(p) for p in (baseline_path,root/'atom-summary.json',root/'slots.json',root/'slots-summary.json') if p.exists()}}
    campaign.lock_json(out/'capacity-evidence.json',evidence)
    campaign.lock_json(out/'baseline-questions.json',questions)
    prompts={'extract_sha256':hashlib.sha256(EXTRACT.encode()).hexdigest(),'judge_sha256':hashlib.sha256(JUDGE.encode()).hexdigest()}
    campaign.lock_json(out/'atom-prompts.json',prompts);campaign.lock_json(out/'atom-jobs.json',jobs)
    files={**structural['hashes'],str(CORPUS):sha(CORPUS),str(TOKENIZER):sha(TOKENIZER),str(inventory_path):sha(inventory_path),
           **{str(out/name):sha(out/name) for name in ('capacity-evidence.json','baseline-questions.json','atom-prompts.json')}}
    manifest={'files':files,'scope':edition+' additional canonical train-only sources; excludes TierA legacy pool and prior TierB selections.',
              'sources':len(jobs),'limit':limit,'selected_source_ids':[s['source_id'] for s in selected],
              'selection_policy':'unused-first, source-group round-robin, stable source-ID tie-break; max100/edition',
              'jobs_sha256':campaign.digest(jobs),'raw_root':str(root),'source_inventory_path':str(inventory_path),'model_requested':campaign.api.MODEL,
              'preview_query':PREVIEW_QUERY,'query_contract':'Preview only; actual generated query must still pass pair384 audit.',
              'engine_integration_required':False,'request_policy':'Shared campaign.request only; max2 API workers,400 requests/6M reported tokens across ALL tiers.'}
    campaign.lock_json(manifest_path,manifest)
    campaign.write(out/'prepare-summary.json',{'gate':'PREPARED_ENGINE_NOT_RUN','sources_selected':len(selected),
                   'source_groups':len({s['source_group'] for s in selected}),
                   'remaining_unselected_broader_sources':sum(s.get('status')=='structural_pending_semantic' and s.get('split')=='train' and s.get('legacy_structural_pool') is False and s['source_id'] not in excluded|{x['source_id'] for x in selected} for s in inventory),
                   'initial_request_estimate':2*((len(jobs)+5)//6),'max_with_one_retry_per_packet':4*((len(jobs)+5)//6),
                   'new_questions_generated':0,'train_ready':False,
                   'next_locked_action':'Run --run sequentially with explicit artifact_root/raw_root under the shared campaign budget, only after the capacity gate passes.'})
    return {'jobs':jobs,'artifact_root':out,'raw_root':root,'source_inventory_path':inventory_path,
            'scope_label':manifest['scope'],'engine_integration_required':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--edition',default='tier-b-001');parser.add_argument('--limit',type=int,default=100)
    parser.add_argument('--baseline',type=Path);parser.add_argument('--run',action='store_true');args=parser.parse_args()
    prepared=prepare(edition=args.edition,limit=args.limit,baseline_path=args.baseline)
    if args.run:
        from tools.data.coverage_atoms import run_jobs
        prepared.pop('engine_integration_required',None)
        run_jobs(**prepared)
        return
    print(json.dumps({'gate':'PREPARED_ENGINE_NOT_RUN','sources':len(prepared['jobs']),'artifact_root':str(prepared['artifact_root'])}))


if __name__=='__main__':main()
