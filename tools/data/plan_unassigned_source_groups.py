"""Propose whole-component assignments; never edits split or admits samples."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path):return json.loads(Path(path).read_text(encoding='utf8'))


def validate_assignable(row, canonical, gold, corrected, reference_nodes):
    members=set(row['families'])
    if (row.get('split')!='quarantine' or row.get('reasons')!=['unassigned_family']
            or not members or not members.issubset(canonical)):
        raise ValueError('not_unassigned_only_canonical_component:'+row['component_id'])
    if members & (gold|corrected|reference_nodes):
        raise ValueError('component_has_blocking_evidence:'+row['component_id'])
    if row.get('gold_members') or row.get('corrected_origin_members'):
        raise ValueError('component_registry_has_blocking_evidence:'+row['component_id'])
    if row.get('prior_splits') not in ([],['train']):
        raise ValueError('prior_assignment_cannot_change:'+row['component_id'])


def allocate_components(components, existing, targets):
    """Two-dimensional whole-component subset DP; all leftovers become train."""
    order=sorted(components,key=lambda r:hashlib.sha256(r['component_id'].encode()).hexdigest())
    forced=[r for r in order if r['prior_splits']==['train']]
    free=[r for r in order if not r['prior_splits']]
    fixed_train=existing['train']+sum(len(r['families']) for r in forced)
    val_need=max(0,targets['validation']-existing['validation'])
    test_need=max(0,targets['test']-existing['test'])
    total_free=sum(len(r['families']) for r in free)
    # State keys cap at requested targets. Store true assigned counts so a
    # component that overshoots a target cannot hide consumption from train.
    states={(0,0):(0,0,())}
    for row in free:
        weight=len(row['families']);updated={}
        for (v,t),(av,at,path) in states.items():
            for split in ('train','validation','test'):
                nv=av+(weight if split=='validation' else 0)
                nt=at+(weight if split=='test' else 0)
                key=(min(nv,val_need),min(nt,test_need))
                candidate=(nv,nt,path+(split,))
                old=updated.get(key)
                if old is None or (nv+nt,candidate)<(old[0]+old[1],old):updated[key]=candidate
        states=updated
    chosen=states.get((val_need,test_need))
    if chosen is None or fixed_train+total_free-chosen[0]-chosen[1]<targets['train']:
        return {'gate':'STOP_NOT_MET_SOURCE_ASSIGNMENT','proposals':[],
                'existing_family_counts':existing,'required_family_counts':targets,
                'reason':'whole_component_capacity_or_target_partition_not_feasible'}
    proposals=[{'component_id':r['component_id'],'families':sorted(r['families']),
                'proposed_split':'train','prior_splits':r['prior_splits'],
                'reason':'retains_existing_train_assignment','admitted':False} for r in forced]
    proposals += [{'component_id':r['component_id'],'families':sorted(r['families']),
                   'proposed_split':split,'prior_splits':[],
                   'reason':'previously_unassigned_whole_component','admitted':False}
                  for r,split in zip(free,chosen[2])]
    final=dict(existing)
    for r in proposals:final[r['proposed_split']]+=len(r['families'])
    return {'gate':'PASS_SOURCE_ASSIGNMENT_PROPOSAL','proposals':sorted(proposals,key=lambda r:r['component_id']),
            'existing_family_counts':existing,'required_family_counts':targets,
            'final_family_counts':final,
            'default_query_slot_ceilings':{s:n*6 for s,n in final.items()},
            'source_eligibility_pending_review':True,'train_admitted':0,
            'semantic_capacity_verified':False}


def propose(root=ROOT):
    root=Path(root);folder=root/'reports/reranker-balanced-v1/P1-split-v3'
    manifest=load(folder/'manifest.json');inputs={str(folder/'manifest.json'):sha(folder/'manifest.json')}
    for name,expected in manifest['outputs'].items():
        p=(folder/name).resolve()
        if not p.is_relative_to(folder.resolve()) or sha(p)!=expected:raise ValueError('split_output_hash_mismatch:'+name)
        inputs[str(p)]=expected
    for name,expected in manifest['inputs'].items():
        p=root/name
        if sha(p)!=expected:raise ValueError('split_input_hash_mismatch:'+name)
        inputs[str(p)]=expected
    components=load(folder/'component-registry.json');decisions=load(folder/'split-decisions.json')
    unresolved=load(folder/'unresolved.json')
    canonical={r['canonical_family'] for r in decisions if r['canonical_family']}
    gold={f for r in components for f in r['gold_members']}
    corrected={r['new_family'] for r in unresolved['corrected_origin_witnesses']}
    refnodes={r['source_node_id'] for r in unresolved['reference_witnesses']}
    eligible=[r for r in components if r['split']=='quarantine' and r['reasons']==['unassigned_family']]
    for row in eligible:validate_assignable(row,canonical,gold,corrected,refnodes)
    # Explicit independent checks for component intersections, not summary labels.
    if len({f for r in eligible for f in r['families']})!=sum(len(r['families']) for r in eligible):
        raise ValueError('component_family_overlap')
    prior=load(root/'reports/synthetic-500-20261025/split-manifest.json')['groups']
    prior_by_family={}
    for group in prior:
        for f in group['families']:prior_by_family.setdefault(f,set()).add(group['split'])
    for row in eligible:
        actual=set().union(*(prior_by_family.get(f,set()) for f in row['families']))
        if actual!=set(row['prior_splits']):raise ValueError('prior_registry_disagrees:'+row['component_id'])
    existing=Counter()
    for row in decisions:
        if row['canonical_family'] and row['split'] in {'train','validation','test'}:
            existing[(row['split'],row['canonical_family'])]=1
    counts={s:sum(k[0]==s for k in existing) for s in ('train','validation','test')}
    targets={'train':math.ceil(350/6),'validation':math.ceil(70/6),'test':math.ceil(100/6)}
    result=allocate_components(eligible,counts,targets)
    return {**result,'edition':'source-assignment-feasibility-v1',
            'assignable_components':len(eligible),'assignable_canonical_families':sum(len(r['families']) for r in eligible),
            'forced_train_components':sum(bool(r['prior_splits']) for r in eligible),
            'full_component_dispositions':[{'component_id':r['component_id'],'families':r['families'],
                'existing_split':r['split'],'reasons':r['reasons'],
                'proposal':next((p['proposed_split'] for p in result['proposals'] if p['component_id']==r['component_id']),None)}
                for r in components],
            'manifest':{'inputs':inputs,'code_sha256':sha(__file__)},
            'source_or_split_modified':False,
            'limitations':['A feasible structural assignment is not proof of 350 semantic units or topic diversity.',
                           'No original source group is reassigned; all proposed sources remain pending independent admission review.',
                           'The default6/article bound is an upper bound, not guaranteed query capacity.']}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    result=propose()
    if args.output.exists():raise FileExistsError('immutable_proposal_exists')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k not in {'manifest','full_component_dispositions','proposals'}},ensure_ascii=True))
