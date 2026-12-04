from __future__ import annotations
import hashlib, json
from pathlib import Path
from typing import Any

from tools.data.question_pool_train_v1_split_v4 import build_relation_components

ROOT=Path(__file__).resolve().parents[2]
OLD_SPLIT=ROOT/'reports/synthetic-500-20261025/split-manifest.json'
OLD_CORPUS=ROOT/'reports/production-candidate-20261010/P4/source-corpus.jsonl'
CURRENT_CORPUS=Path(r'C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\base\corpus_v1_chunks.jsonl')
RELATIONS=ROOT/'reports/reranker-source-correction-20261027/relations-v2/family-decisions.json'
CLOSURE=ROOT/'reports/question-pool-train-v1-split-v4/source-relation-closure.json'
RELATION_EDGES=ROOT/'reports/reranker-source-correction-20261027/relations-v2/relation-edges.json'
TRAIN_COMPONENTS=ROOT/'reports/question-pool-train-v1-split-v4/component-registry.json'
OUT=ROOT/'reports/question-pool-train-v1-holdout-source-v1'

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def file_sha(p:Path)->str:return sha(p.read_bytes())
def load(p:Path)->Any:return json.loads(p.read_text(encoding='utf-8'))
def rows(p:Path)->list[dict[str,Any]]:return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def dumpj(p:Path,v:Any)->None:p.write_text(json.dumps(v,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
def dumpjl(p:Path,rs:list[Any])->None:p.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rs),encoding='utf-8')

class GateError(ValueError):pass

def build()->dict[str,Any]:
    old=load(OLD_SPLIT); old_rows={r['chunk_id']:r for r in rows(OLD_CORPUS)}
    current_rows={r['chunk_id']:r for r in rows(CURRENT_CORPUS)}
    decisions=load(RELATIONS); closure=load(CLOSURE)
    protected=set(closure['protected_gold_families'])
    train_families={f for r in load(TRAIN_COMPONENTS) for f in r['canonical_families']}
    edge_payload=load(RELATION_EDGES)
    edges=edge_payload.get('edges',[]) if isinstance(edge_payload,dict) else edge_payload
    relation_components, current_edges=build_relation_components(
        current_rows.values(), family_decisions=decisions, relation_edges=edges
    )
    grouped=[]; rejected=[]
    for g in old['groups']:
        split=g.get('split')
        if split not in {'validation','test'}:continue
        fams=g.get('families',[])
        comp_members={member for f in fams for member in relation_components.get(f, [f])}
        comp_ids={min(relation_components.get(f, [f])) for f in fams}
        absent=[f for f in fams if f not in relation_components]
        prior_split_values={sp for f in fams if f in decisions for sp in decisions[f].get('prior_splits',[])}
        gold_direct=sorted(set(fams)&protected)
        gold_related=sorted(comp_members&protected)
        train_overlap=sorted(comp_members&train_families)
        reasons=[]
        if absent:reasons.append('relation_family_unmapped')
        if gold_direct or gold_related:reasons.append('gold_protected_component')
        if train_overlap:reasons.append('relation_component_overlaps_current_train')
        if 'train' in prior_split_values:reasons.append('historical_train_component_overlap')
        if split not in prior_split_values:reasons.append('historical_split_assignment_mismatch')
        bound=[]; missing=[]; drift=[]
        for cid in g.get('chunk_ids',[]):
            prior=old_rows.get(cid); now=current_rows.get(cid)
            if not prior or not now:missing.append(cid);continue
            old_text=prior.get('text',''); new_text=now.get('text','')
            if not isinstance(old_text,str) or not isinstance(new_text,str) or old_text!=new_text:
                drift.append(cid);continue
            bound.append({'chunk_id':cid,'doc_id':now.get('doc_id'),'canonical_family':'::'.join(cid.split('::')[:2]),
                          'page_start':now.get('page_start'),'page_end':now.get('page_end'),
                          'text_sha256':sha(new_text.encode('utf-8')),
                          'old_content_hash':prior.get('content_hash'),'current_content_hash':now.get('content_hash')})
        if missing:reasons.append('source_chunk_missing')
        if drift:reasons.append('source_text_drift')
        row={'old_group_id':g['id'],'split':split,'families':fams,'relation_component_ids':sorted(comp_ids),'relation_component_members':sorted(comp_members),
             'chunk_count':len(g.get('chunk_ids',[])),'source_bindings':bound,
             'disposition':'candidate_holdout_source' if not reasons else 'excluded',
             'reasons':reasons,'gold_direct_families':gold_direct,'gold_related_families':gold_related,
             'train_overlapping_components':train_overlap,'prior_split_values':sorted(prior_split_values),'unmapped_families':absent,
             'missing_chunk_ids':missing,'text_drift_chunk_ids':drift}
        (grouped if not reasons else rejected).append(row)
    # Do not admit either side when a full current relation component was split
    # across historical validation and test assignments.
    all_rows=grouped+rejected
    split_claims={}
    for row in all_rows:
        for comp in row['relation_component_ids']:
            split_claims.setdefault(comp,set()).add(row['split'])
    cross={c for c,splits in split_claims.items() if {'validation','test'}<=splits}
    if cross:
        revised=[]
        for row in grouped:
            if set(row['relation_component_ids'])&cross:
                row={**row,'disposition':'excluded','reasons':row['reasons']+['current_relation_component_crosses_validation_test']}
                rejected.append(row)
            else:revised.append(row)
        grouped=revised
    accepted_val={c for r in grouped if r['split']=='validation' for c in r['relation_component_ids']}
    accepted_test={c for r in grouped if r['split']=='test' for c in r['relation_component_ids']}
    if accepted_val & accepted_test:raise GateError('validation_test_component_overlap')
    OUT.mkdir(parents=True,exist_ok=True)
    dumpjl(OUT/'source-rebind.jsonl',grouped+rejected)
    summary={'schema':'question-pool-train-v1-holdout-source-summary-v1',
             'historical_validation_groups':sum(g['split']=='validation' for g in old['groups']),
             'historical_test_groups':sum(g['split']=='test' for g in old['groups']),
             'rebound_validation_groups':sum(r['split']=='validation' for r in grouped),
             'rebound_test_groups':sum(r['split']=='test' for r in grouped),
             'validation_components':len(accepted_val),'test_components':len(accepted_test),
             'current_relation_closure_families':len(relation_components),
             'current_relation_edge_rows':len(current_edges),
             'excluded_groups':len(rejected),'exact_text_rebinds':sum(len(r['source_bindings']) for r in grouped),
             'missing_chunks':sum(len(r['missing_chunk_ids']) for r in grouped),
             'text_drift_chunks':sum(len(r['text_drift_chunk_ids']) for r in grouped),
             'validation_test_component_overlap':len(accepted_val&accepted_test),
             'current_train_component_overlap':sum(bool(r['train_overlapping_components']) for r in grouped),
             'gold_protected_groups':sum(bool(r['gold_direct_families'] or r['gold_related_families']) for r in rejected),
             'is_question_dataset':False,'evaluation_questions_admitted':0,
             'gate':'PASS_SOURCE_REBIND_CANDIDATE_GROUPS_NEED_QUERY_AUTHORING',
             'test_gold_opened':False,'sealed_test_sha256':'67ce3570dcb94333944e7c74e6c4d611e84ad79c40f5cca4c12a0dd6e0001ad4','legal_validity_certified':False,'reviewer':'Codex /root','provider_calls':0}
    dumpj(OUT/'summary.json',summary)
    inputs=[OLD_SPLIT,OLD_CORPUS,CURRENT_CORPUS,RELATIONS,RELATION_EDGES,CLOSURE,TRAIN_COMPONENTS,Path(__file__).resolve(),Path(__file__).with_name('question_pool_train_v1_split_v4.py')]
    manifest={'schema':'question-pool-train-v1-holdout-source-manifest-v1','inputs':{str(p):file_sha(p) for p in inputs},
              'outputs':{'source-rebind.jsonl':file_sha(OUT/'source-rebind.jsonl'),'summary.json':file_sha(OUT/'summary.json')},
              'summary':summary,'reviewer':'Codex /root','provider_calls':0}
    dumpj(OUT/'manifest.json',manifest)
    return summary

def verify()->dict[str,Any]:
    manifest=load(OUT/'manifest.json')
    for p,h in manifest['inputs'].items():
        if not Path(p).is_file() or file_sha(Path(p))!=h:raise GateError('holdout_input_hash_mismatch')
    for p,h in manifest['outputs'].items():
        if file_sha(OUT/p)!=h:raise GateError('holdout_output_hash_mismatch')
    s=load(OUT/'summary.json')
    if s!=manifest['summary']:raise GateError('holdout_summary_manifest_mismatch')
    rows_=rows(OUT/'source-rebind.jsonl')
    if any(r['disposition']=='candidate_holdout_source' and (r['reasons'] or r['missing_chunk_ids'] or r['text_drift_chunk_ids'] or r['gold_direct_families'] or r['gold_related_families'] or r['train_overlapping_components']) for r in rows_):raise GateError('unsafe_holdout_candidate')
    if s['evaluation_questions_admitted']!=0 or s['test_gold_opened'] is not False:raise GateError('holdout_scope_violation')
    return {'gate':s['gate'],'validation_components':s['validation_components'],'test_components':s['test_components'],'evaluation_questions_admitted':0,'manifest_sha256':file_sha(OUT/'manifest.json')}

if __name__=='__main__':
 import argparse
 ap=argparse.ArgumentParser();ap.add_argument('--verify',action='store_true');a=ap.parse_args()
 print(json.dumps(verify() if a.verify else build(),ensure_ascii=False,indent=2,sort_keys=True))
