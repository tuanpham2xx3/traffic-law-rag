"""Create-only source component split revision; never changes prior eligibility.

Lexical edges are conservative leakage diagnostics, not production retrieval or
verified legal relationships. Document references intentionally over-connect.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.data.audit_corrected_source_relations import canonical_family, exact_body_edges, lexical_edges
from tools.data.improve_synthetic_pilot import family
from tools.data.synthetic_500 import tt13_roots

CANDIDATE=Path('reports/reranker-source-correction-20261027/candidate-v5')
SPLIT=Path('reports/synthetic-500-20261025/split-manifest.json')
OLD=Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')
CONTAMINATION=Path('evals/gold/h1/contamination-registry.json')
CONTAMINATION_PIN=Path('evals/gold/h1/contamination-registry.sha256')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def rows(path):
    return [json.loads(s) for s in Path(path).read_text(encoding='utf-8-sig').splitlines() if s.strip()]


def verify_pins(pins, root=Path('.')):
    for name, expected in pins.items():
        path=Path(root)/name
        if not path.is_file() or sha(path)!=expected:
            raise ValueError('input_hash_mismatch:'+str(name))


def build_relation_graph(corpus, prior_groups, *, include_near=True):
    current=[];dispositions=[];by_doc=defaultdict(set);symbols={}
    roots=tt13_roots(corpus)
    for row in corpus:
        f=canonical_family(row)
        if f:
            current.append({**row,'family':f});by_doc[row['doc_id']].add(f)
            if row.get('official_symbol'):symbols[row['official_symbol'].casefold()]=row['doc_id']
        root=roots.get(row['chunk_id']) if row['doc_id']=='TT-13-2025-BCA-P1' else None
        road_allowed=row['doc_id']!='TT-13-2025-BCA-P1' or root in {6,7,9,10,11,12}
        path=row.get('article_path') or {}
        reason=('not_canonical_article' if not f else
                'excluded_nonroad_or_unknown_tt13_root' if not road_allowed else
                'appendix_requires_separate_scope_review' if path.get('appendix') else
                'table_requires_separate_scope_review' if path.get('table') else
                'canonical_article_pending_split')
        dispositions.append({'chunk_id':row['chunk_id'],'canonical_family':f,
                             'reason':reason,'road_domain_allowed':road_allowed,'tt13_root_article':root,
                             'train_admitted':False})
    edges=exact_body_edges(current)
    for group in prior_groups:
        fs=group['families']
        for other in fs[1:]:
            edges.append({'a':fs[0],'b':other,'kind':'locked_prior_group','prior_group_id':group['id']})
    near_stats={}
    if include_near:
        # All nonempty canonical bodies are considered; do not inherit v2's
        # length/page/boilerplate eligibility gate.
        near,near_stats=lexical_edges([r for r in current if r['text'].strip()])
        edges.extend(near)
    known={r['family'] for r in current}
    unresolved=[]
    for row in current:
        text=row['text'];f=row['family'];own_doc=re.sub(r'-P[12]$','',row['doc_id'])
        for match in re.finditer(r'Điều\s+(\d+)\b',text,re.I):
            target=own_doc+'::dieu_'+match.group(1)
            if target in known and target!=f:
                edges.append({'a':f,'b':target,'kind':'internal_article_reference',
                              'witness_chunk_ids':[row['chunk_id']], 'quote':match.group(0),
                              'interpretation':'conservative_same_document_possible_reference_not_legal_validation'})
        lower=text.casefold()
        for symbol,doc in symbols.items():
            if doc==row['doc_id'] or symbol not in lower:continue
            for target in sorted(by_doc[doc]):
                if f!=target:
                    edges.append({'a':f,'b':target,'kind':'cross_document_symbol_reference_conservative',
                                  'witness_chunk_ids':[row['chunk_id']], 'referenced_symbol':symbol,
                                  'interpretation':'document_scope_overconnection_not_verified_amendment'})
    # De-duplicate witnesses without dropping relation kinds/provenance.
    unique={json.dumps(e,sort_keys=True,ensure_ascii=False):e for e in edges}
    return {'families':sorted(known),'edges':[unique[k] for k in sorted(unique)],
            'row_dispositions':dispositions,'unresolved':unresolved,'near_diagnostic':near_stats}


def assign_component_splits(graph, prior_groups, gold_families, corrected_origins):
    parent={f:f for f in set(graph['families'])|set(gold_families)}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x:
            parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    prior=defaultdict(set)
    for group in prior_groups:
        if group['split'] not in {'train','validation','test'}:raise ValueError('invalid_prior_split')
        for f in group['families']:prior[f].add(group['split']);find(f)
        for f in group['families'][1:]:union(group['families'][0],f)
    for e in graph['edges']:union(e['a'],e['b'])
    members=defaultdict(set)
    for f in list(parent):members[find(f)].add(f)
    out={};components=[]
    active=set(graph['families'])
    for component,fs in sorted(members.items()):
        splits=set().union(*(prior[f] for f in fs));reasons=[]
        if fs & set(gold_families):split='gold_blocked';reasons.append('explicit_gold_component')
        elif len(splits)>1:split='quarantine';reasons.append('prior_split_conflict')
        elif fs & set(corrected_origins):split='quarantine';reasons.append('corrected_origin_unreviewed')
        elif any(not prior[f] for f in fs&active):split='quarantine';reasons.append('unassigned_family')
        elif splits:split=next(iter(splits))
        else:split='quarantine';reasons.append('no_prior_assignment')
        record={'component_id':component,'families':sorted(fs),'split':split,
                'prior_splits':sorted(splits),'reasons':reasons,
                'gold_members':sorted(fs & set(gold_families)),
                'corrected_origin_members':sorted(fs & set(corrected_origins)),
                'train_admitted':False}
        components.append(record)
        for f in fs&active:out[f]=record
    return {'families':out,'components':components}


def _write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def _jsonl(path,data):
    path.write_text(''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in data),encoding='utf8')


def run(output, execution_id, root=ROOT):
    root=Path(root);output=Path(output)
    if not output.is_absolute():output=root/output
    if output.exists():raise FileExistsError('immutable_output_exists:'+str(output))
    split=load(root/SPLIT);candidate_manifest=load(root/CANDIDATE/'manifest.json')
    pins={str(SPLIT):sha(root/SPLIT),str(CANDIDATE/'manifest.json'):sha(root/CANDIDATE/'manifest.json'),
          str(OLD):split['corpus_sha256']}
    pins.update({r['path']:r['sha256'] for r in split['gold_inputs']})
    pins.update({str(CANDIDATE/name):digest for name,digest in candidate_manifest['outputs'].items()})
    verify_pins(pins,root)
    expected_paths={str(Path(r['path'])).replace('\\','/') for r in split['gold_inputs']}
    current_paths={str(p.relative_to(root)).replace('\\','/') for p in (root/'evals/gold').rglob('*.yaml')}
    current_paths.add('reports/production-candidate-20261010/P4/demo-query-v1/provisional-gold100.json')
    if expected_paths!=current_paths:raise ValueError('gold_input_inventory_changed')
    contamination_pin=(root/CONTAMINATION_PIN).read_text(encoding='utf8').split()[0]
    verify_pins({str(CONTAMINATION):contamination_pin},root)
    pins[str(CONTAMINATION)]=contamination_pin;pins[str(CONTAMINATION_PIN)]=sha(root/CONTAMINATION_PIN)
    gold=set()
    for row in split['gold_inputs']:
        raw=(root/row['path']).read_text(encoding='utf8-sig')
        gold.update(family(m.group()) for m in re.finditer(r'[A-Z0-9-]+::dieu_\d+',raw))
    contamination_raw=(root/CONTAMINATION).read_text(encoding='utf8')
    gold.update(family(m.group()) for m in re.finditer(r'[A-Z0-9-]+::dieu_\d+',contamination_raw))
    corpus=rows(root/CANDIDATE/'source-corpus.candidate.jsonl')
    by_id={r['chunk_id']:r for r in corpus};corrected=set();witnesses=[]
    for m in load(root/CANDIDATE/'chunk-mapping.json'):
        old_family=family(m['old_id'])
        for cid in m['new_ids']:
            f=canonical_family(by_id[cid])
            if f and f!=old_family:
                corrected.add(f);witnesses.append({'old_id':m['old_id'],'new_id':cid,'new_family':f})
    graph=build_relation_graph(corpus,split['groups'])
    result=assign_component_splits(graph,split['groups'],gold,corrected)
    counts=Counter(r['split'] for r in result['families'].values())
    unresolved=[{'kind':'quarantined_component',**r} for r in result['components'] if r['split']=='quarantine']
    blockers=[]
    if any(counts.get(s,0)==0 for s in ('train','validation','test')):
        blockers.append('independent_split_capacity_absent_after_conservative_closure')
    gate='STOP_NOT_MET_SPLIT' if blockers else 'PASS_SPLIT'
    summary={'gate':gate,'execution_id':execution_id,'metrics':{
        'candidate_rows':len(corpus),'canonical_families':len(graph['families']),
        'components':len(result['components']),'family_splits':dict(counts),
        'relation_edges':len(graph['edges']),'gold_inputs_verified':len(split['gold_inputs']),
        'gold_families':len(gold),'corrected_origin_families':len(corrected)},
        'blockers':blockers,'train_admitted':0,'api_requests':0,
        'relation_kind_counts':dict(Counter(e['kind'] for e in graph['edges'])),
        'limitations':['Document-symbol and internal-article edges deliberately over-connect; they are leakage guards, not verified legal relations.',
        'Char TF-IDF near similarity is a diagnostic, not production retrieval or semantic duplicate certification.',
        'The contamination registry provides question novelty history; no family is inferred from question words.',
        'No eligibility boolean is inherited from relations-v2. No split/Gold source is modified.']}
    output.mkdir(parents=True)
    _jsonl(output/'relation-evidence.jsonl',graph['edges'])
    _write(output/'component-registry.json',result['components'])
    dispositions=[]
    for r in graph['row_dispositions']:
        info=result['families'].get(r['canonical_family'])
        dispositions.append({**r,'split':info['split'] if info else 'excluded_noncanonical',
                             'component_id':info['component_id'] if info else None})
    _write(output/'split-decisions.json',dispositions)
    _write(output/'unresolved.json',{'components':unresolved,'corrected_origin_witnesses':witnesses,'blockers':blockers})
    _write(output/'summary.json',summary);_write(output/'gate.json',summary)
    verify_pins(pins,root)
    _write(output/'manifest.json',{'edition':'balanced-source-split-v1','gate':gate,'execution_id':execution_id,
        'inputs':pins,'code_sha256':sha(__file__),
        'code_dependencies':{str(p):sha(root/p) for p in [
            Path('tools/data/build_balanced_source_split.py'),
            Path('tools/data/audit_corrected_source_relations.py'),
            Path('tools/data/improve_synthetic_pilot.py'),
            Path('tools/data/synthetic_500.py')]},
        'outputs':{p.name:sha(p) for p in sorted(output.iterdir()) if p.is_file()}})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--harness-execution-id',required=True);args=parser.parse_args()
    print(json.dumps(run(args.output,args.harness_execution_id),ensure_ascii=True))
