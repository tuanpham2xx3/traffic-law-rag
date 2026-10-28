"""Create a separately assigned source edition; no semantic/train admission."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from tools.data.plan_unassigned_source_groups import propose, validate_assignable

SOURCE=Path('reports/reranker-balanced-v1/P1-split-v3')
PROPOSAL=Path('reports/reranker-balanced-v1/source-assignment-feasibility-v1.json')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path):return json.loads(Path(path).read_text(encoding='utf8'))


def apply_assignment(output,execution_id,*,root=ROOT,proposal_path=None):
    root=Path(root);output=Path(output)
    if not isinstance(execution_id,str) or not execution_id.strip():raise ValueError('missing_harness_execution_id')
    if output.exists():raise FileExistsError('immutable_assignment_output_exists')
    proposal_path=Path(proposal_path) if proposal_path is not None else root/PROPOSAL
    # `propose` verifies original source outputs and every pinned input, then
    # deterministically rebuilds component admissibility and whole-group DP.
    proposal=load(proposal_path);recomputed=propose(root)
    if proposal!=recomputed:raise ValueError('proposal_recomputation_mismatch')
    if proposal.get('gate')!='PASS_SOURCE_ASSIGNMENT_PROPOSAL':raise ValueError('source_assignment_proposal_not_pass')
    source=root/SOURCE;source_manifest=load(source/'manifest.json')
    components=load(source/'component-registry.json');decisions=load(source/'split-decisions.json')
    unresolved=load(source/'unresolved.json');summary=load(source/'summary.json')
    canonical={r['canonical_family'] for r in decisions if r['canonical_family']}
    gold={f for r in components for f in r['gold_members']}
    corrected={r['new_family'] for r in unresolved['corrected_origin_witnesses']}
    refnodes={r['source_node_id'] for r in unresolved['reference_witnesses']}
    by_component={r['component_id']:r for r in components}
    if len(by_component)!=len(components):raise ValueError('duplicate_component_id')
    assignments={r['component_id']:r for r in proposal['proposals']}
    if len(assignments)!=len(proposal['proposals']):raise ValueError('duplicate_proposal_component')
    source_rows={r['chunk_id']:r for r in decisions}
    for cid,assignment in assignments.items():
        row=by_component[cid]
        validate_assignable(row,canonical,gold,corrected,refnodes)
        if sorted(row['families'])!=assignment['families']:raise ValueError('proposal_component_members_changed')
        target=assignment['proposed_split']
        if target not in {'train','validation','test'}:raise ValueError('invalid_proposed_split')
        if row['prior_splits'] and row['prior_splits']!=[target]:raise ValueError('prior_split_reassigned')
        for decision in decisions:
            if decision['component_id']==cid:
                if decision['road_domain_allowed'] is not True:raise ValueError('component_domain_unverified:'+cid)
                if decision['canonical_family'] not in row['families']:raise ValueError('component_row_membership_mismatch')

    updated_components=[]
    for row in components:
        assignment=assignments.get(row['component_id'])
        if assignment:
            updated_components.append({**row,'split':assignment['proposed_split'],
                'reasons':['source_group_assignment_reviewed'],
                'assignment_provenance':{'proposal_sha256':sha(proposal_path),
                    'original_split':row['split'],'original_reasons':row['reasons'],
                    'semantic_admission':'pending'},'train_admitted':False})
        else:updated_components.append(row)
    new_by_component={r['component_id']:r for r in updated_components}
    updated_decisions=[]
    for row in decisions:
        assignment=assignments.get(row['component_id'])
        if assignment:
            updated_decisions.append({**row,'split':assignment['proposed_split'],
                'source_assignment_proposal_sha256':sha(proposal_path),
                'source_eligibility_pending_semantic_review':True,'train_admitted':False})
        else:updated_decisions.append(row)

    # Reverify unchanged blocked/current assignments and component closure from
    # the actual exported edge list, rather than trusting summary counters.
    for row in updated_decisions:
        prior=source_rows[row['chunk_id']]
        if prior['component_id'] not in assignments and row!=prior:raise ValueError('unapproved_row_change')
        if prior['split'] in {'gold_blocked','train','validation','test'} and row['split']!=prior['split']:
            raise ValueError('blocked_or_frozen_split_changed')
    family_components={f:r['component_id'] for r in components for f in r['families']}
    edge_bytes=(source/'relation-evidence.jsonl').read_bytes()
    edges=[json.loads(line) for line in edge_bytes.decode('utf8').splitlines() if line.strip()]
    for edge in edges:
        if family_components[edge['a']]!=family_components[edge['b']]:raise ValueError('edge_crosses_source_components')
    family_counts=Counter()
    for family in canonical:
        family_counts[new_by_component[family_components[family]]['split']]+=1
    for split,count in proposal['final_family_counts'].items():
        if family_counts[split]!=count:raise ValueError('final_assignment_counts_disagree')
    updated_unresolved={**unresolved,'components':[r for r in unresolved['components']
        if r['component_id'] not in assignments],
        'resolved_assignment_components':sorted(assignments)}
    updated_summary={**summary,'gate':'PASS_SPLIT','execution_id':execution_id,
        'source_assignment_revision':'assigned-v4','train_admitted':0,
        'metrics':{**summary['metrics'],'family_splits':dict(family_counts),
            'newly_assigned_components':len(assignments),'newly_assigned_canonical_families':sum(len(r['families']) for r in assignments.values())},
        'source_eligibility_pending_semantic_review':True,
        'assignment_proposal_sha256':sha(proposal_path),
        'limitations':summary['limitations']+[
            'New assignments resolve only source-group partition; semantic units, topics, pair384 and train examples remain unverified.']}
    inputs={str(source/'manifest.json'):sha(source/'manifest.json'),str(proposal_path):sha(proposal_path),
            **{str(source/name):pin for name,pin in source_manifest['outputs'].items()},
            **proposal['manifest']['inputs']}
    for name,pin in inputs.items():
        if sha(name)!=pin:raise ValueError('input_changed_before_export:'+name)
    output.mkdir(parents=True)
    def write(name,value):
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (output/'relation-evidence.jsonl').write_bytes(edge_bytes)
    write('component-registry.json',updated_components)
    write('split-decisions.json',updated_decisions)
    write('unresolved.json',updated_unresolved)
    write('summary.json',updated_summary);write('gate.json',updated_summary)
    for name,pin in inputs.items():
        if sha(name)!=pin:raise ValueError('input_changed_during_export:'+name)
    write('manifest.json',{'edition':'balanced-source-assigned-v4','gate':'PASS_SPLIT','execution_id':execution_id,
        'inputs':inputs,'code_dependencies':{str(root/'tools/data/apply_unassigned_source_groups.py'):sha(__file__),
            str(root/'tools/data/plan_unassigned_source_groups.py'):sha(root/'tools/data/plan_unassigned_source_groups.py')},
        'outputs':{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()},'train_admitted':0})
    return updated_summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--harness-execution-id',required=True);args=parser.parse_args()
    print(json.dumps(apply_assignment(args.output,args.harness_execution_id),ensure_ascii=True))
