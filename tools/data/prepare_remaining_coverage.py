"""Prepare untouched corrected train sources without changing pinned wave-v1 code.

No API calls or source admission. Used sources may have other distinct facts;
absence of a legacy hint is not evidence that their remaining facts are covered.
"""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data import prepare_corrected_coverage_wave as old
from tools.data.run_corrected_coverage_qualification import (
    verify_activation,verify_state,assemble,
)
from tools.data.improve_synthetic_pilot import family
from tools.data.repair_reranker_dataset import TOKENIZER,runtime_text_function

ROOT=Path('reports/reranker-expansion-20261028/qualification-v1')
OUT=ROOT/'remaining-sources-v2'


def verify_prior_qualification_readonly(root):
    """Verify raw/export provenance without rewriting a frozen parent manifest."""
    root=Path(root)
    verify_activation(root)
    jobs=old.read(root/'qualification-jobs.json')
    state=old.read(root/'qualification-state.json')
    verify_state(root,jobs,state,True)
    atoms,dispositions=assemble(jobs,state)
    if (old.lines(root/'atoms.jsonl')!=atoms
        or old.read(root/'atom-source-dispositions.json')!=dispositions):
        raise ValueError('prior_qualification_export_not_from_raw')
    recorded=old.read(root/'qualification-raw-integrity.json')
    if (recorded.get('gate')!='PASS_RAW_FRESH_QUALIFICATION_INTEGRITY'
        or recorded.get('state_sha256')!=old.sha(root/'qualification-state.json')
        or recorded.get('jobs_sha256')!=old.sha(root/'qualification-jobs.json')
        or recorded.get('export_sha256')!=old.sha(root/'atoms.jsonl')):
        raise ValueError('prior_qualification_raw_integrity_changed')
    manifest=old.read(root/'qualification-manifest.json')
    for name,digest in manifest['artifacts'].items():
        if old.sha(root/name)!=digest:
            raise ValueError('prior_qualification_artifact_changed:'+name)
    return recorded


def select_remaining(packets,reviewed,baseline,family_fn=family):
    su=Counter(p['positive_chunk_id'] for p in baseline)
    fu=Counter(family_fn(p['positive_chunk_id']) for p in baseline)
    keep=[];excluded=[]
    for packet in packets:
        sid=packet['id'];sf=packet['source_family'];reason=None
        if sid in reviewed:reason='already_fresh_qualified_source'
        elif su[sid]>=3:reason='source_cap'
        elif fu[sf]>=8:reason='canonical_family_cap'
        if reason:
            excluded.append({'source_id':sid,'reason':reason});continue
        keep.append({**packet,'source_cap_headroom':3-su[sid],
            'family_cap_headroom':8-fu[sf],
            'qualification_scope':'remaining_train_source_fresh_extract_no_legacy_flag'})
    return keep,excluded


def prepare(out=OUT):
    out=Path(out)
    if out.exists():raise FileExistsError('Immutable remaining-source edition already exists')
    # Rebuild labels from worker raw instead of trusting PASS/qualified flags.
    qualification=verify_prior_qualification_readonly(ROOT)
    if qualification['gate']!='PASS_RAW_FRESH_QUALIFICATION_INTEGRITY':raise ValueError('prior_qualification_raw_gate')
    prepared=old.read(ROOT/'manifest.json')
    relation=old.CORRECTION/'relations-v2'
    rm=old.read(relation/'manifest.json')
    for field in ('inputs','code'):
        for p,h in rm[field].items():
            if old.sha(p)!=h:raise ValueError('relation_input_changed:'+p)
    for name,h in rm['outputs'].items():
        if old.sha(relation/name)!=h:raise ValueError('relation_output_changed:'+name)
    for r in rm['gold_inputs']:
        if old.sha(r['path'])!=r['sha256']:raise ValueError('gold_input_changed:'+r['path'])
    source_summary=old.read(ROOT/'summary.json')
    baseline_path=Path(source_summary['baseline']['path'])
    baseline_info=old.verify_baseline(baseline_path,False)
    baseline=old.lines(baseline_path)
    candidate=old.CORRECTION/'candidate-v5'
    for name,h in old.read(candidate/'manifest.json')['outputs'].items():
        if old.sha(candidate/name)!=h:raise ValueError('candidate_output_changed:'+name)
    corpus=old.lines(candidate/'source-corpus.candidate.jsonl')
    decisions=old.read(relation/'chunk-decisions.json')
    reviewed={p['id'] for p in old.read(ROOT/'qualification-jobs.json')}
    attempted=old.read(ROOT/'prior-attempted-queries.json')
    atoms=old.lines(ROOT/'atoms.jsonl')
    fresh_atoms=[a for a in atoms if a.get('qualified') is True and a.get('coverage')=='new']
    # These records are explicit fact-reference neighbors, not invented user Gold.
    atom_neighbors=[{'id':'prior_atom:'+a['atom_id'],'query':a['intent'],
                     'required_facts':[{'fact':a['fact'],'quote':a['quote']}],
                     'source_group':a['source_group'],'neighbor_kind':'freshly_qualified_atom_not_user_question'}
                    for a in fresh_atoms]
    # Obtain all eligible sources from the pinned packet builder using an empty
    # usage list, then restore the REAL baseline caps below. This deliberately
    # bypasses its old used-source-without-legacy-hint omission, not source gates.
    packets,inventory,_=old.build_packets(corpus,decisions,[],attempted+atom_neighbors,[],
        Tokenizer.from_file(str(TOKENIZER)),runtime_text_function())
    selected,dispositions=select_remaining(packets,reviewed,baseline)
    selected_ids={p['id'] for p in selected};su=Counter(p['positive_chunk_id'] for p in baseline)
    fu=Counter(family(p['positive_chunk_id']) for p in baseline)
    corpus_sha=old.sha(candidate/'source-corpus.candidate.jsonl')
    for p in selected:
        p['source_revision_sha256']=corpus_sha
        p['legacy_atom_hints']=[]
        p['reference_neighbor_policy']='prior465attempted_questions_plus_prior_qualified_new_atoms_as_fact_neighbors'
        p['prior_atom_neighbor_note']='IDs beginning prior_atom: are previously qualified fact/intent references, not user questions, Gold, or accepted training samples. Avoid extracting the same fact/intent again.'
        for neighbor in p['existing_questions']:
            if neighbor['id'].startswith('prior_atom:'):
                neighbor['neighbor_kind']='prior_qualified_atom_reference_not_user_question'
                neighbor['prior_attempted_revision']=False
    inventory=[{**r,'source_uses':su[r['source_id']],'source_used':bool(su[r['source_id']]),
        'source_cap_headroom':3-su[r['source_id']], 'family_cap_headroom':8-fu[r['source_family']],
        'source_revision':corpus_sha} for r in inventory if r['source_id'] in selected_ids]
    remaining_before_caps=len(packets)-len(reviewed)
    summary={'gate':'PREPARED_FRESH_QUALIFICATION_ONLY','baseline':baseline_info,
        'baseline_queries':len(baseline),'target':550,'remaining_minimum':550-len(baseline),
        'qualification_jobs':len(selected),'eligible_pool_sources':len(packets),
        'prior_qualified_source_count':len(reviewed),'remaining_sources_before_caps':remaining_before_caps,
        'remaining_excluded_by_actual_caps':remaining_before_caps-len(selected),
        'sources_previously_used_in_baseline':sum(bool(su[p['id']]) for p in selected),
        'prior_fresh_new_atoms_as_neighbors':len(fresh_atoms),'prior_attempted_queries':len(attempted),
        'qualified_atoms':0,'api_requests':0,'train_admitted':0,'generation_allowed':False,
        'execution_allowed':True,'source_cap':3,'family_cap':8,
        'limits':['No existing qualified/coverage flag admitted for these sources.',
                  'A previously used source may contain a distinct untested fact; fresh extraction/review must prove it.',
                  'This expands source qualification coverage, not proven accepted question capacity.',
                  'All source/split/Gold exclusions remain from relations-v2; no new source family allocated.']}
    out.mkdir(parents=True)
    old.jsonl(out/'source-inventory.jsonl',inventory)
    old.write(out/'qualification-jobs.json',selected)
    old.write(out/'prior-attempted-queries.json',attempted)
    old.write(out/'prior-qualified-atom-neighbors.json',atom_neighbors)
    old.write(out/'source-dispositions.json',dispositions)
    old.write(out/'qualification-prompts.json',{'extract':old.EXTRACT,'judge':old.JUDGE})
    old.write(out/'invalid-legacy-hints.json',[])
    old.write(out/'budget-proposal.json',{'gate':'PROPOSED_ONLY_NO_NEW_BUDGET',
        'shared_budget_root':str(ROOT),'qualification_sources':len(selected),
        'requests_first_attempt_upper':(len(selected)+2)//3+(len(selected)+1)//2,
        'requests_two_attempts_upper':2*((len(selected)+2)//3+(len(selected)+1)//2),
        'limits':'Activation must share existing1600request/20Mreportedtoken budget; no API was called here.'})
    old.write(out/'summary.json',summary)
    paths=[baseline_path,ROOT/'manifest.json',ROOT/'qualification-jobs.json',ROOT/'qualification-manifest.json',
           ROOT/'qualification-raw-integrity.json',ROOT/'qualification-state.json',ROOT/'atoms.jsonl',
           ROOT/'prior-attempted-queries.json',relation/'manifest.json',relation/'chunk-decisions.json',
           candidate/'manifest.json',candidate/'source-corpus.candidate.jsonl',TOKENIZER]
    code=[Path(__file__),Path(old.__file__),Path('tools/data/run_corrected_coverage_qualification.py'),
          Path('tools/data/repair_reranker_dataset.py'),Path('traffic_rag/runtime/onnx_reranker.py')]
    old.write(out/'manifest.json',{'gate':summary['gate'],'planning_only':False,
        'inputs':{str(p):old.sha(p) for p in paths},'code':{str(p):old.sha(p) for p in code},
        'gold_inputs':rm['gold_inputs'],'outputs':{p.name:old.sha(p) for p in out.iterdir() if p.is_file()},
        'api_requests':0,'train_admitted':0})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=OUT)
    print(__import__('json').dumps(prepare(parser.parse_args().out),ensure_ascii=False))
