"""Prepare a separate union pilot edition without auditing/writing parent stages."""
from pathlib import Path
import argparse,json
from tools.data import run_corrected_coverage_generation as generation
from tools.data import audit_deeper_expansion_capacity as capacity
from tools.data import audit_final_expansion_capacity as prior
from tools.data.coverage_slots import build_slots
from tools.data.coverage_campaign import write

ROOT=prior.ROOT/'union-generation-v2'
UNION=prior.ROOT/'final-capacity-v2'


def merge_inventory(inventories):
    merged={}
    fields=('runtime_passage','passage_hash','source_group','doc_id','source_family','split','status','source_revision')
    for rows in inventories:
        for row in rows:
            sid=row['source_id']
            if sid in merged and any(merged[sid].get(f)!=row.get(f) for f in fields):
                raise ValueError('overlapping_inventory_changed:'+sid)
            merged.setdefault(sid,row)
    return list(merged.values())


def reserve_slots(slots,veto):
    return [{'id':s['slot_id'],'positive_chunk_id':s['source_id'],'query':'',
             'required_facts':s['facts'],'style':s['style'],'source_group':s['source_group']}
            for s in slots if s['slot_id'] not in veto]


def plan_slots(atoms,inventory,baseline,old_slots,veto,attempted,gold):
    # Veto facts are exclusions, but never consume source/family capacity.
    eligible,_=prior.prepare_atoms(atoms,attempted,old_slots)
    reserved=reserve_slots(old_slots,veto)
    slots,report=build_slots(eligible,inventory,baseline+reserved,gold,200)
    pseudo=reserve_slots(slots,set())
    extra,extra_report=build_slots(eligible,inventory,baseline+reserved+pseudo,gold,120)
    slots+=extra
    if len({s['slot_id'] for s in slots})!=len(slots):raise ValueError('duplicate_union_slots')
    # Bounded lexical neighbors plus all same-group references, as in the
    # original prepare contract. Full prior registry is pinned for later R3.
    for slot in slots:
        known={n['id'] for n in slot['existing_neighbors']}
        slot['existing_neighbors'] += [{'id':p['id'],'query':p['query'],'required_facts':p['required_facts']}
                                      for p in attempted+reserved
                                      if p['source_group']==slot['source_group'] and p['id'] not in known]
    return slots,report,extra_report,reserved


def prepare(root=ROOT,union=UNION):
    root=Path(root);union=Path(union);stage=root/'generation-stage'
    if root.exists():raise FileExistsError('Immutable union generation revision already exists')
    manifest=prior.read(union/'manifest.json')
    for field in ('inputs','code'):
        for p,h in manifest[field].items():
            if prior.sha(p)!=h:raise ValueError('union_dependency_changed:'+p)
    for n,h in manifest['outputs'].items():
        if prior.sha(union/n)!=h:raise ValueError('union_output_changed:'+n)
    # Independently rebuild raw-backed source reviews without writer audits.
    roots=(prior.ROOT,prior.SECOND,capacity.DEEP)
    for i,r in enumerate(roots):capacity.read_revision(r,i==2,i==0)
    baseline_info=generation.verify_baseline(generation.BASELINE,False)
    if baseline_info.get('provisional'):raise ValueError('frozen_baseline_required')
    inventory=merge_inventory([prior.lines(r/'source-inventory.jsonl') for r in roots])
    baseline=prior.lines(generation.BASELINE)
    old_stage=prior.ROOT/'generation-stage';old_slots=prior.read(old_stage/'slots-all.json')
    allocation=prior.read(union/'allocation.json');veto=set(allocation['veto_slot_ids'])
    if {s['slot_id'] for s in old_slots if s['slot_id'] not in veto}!=set(allocation['priority_slot_ids']):
        raise ValueError('priority_reservations_changed')
    attempted=prior.lines(prior.BASE/'frozen-draft.jsonl')+prior.lines(prior.OLD/'positives-new.jsonl')
    gold,_,gold_inputs=generation.gold_inventory()
    expected={str(Path(r['path'])):r['sha256'] for r in prior.read(generation.CORRECTION/'relations-v2/manifest.json')['gold_inputs']}
    if {str(Path(r['path'])):r['sha256'] for r in gold_inputs}!=expected:raise ValueError('Gold_inventory_changed')
    for p,h in expected.items():
        if prior.sha(p)!=h:raise ValueError('Gold_input_changed:'+p)
    slots,report,extra_report,reserved=plan_slots(prior.read(union/'additional-backlog.json'),inventory,baseline,old_slots,veto,attempted,gold)
    inputs={**manifest['inputs'],str(union/'manifest.json'):prior.sha(union/'manifest.json')}
    inputs.update({str(union/n):h for n,h in manifest['outputs'].items()})
    inputs.update({str(prior.ROOT/'budget.json'):prior.sha(prior.ROOT/'budget.json'),**expected})
    stage.mkdir(parents=True)
    prior.jsonl(stage/'source-inventory.jsonl',inventory);write(stage/'slots-all.json',slots)
    prior.jsonl(stage/'prior-attempted-queries.jsonl',attempted)
    (stage/'budget.json').write_bytes((prior.ROOT/'budget.json').read_bytes())
    write(stage/'billing.json',{'root':str(prior.ROOT)})
    write(stage/'reserved-priority-slots.json',reserved);write(stage/'reserved-prior-veto-ids.json',sorted(veto))
    summary={'gate':'PREPARED_PILOT20_ONLY','baseline_queries':len(baseline),
        'reserved_prior_candidates':len(reserved),'needed_final_new':550-len(baseline),
        'slots':len(slots),'attempt_cap':320,'pilot_size':min(20,len(slots)),
        'api_requests':0,'train_admitted':0,'initial_dispositions':report['disposition_counts'],
        'extra_dispositions':extra_report['disposition_counts'],
        'limits':['Reserved prior slots are candidates, not accepted questions.',
                  'Packet references are bounded lexical neighbors plus same-group attempts; full pinned prior registry requires later R3 global semantic review.',
                  'Final merging all waves requires a separate adapter and all semantic/negative gates.']}
    write(stage/'prepare-summary.json',summary)
    for p in stage.iterdir():
        if p.is_file():inputs[str(p)]=prior.sha(p)
    gate=prior.read(prior.ROOT/'admission-gate.json');gate['inputs'].update(inputs)
    write(stage/'admission-gate.json',gate)
    inputs[str(stage/'admission-gate.json')]=prior.sha(stage/'admission-gate.json')
    code=[Path(__file__),Path(generation.__file__),Path(capacity.__file__),Path(prior.__file__),
          Path('tools/data/coverage_slots.py'),Path('tools/data/coverage_expansion.py'),
          Path('tools/data/revision_review_client.py'),Path('tools/data/repair_reranker_dataset.py'),
          Path('traffic_rag/runtime/onnx_reranker.py')]
    write(stage/'prepared-manifest.json',{'inputs':inputs,'code':{str(p):prior.sha(p) for p in code},'train_admitted':0})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=ROOT);parser.add_argument('--union',type=Path,default=UNION)
    args=parser.parse_args();print(json.dumps(prepare(args.root,args.union),ensure_ascii=False))
