"""New, explicit remaining-fact revision; never rewrites prior qualifications."""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer

from tools.data import prepare_corrected_coverage_wave as old
from tools.data.prepare_remaining_coverage import verify_prior_qualification_readonly
from tools.data.audit_final_expansion_capacity import read_fresh_verified
from tools.data.improve_synthetic_pilot import family
from tools.data.repair_reranker_dataset import TOKENIZER,runtime_text_function

ROOT=Path('reports/reranker-expansion-20261028/qualification-v1')
SECOND=ROOT/'remaining-sources-v4'
OUT=ROOT/'deeper-sources-v5'
DEEP_EXTRACT=old.EXTRACT+'''DEEPER-FACT-EXTRACTION-v1: This is an explicitly versioned second extraction, not permission to reword earlier facts. Seek up to4 ADDITIONAL atomic facts/conditions/exceptions or independently requested outcomes not already represented by previously_extracted_facts_here, existing_questions or blocked_pilot_intents. These references include rejected/uncertain earlier attempts: they are exclusion/intention references, NEVER evidence of legal truth. You must never paraphrase an earlier requested fact to fill a slot. Existing facts may be incomplete/wrong; do not correct/re-author the same request as a new atom. If no distinct supported intent remains, return atoms=[] and explain. own visible_passage is the only answer evidence. Full/sibling context only detects omitted scope, categories and exceptions. Do not alter law numbers, subjects or amounts. more_atoms_possible describes further facts outside this bounded4 extraction only, not a promise of training capacity.\n'''
DEEP_JUDGE=old.JUDGE+'''DEEPER-FACT-EXTRACTION-v1 independent review: Each proposed additional fact must be supported by visible_passage alone, complete for its explicitly bounded intent and meaningfully different from previously_extracted_facts_here, existing_questions and blocked_pilot_intents. These references are not legal evidence. A rephrased condition, correction or narrower restatement of an already attempted requested fact is not a new intent. Mark covered/reject when repeated; uncertain when scope/novelty cannot be established. Never use sibling/full context to supply missing answer evidence. Retain source-relative scope; no present-law claim.\n'''


def select_deeper_sources(packets,dispositions,baseline,family_fn=family):
    more={d['source_id'] for d in dispositions if d.get('more_atoms_possible') is True}
    su=Counter(p['positive_chunk_id'] for p in baseline)
    fu=Counter(family_fn(p['positive_chunk_id']) for p in baseline)
    selected=[];why=[]
    for p in packets:
        sid=p['id'];f=p['source_family'];reason=None
        if sid not in more:reason='no_explicit_more_atoms_possible'
        elif su[sid]>=3:reason='source_cap'
        elif fu[f]>=8:reason='family_cap'
        if reason:why.append({'source_id':sid,'reason':reason});continue
        selected.append({**p,'source_cap_headroom':3-su[sid],'family_cap_headroom':8-fu[f]})
    return selected,why


def prepare(out=OUT):
    out=Path(out)
    if out.exists():raise FileExistsError('Immutable deeper-source revision already exists')
    _,atoms1,ds1=read_fresh_verified(ROOT,True)
    _,atoms2,ds2=read_fresh_verified(SECOND)
    atoms=atoms1+atoms2
    baseline_path=Path(old.read(ROOT/'summary.json')['baseline']['path'])
    baseline_info=old.verify_baseline(baseline_path,False);baseline=old.lines(baseline_path)
    relation=old.CORRECTION/'relations-v2';rm=old.read(relation/'manifest.json')
    for field in ('inputs','code'):
        for p,h in rm[field].items():
            if old.sha(p)!=h:raise ValueError('relation_input_changed:'+p)
    for n,h in rm['outputs'].items():
        if old.sha(relation/n)!=h:raise ValueError('relation_output_changed:'+n)
    for r in rm['gold_inputs']:
        if old.sha(r['path'])!=r['sha256']:raise ValueError('Gold_input_changed:'+r['path'])
    candidate=old.CORRECTION/'candidate-v5'
    for n,h in old.read(candidate/'manifest.json')['outputs'].items():
        if old.sha(candidate/n)!=h:raise ValueError('candidate_output_changed:'+n)
    corpus=old.lines(candidate/'source-corpus.candidate.jsonl')
    decisions=old.read(relation/'chunk-decisions.json')
    attempted=old.read(ROOT/'prior-attempted-queries.json')
    refs=[{'id':'prior_atom:'+a['atom_id'],'query':a['intent'],
           'required_facts':[{'fact':a['fact'],'quote':a['quote']}], 'source_group':a['source_group']}
          for a in atoms]
    packets,inventory,_=old.build_packets(corpus,decisions,[],attempted+refs,[],
        Tokenizer.from_file(str(TOKENIZER)),runtime_text_function())
    selected,why=select_deeper_sources(packets,ds1+ds2,baseline)
    if not selected:raise ValueError('No deeper-source headroom')
    stage=ROOT/'generation-stage'
    slots={s['slot_id']:s for s in old.read(stage/'slots-all.json')}
    manual=old.read(stage/'pilot-codex-review.json')
    detail=stage/'pilot-codex-detailed-review.json'
    if manual.get('detailed_review_sha256')!=old.sha(detail):raise ValueError('pilot_detail_changed')
    blocked=[{'id':d['id'],'facts':slots[d['id']]['facts'],'reason':d['reason']}
             for d in manual['decisions'] if d['accepted'] is False]
    source_hash=old.sha(candidate/'source-corpus.candidate.jsonl')
    for p in selected:
        p['source_revision_sha256']=source_hash;p['legacy_atom_hints']=[]
        p['qualification_scope']='explicit_remaining_fact_second_extraction_v1'
        p['previously_extracted_facts_here']=[{'atom_id':a['atom_id'],'fact':a['fact'],'quote':a['quote'],
            'intent':a['intent'],'reference_only_not_legal_evidence':True} for a in atoms if a['source_id']==p['id']]
        p['blocked_pilot_intents']=[b for b in blocked if slots[b['id']]['source_id']==p['id']]
        p['prior_atom_registry_sha256']=old.textsha(__import__('json').dumps(atoms,ensure_ascii=False,sort_keys=True))
        p['reference_neighbor_policy']='all465priorattempts_and375atomregistry; boundedtop12plusallsamegroup; ownsourceallfacts'
        p['reference_scope_limit']='Full registry is retained for exact downstream guard; only bounded lexical/samegroup neighbors are supplied in this packet, not exhaustive global semantic review.'
        for n in p['existing_questions']:
            if n['id'].startswith('prior_atom:'):
                n['neighbor_kind']='prior_extracted_fact_reference_not_user_question'
                n['prior_attempted_revision']=False
    selected_ids={p['id'] for p in selected}
    su=Counter(p['positive_chunk_id'] for p in baseline);fu=Counter(family(p['positive_chunk_id']) for p in baseline)
    inventory=[{**r,'source_uses':su[r['source_id']],'source_used':bool(su[r['source_id']]),
        'source_cap_headroom':3-su[r['source_id']],'family_cap_headroom':8-fu[r['source_family']],
        'source_revision':source_hash} for r in inventory if r['source_id'] in selected_ids]
    summary={'gate':'PREPARED_FRESH_QUALIFICATION_ONLY','baseline':baseline_info,'baseline_queries':len(baseline),
        'qualification_jobs':len(selected),'explicit_more_sources':sum(d.get('more_atoms_possible') is True for d in ds1+ds2),
        'previously_extracted_atoms':len(atoms),'prior_attempted_queries':len(attempted),'blocked_pilot_intents':len(blocked),
        'target':550,'remaining_minimum':550-len(baseline),'qualified_atoms':0,'api_requests':0,
        'source_cap':3,'family_cap':8,'generation_allowed':False,'execution_allowed':True,'train_admitted':0,
        'revision':'DEEPER-FACT-EXTRACTION-v1','limits':['Fresh second extraction capped4additional atoms/source; not authoring questions.',
        'All prior375atoms are exclusion references, not certified law or accepted data.',
        'Ownsource facts and boundedglobal/samegroupneighbors cannot prove exhaustive novelty; downstream raw/scope/dedup mandatory.',
        'No Gold/heldout/sourcegroup/cap relaxation. Activation must use shared parentbudget.']}
    out.mkdir(parents=True)
    old.write(out/'qualification-jobs.json',selected);old.jsonl(out/'source-inventory.jsonl',inventory)
    old.write(out/'prior-attempted-queries.json',attempted);old.write(out/'prior-extracted-atom-registry.json',atoms)
    old.write(out/'blocked-pilot-intents.json',blocked);old.write(out/'source-dispositions.json',why)
    old.write(out/'qualification-prompts.json',{'extract':DEEP_EXTRACT,'judge':DEEP_JUDGE})
    old.write(out/'invalid-legacy-hints.json',[]);old.write(out/'summary.json',summary)
    old.write(out/'budget-proposal.json',{'gate':'PROPOSED_SHARED_BUDGET_ONLY','shared_budget_root':str(ROOT),
        'requests_first_attempt_upper':(len(selected)+2)//3+(len(selected)+1)//2,
        'requests_max_two_attempts_upper':2*((len(selected)+2)//3+(len(selected)+1)//2),
        'workers_max':2,'limits':'No API activated by preparation; no budget reset or increase.'})
    paths=[baseline_path,ROOT/'qualification-manifest.json',ROOT/'qualification-state.json',ROOT/'atoms.jsonl',
        ROOT/'prior-attempted-queries.json',SECOND/'qualification-state.json',SECOND/'atoms.jsonl',
        SECOND/'qualification-jobs.json',SECOND/'manifest.json',relation/'manifest.json',relation/'chunk-decisions.json',
        candidate/'manifest.json',candidate/'source-corpus.candidate.jsonl',stage/'pilot-codex-review.json',detail,TOKENIZER]
    code=[Path(__file__),Path('tools/data/run_deeper_coverage.py'),Path(old.__file__),
        Path('tools/data/run_corrected_coverage_qualification.py'),Path('tools/data/audit_final_expansion_capacity.py'),
        Path('tools/data/repair_reranker_dataset.py'),Path('traffic_rag/runtime/onnx_reranker.py')]
    old.write(out/'manifest.json',{'gate':summary['gate'],'planning_only':False,'inputs':{str(p):old.sha(p) for p in paths},
        'code':{str(p):old.sha(p) for p in code},'gold_inputs':rm['gold_inputs'],
        'outputs':{p.name:old.sha(p) for p in out.iterdir() if p.is_file()},'api_requests':0,'train_admitted':0})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=OUT)
    print(__import__('json').dumps(prepare(parser.parse_args().out),ensure_ascii=False))
