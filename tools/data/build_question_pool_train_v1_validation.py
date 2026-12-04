from __future__ import annotations
import hashlib,json,re
from pathlib import Path
from typing import Any
import yaml
from tools.data.question_pool_train_v1_split_v4 import build_relation_components
from tools.data.question_pool_train_v1_dataset import DatasetGateError

ROOT=Path(__file__).resolve().parents[2]
DEV=ROOT/'evals/gold/dev.yaml'
SPLIT_MANIFEST=ROOT/'reports/synthetic-500-20261025/split-manifest.json'
TRAIN_COMPONENTS=ROOT/'reports/question-pool-train-v1-split-v4/component-registry.json'
RELATIONS=ROOT/'reports/reranker-source-correction-20261027/relations-v2/family-decisions.json'
RELATION_EDGES=ROOT/'reports/reranker-source-correction-20261027/relations-v2/relation-edges.json'
CORPUS=Path(r'C:\PROJECT\GP-corpus-clean-v2\data\laws\workspace_v2\build\base\corpus_v1_chunks.jsonl')
HOLDOUT=ROOT/'reports/question-pool-train-v1-holdout-source-v1/source-rebind.jsonl'
HOLDOUT_MANIFEST=ROOT/'reports/question-pool-train-v1-holdout-source-v1/manifest.json'
OUT=ROOT/'reports/question-pool-train-v1-dataset-v1'
TEST_SHA='67ce3570dcb94333944e7c74e6c4d611e84ad79c40f5cca4c12a0dd6e0001ad4'

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def fsha(p:Path)->str:return sha(p.read_bytes())
def load(p:Path)->Any:return json.loads(p.read_text(encoding='utf-8'))
def jl(p:Path)->list[dict[str,Any]]:return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
def norm(s:str)->str:return re.sub(r'\s+',' ',s).strip().casefold()
def writejl(p:Path,rows:list[Any])->None:p.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows),encoding='utf-8')
def writej(p:Path,o:Any)->None:p.write_text(json.dumps(o,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')

def build()->dict[str,Any]:
    dev_doc=yaml.safe_load(DEV.read_text(encoding='utf-8')); cases=dev_doc['cases']
    chunks=[json.loads(x) for x in CORPUS.read_text(encoding='utf-8').splitlines() if x.strip()]; byid={r['chunk_id']:r for r in chunks}
    decisions=load(RELATIONS);edge_doc=load(RELATION_EDGES);edges=edge_doc.get('edges',[]) if isinstance(edge_doc,dict) else edge_doc
    component,_=build_relation_components(chunks,family_decisions=decisions,relation_edges=edges)
    train_families={f for r in load(TRAIN_COMPONENTS) for f in r['canonical_families']}
    hold_rows=jl(HOLDOUT);test_families={f for g in hold_rows if g['split']=='test' and g['disposition']=='candidate_holdout_source' for f in g['relation_component_members']}
    used_train_queries={norm(r['query']) for r in jl(OUT/'train.jsonl')}
    selected=[]; excluded={}
    for case in cases:
        refs=case.get('relevant_chunk_ids',[])
        reason=None
        if not refs:reason='no_relevant_chunk_ids'
        elif any(cid not in byid for cid in refs):reason='source_chunk_not_in_current_corpus'
        elif not case.get('question') or not isinstance(case.get('question'),str):reason='query_missing'
        elif norm(case['question']) in used_train_queries:reason='query_overlaps_train'
        else:
            families={'::'.join(cid.split('::')[:2]) for cid in refs}
            members={m for f in families for m in component.get(f,[f])}
            if members & train_families:reason='relation_component_overlaps_train'
            elif members & test_families:reason='relation_component_overlaps_test'
            elif not case.get('required_facts'):reason='required_facts_missing'
        if reason:
            excluded[reason]=excluded.get(reason,0)+1;continue
        bindings=[]
        for cid in refs:
            row=byid[cid]
            bindings.append({'chunk_id':cid,'doc_id':row['doc_id'],'canonical_family':'::'.join(cid.split('::')[:2]),
                             'source_content_hash':row.get('content_hash'),'text_sha256':sha(row['text'].encode('utf-8')),
                             'page_start':row.get('page_start'),'page_end':row.get('page_end')})
        selected.append({'schema':'question-pool-train-v1-validation-case-v1','case_id':case['id'],
                         'query':case['question'],'required_facts':case['required_facts'],
                         'relevant_chunk_ids':refs,'expected_doc_ids':case.get('expected_doc_ids',[]),
                         'expected_citations':case.get('expected_citations',[]),'domain':case.get('domain'),
                         'reasoning_type':case.get('reasoning_type'),'difficulty':case.get('difficulty'),
                         'source_bindings':bindings,'source_eval_scope':'source-relative retrieval; legal validity not certified',
                         'reviewer':'Gold dev source case; exact current-corpus chunk IDs and text hashes rebound by Codex',
                         'provider_calls':0})
    if len(selected)!=17:raise DatasetGateError(f'validation_case_count_changed:{len(selected)}')
    OUT.mkdir(parents=True,exist_ok=True);writejl(OUT/'validation.jsonl',selected)
    split=load(SPLIT_MANIFEST)
    test_ref=next((x for x in split.get('gold_inputs',[]) if str(x.get('path','')).replace('/','\\').endswith('evals\\gold\\test.yaml')),None)
    if not test_ref or test_ref.get('sha256')!=TEST_SHA:raise DatasetGateError('sealed_test_hash_reference_mismatch')
    validation_component_ids={min(component.get('::'.join(cid.split('::')[:2]), ['::'.join(cid.split('::')[:2])]))
                              for case in selected for cid in case['relevant_chunk_ids']}
    summary={'schema':'question-pool-train-v1-validation-summary-v1','validation_questions':len(selected),
             'validation_source_components':len(validation_component_ids),
             'relevant_chunk_references':sum(len(x['relevant_chunk_ids']) for x in selected),
             'unique_relevant_chunks':len({c for x in selected for c in x['relevant_chunk_ids']}),
             'unresolved_source_references':0,'excluded_gold_dev_cases':excluded,
             'train_overlap':0,'test_source_overlap':0,
             'test_gold_path':test_ref['path'],'test_gold_sha256':TEST_SHA,'test_gold_contents_opened':False,
             'gate':'PASS_VALIDATION_SOURCE_REBIND_TEST_REMAINS_SEALED',
             'legal_validity_certified':False,'reviewer':'Codex /root','provider_calls':0}
    writej(OUT/'validation-summary.json',summary)
    inputs=[DEV,SPLIT_MANIFEST,TRAIN_COMPONENTS,RELATIONS,RELATION_EDGES,CORPUS,HOLDOUT,HOLDOUT_MANIFEST,OUT/'train.jsonl',Path(__file__).resolve(),Path(__file__).with_name('question_pool_train_v1_split_v4.py')]
    manifest={'schema':'question-pool-train-v1-validation-manifest-v1','inputs':{str(p):fsha(p) for p in inputs},
              'outputs':{'validation.jsonl':fsha(OUT/'validation.jsonl'),'validation-summary.json':fsha(OUT/'validation-summary.json')},
              'sealed_test_reference':{'path':test_ref['path'],'sha256':TEST_SHA,'source_split_manifest_sha256':fsha(SPLIT_MANIFEST),'contents_opened':False},
              'summary':summary}
    writej(OUT/'validation-manifest.json',manifest)
    return summary

def verify()->dict[str,Any]:
    m=load(OUT/'validation-manifest.json')
    for p,h in m['inputs'].items():
        if not Path(p).is_file() or fsha(Path(p))!=h:raise DatasetGateError('validation_input_hash_mismatch')
    for p,h in m['outputs'].items():
        if fsha(OUT/p)!=h:raise DatasetGateError('validation_output_hash_mismatch')
    rows=jl(OUT/'validation.jsonl');s=load(OUT/'validation-summary.json')
    if s!=m['summary'] or len(rows)!=s['validation_questions']:raise DatasetGateError('validation_count_or_summary_mismatch')
    if any(not r['relevant_chunk_ids'] or len(r['relevant_chunk_ids'])!=len(r['source_bindings']) for r in rows):raise DatasetGateError('validation_source_binding_missing')
    if m['sealed_test_reference'].get('contents_opened') is not False or m['sealed_test_reference'].get('sha256')!=TEST_SHA:raise DatasetGateError('sealed_test_reference_invalid')
    return {'gate':s['gate'],'validation_questions':len(rows),'test_gold_contents_opened':False,'manifest_sha256':fsha(OUT/'validation-manifest.json')}

if __name__=='__main__':
 import argparse
 a=argparse.ArgumentParser();a.add_argument('--verify',action='store_true');x=a.parse_args()
 print(json.dumps(verify() if x.verify else build(),ensure_ascii=False,indent=2,sort_keys=True))
