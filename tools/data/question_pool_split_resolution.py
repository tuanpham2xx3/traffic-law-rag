"""Read-only relation-component checks for the 235 uniquely bound pool rows."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from tools.data.question_pool_coverage_inventory import load, digest
from tools.data.question_pool_source_rebind import CORE, PROTECTED
from tools.data.question_pool_campaign import H


def resolve(row, components, gold):
    witnesses=[]
    statuses=[]
    for d in row['destinations']:
        fam=d['canonical_family'];group=d.get('source_group')
        matching=[c for c in components if fam in c.get('families',[])]
        protected=[c for c in matching if c.get('split') in PROTECTED or set(c.get('families',[])) & gold or c.get('gold_members')]
        exact=[c for c in matching if c['component_id']==group]
        if fam in gold or protected or d.get('protected') is True:
            status='protected_component'
        elif len(matching)==1 and matching[0].get('split')=='train' and (not exact or d.get('split')!='train'):
            status='reconciled_inherited_train_component'
        elif len(matching)!=1 or len(exact)!=1:
            status='pending_relation_component'
        elif exact[0].get('split')=='train' and d.get('split')=='train':
            status='verified_inherited_train_component'
        else:
            status='pending_component_split'
        statuses.append(status)
        witnesses.append(dict(chunk_id=d.get('chunk_id'),canonical_family=fam,claimed_group=group,
                              status=status, matching_components=matching,
                              proposed_source_group=matching[0]['component_id'] if len(matching)==1 else None))
    status=('protected_component' if 'protected_component' in statuses else
            'verified_inherited_train_component' if statuses and all(s=='verified_inherited_train_component' for s in statuses) else
            'reconciled_inherited_train_component' if statuses and all(s in {'verified_inherited_train_component','reconciled_inherited_train_component'} for s in statuses) else
            'pending_relation_component' if 'pending_relation_component' in statuses else 'pending_component_split')
    return dict(id=row['id'],row_sha256=row.get('row_sha256'),retained_current_train=row.get('retained_current_train_not_recertified') is True,
                split_status=status,witnesses=witnesses,train_admitted=False,
                next_action='label_token_semantic_protocol_required' if status=='verified_inherited_train_component' else 'relation_component_reconciliation_required')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
    source=Path('reports/question-pool-source-rebind-v4')
    manifest=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    for p,expected in manifest['inputs'].items():
        if digest(Path(p))!=expected:raise ValueError('input_drift:'+p)
    for p,expected in manifest['outputs'].items():
        if digest(source/p)!=expected:raise ValueError('output_drift:'+p)
    componentpaths=[Path('reports/reranker-balanced-v1/P1-split-v3/component-registry.json'),Path(H)/'train-split-v2/component-registry.json']
    components=[]
    for path in componentpaths:
        components+=json.loads(path.read_text(encoding='utf-8'))
    latest=Path(H)/'source-relative-wave24-train-admission-v2'
    latest_manifest=json.loads((latest/'manifest.json').read_text(encoding='utf-8'))
    for name,expected in latest_manifest['outputs'].items():
        if digest(latest/name)!=expected:raise ValueError('latest_output_drift:'+name)
    latest_rows=json.loads((latest/'split-decisions.json').read_text(encoding='utf-8'))
    # Latest decisions are the authoritative relation assignments, including
    # document groups represented as documents rather than family arrays.
    grouped={}
    for item in latest_rows:
        cid=item.get('component_id');fam=item.get('canonical_family')
        if not cid or not fam:continue
        c=grouped.setdefault(cid,dict(component_id=cid,families=[],splits=set(),gold_members=[]))
        if fam not in c['families']:c['families'].append(fam)
        c['splits'].add(item['split'])
        if item['split'] in PROTECTED:c['gold_members'].append(fam)
    admitted_groups={}
    for item in load(latest/'train.jsonl'):
        for candidate in item.get('candidates',[]):
            fam=candidate.get('canonical_family');cid=candidate.get('source_group')
            if fam and cid and candidate.get('candidate_split')=='train':admitted_groups[fam]=cid
    for fam,cid in admitted_groups.items():
        for c in grouped.values():
            if fam in c['families']:c['families'].remove(fam)
        c=grouped.setdefault(cid,dict(component_id=cid,families=[],splits=set(),gold_members=[]))
        c['families'].append(fam);c['splits']={'train'}
    for relation in json.loads((latest/'component-registry.json').read_text(encoding='utf-8')):
        cid=relation['component_id']
        if cid not in grouped or not relation.get('documents'):continue
        families={r['canonical_family'] for r in latest_rows if r.get('canonical_family') and r['canonical_family'].split('::')[0] in relation['documents']}
        for c in grouped.values():
            if c['component_id']!=cid:c['families']=[f for f in c['families'] if f not in families]
        grouped[cid]['families']=sorted(set(grouped[cid]['families'])|families)
    latest_families={f for c in grouped.values() for f in c['families']}
    components=[dict(c,families=[f for f in c.get('families',[]) if f not in latest_families]) for c in components]
    for c in grouped.values():
        splits=c.pop('splits');c['split']=next(iter(splits)) if len(splits)==1 else 'quarantine'
        components.append(c)
    gold=set()
    for component in components:
        if component.get('split') in PROTECTED:gold.update(component.get('families',[]))
        gold.update(component.get('gold_members') or [])
    rebind=json.loads((Path(CORE)/'conservative-split-rebind.json').read_text(encoding='utf-8'))
    for entry in rebind['gold_inputs']:
        p=Path(entry['path'])
        if digest(p)!=entry['sha256']:raise ValueError('gold_drift:'+str(p))
        gold.update(re.sub(r'-(?:P[12]|PART[12])(?=::)','',m.group()) for m in re.finditer(r'[A-Z0-9-]+::dieu_\d+',p.read_text(encoding='utf-8-sig')))
    eligible=[r for r in load(source/'source-rebind.jsonl') if r['disposition'] in {'source_equal','rebound'}]
    ledger=[resolve(r,components,gold) for r in eligible]
    jobs={}
    for row in ledger:
        if row['split_status'] not in {'verified_inherited_train_component','reconciled_inherited_train_component'}:
            for w in row['witnesses']:
                key=w['canonical_family'];jobs.setdefault(key,dict(canonical_family=key,question_ids=[],existing_components=w['matching_components'],required_action='verify_article_relation_closure_and_Gold_components_before_new_split'))['question_ids'].append(row['id'])
    summary=dict(rows=len(ledger),retained=sum(r['retained_current_train'] for r in ledger),new=sum(not r['retained_current_train'] for r in ledger),
                 all_statuses=dict(Counter(r['split_status'] for r in ledger)),
                 new_statuses=dict(Counter(r['split_status'] for r in ledger if not r['retained_current_train'])),
                 relation_family_jobs=len(jobs),train_admitted=0)
    args.output.mkdir(parents=True,exist_ok=False)
    for name,records in [('split-ledger.jsonl',ledger),('relation-resolution-jobs.jsonl',list(jobs.values()))]:
        (args.output/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    pins=dict(manifest['inputs']);pins[str(source/'manifest.json')]=digest(source/'manifest.json')
    pins.update({str(p):digest(p) for p in componentpaths})
    pins.update({str(latest/p):digest(latest/p) for p in ['manifest.json','component-registry.json','split-decisions.json','train.jsonl']})
    (args.output/'manifest.json').write_text(json.dumps(dict(inputs=pins,outputs={p.name:digest(p) for p in args.output.iterdir()}),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':main()
