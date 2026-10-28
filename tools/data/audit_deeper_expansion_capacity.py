"""Raw-backed three-revision capacity audit; writes only a new output edition."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from pathlib import Path

from tools.data import audit_final_expansion_capacity as prior
from tools.data import run_corrected_coverage_qualification as worker
from tools.data import run_deeper_coverage as deeper
from tools.data.prepare_corrected_coverage_wave import EXTRACT, JUDGE

DEEP = prior.ROOT/'deeper-sources-v5'
OUT = prior.ROOT/'final-capacity-v2'


@contextmanager
def qualification_version(root, deep=False):
    """Restore even on failed raw verification; never leave old readers patched."""
    names=('EXTRACT','JUDGE','valid_extraction','valid_judgment')
    saved={n:getattr(worker,n) for n in names}; saved_prior=deeper.PRIOR
    try:
        worker.EXTRACT=EXTRACT;worker.JUDGE=JUDGE
        worker.valid_extraction=deeper.ORIGINAL_EXTRACTION
        worker.valid_judgment=deeper.ORIGINAL_JUDGMENT
        if deep:deeper.configure(root)
        yield
    finally:
        for n,v in saved.items():setattr(worker,n,v)
        deeper.PRIOR=saved_prior


def read_revision(root, deep=False, require_manifest=False):
    with qualification_version(root,deep):
        return prior.read_fresh_verified(root,require_manifest)


def run(out=OUT):
    out=Path(out)
    if out.exists():raise FileExistsError('Immutable capacity edition already exists')
    # Snapshot only immutable dependencies and raw, never dynamic usage ledgers.
    roots=(prior.ROOT,prior.SECOND,DEEP)
    stage=prior.ROOT/'generation-stage'
    relation=Path('reports/reranker-source-correction-20261027/relations-v2/chunk-decisions.json')
    paths=[prior.BASELINE,stage/'slots-all.json',stage/'prepared-manifest.json',
           stage/'pilot-codex-review.json',stage/'pilot-codex-detailed-review.json',
           prior.BASE/'frozen-draft.jsonl',prior.OLD/'positives-new.jsonl',
           relation]
    for root in roots:
        paths.extend(root/n for n in ('manifest.json','qualification-activation.json',
            'qualification-state.json','qualification-jobs.json','atoms.jsonl',
            'atom-source-dispositions.json','source-inventory.jsonl'))
        paths.extend(p for p in (root/'raw').glob('*') if p.is_file())
    paths.append(prior.ROOT/'qualification-manifest.json')
    before={str(p):prior.sha(p) for p in paths}
    batches=[read_revision(root,i==2,i==0) for i,root in enumerate(roots)]
    baseline_info=prior.verify_baseline(prior.BASELINE,False)
    baseline=prior.lines(prior.BASELINE)
    inventories=[{r['source_id']:r for r in prior.lines(root/'source-inventory.jsonl')} for root in roots]
    eligible={d['chunk_id'] for d in prior.read(relation) if d.get('eligible_for_rejudge_only') is True}
    atoms=[];provenance=[]
    for root,(jobs,aa,ds),inventory in zip(roots,batches,inventories):
        if not set(inventory).issubset(eligible):raise ValueError('inventory_outside_train_pool')
        for a in aa:
            s=inventory.get(a['source_id'])
            if (not s or s.get('split')!='train' or s.get('status')!='structural_pending_semantic'
                or a['source_group']!=s['source_group'] or a['quote'] not in s['runtime_passage']):
                raise ValueError('atom_source_or_quote_changed:'+a['atom_id'])
            provenance.append({**a,'qualification_root':str(root),
                'qualification_state_sha256':before[str(root/'qualification-state.json')]})
        atoms.extend(aa)
    slots=prior.read(stage/'slots-all.json');byid={s['slot_id']:s for s in slots}
    prepared=prior.read(stage/'prepared-manifest.json')
    slotpath=stage/'slots-all.json'
    if prepared['inputs'].get(str(slotpath))!=prior.sha(slotpath):raise ValueError('priority_slots_changed')
    manual=prior.read(stage/'pilot-codex-review.json')
    if manual.get('detailed_review_sha256')!=prior.sha(stage/'pilot-codex-detailed-review.json'):
        raise ValueError('pilot_detail_changed')
    if {d['id'] for d in manual['decisions']}!={s['slot_id'] for s in slots[:20]}:
        raise ValueError('pilot_scope_changed')
    for d in manual['decisions']:
        if type(d.get('accepted')) is not bool or d['slot_sha256']!=prior.digest(byid[d['id']]):
            raise ValueError('pilot_slot_changed')
    veto={d['id'] for d in manual['decisions'] if not d['accepted']}
    attempted=prior.lines(prior.BASE/'frozen-draft.jsonl')+prior.lines(prior.OLD/'positives-new.jsonl')
    admissible,rejected=prior.prepare_atoms(atoms,attempted,[])
    allocation=prior.allocate_union(admissible,baseline,slots,veto)
    # This upper bound deliberately omits exact dedup and source/family caps.
    facts={prior.normalize(f['fact']) for r in attempted for f in r['required_facts']}
    quotes={prior.normalize(f['quote']) for r in attempted for f in r['required_facts']}
    relaxed=[a for a in atoms if a.get('qualified') is True and a.get('coverage')=='new'
             and prior.normalize(a['fact']) not in facts and prior.normalize(a['quote']) not in quotes]
    upper=len(baseline)+len(relaxed)
    summary={'gate':'STOP_NOT_MET_CURRENT_POOL_CAPACITY' if upper<550 else 'REQUIRES_FURTHER_SEMANTIC_ALLOCATION',
        'baseline_queries':len(baseline),'target':550,'raw_atoms':len(atoms),
        'deeper_atoms':len(batches[2][1]),'prior_attempted_queries':len(attempted),
        'qualified_new_atoms':sum(a.get('qualified') is True and a.get('coverage')=='new' for a in atoms),
        'exact_unique_admissible_atoms':len(admissible),'priority_slots':len(slots),'pilot_veto':len(veto),
        'old_priority_nonveto_slots':len(allocation['priority_slot_ids']),
        'new_union_backlog':len(allocation['additional_backlog']),
        'protocol_fixed_backlog_candidate_upper':allocation['candidate_query_upper_bound'],
        'relaxed_one_intent_per_qualified_atom_upper':upper,
        'more_atoms_possible_sources':len({d['source_id'] for _,_,dd in batches for d in dd if d.get('more_atoms_possible') is True}),
        'deeper_more_atoms_possible_sources':sum(d.get('more_atoms_possible') is True for d in batches[2][2]),
        'source_cap':3,'family_cap':8,'api_calls':0,'train_admitted':0,
        'limits':['Finite bounded extraction, not corpus exhaustion; candidates are not accepted questions.',
                  'Exact normalized fact/quote dedup is not exhaustive semantic novelty review.',
                  'Generated questions still require scope, actual pair384, negative and independent evaluation gates.'],
        'next_locked_action':'No train/deploy; complete semantic generation gates or version further source/context/extraction work.'}
    if any(prior.sha(p)!=h for p,h in before.items()):raise ValueError('input_changed_during_readonly_audit')
    out.mkdir(parents=True)
    prior.jsonl(out/'union-atoms.jsonl',provenance)
    for n,data in [('allocation.json',allocation),('additional-backlog.json',allocation['additional_backlog']),
                   ('prior-dispositions.json',rejected),('summary.json',summary)]:prior.write(out/n,data)
    (out/'REPORT.md').write_text('Three-revision finite capacity audit\n\n'+__import__('json').dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    prior.write(out/'manifest.json',{'inputs':before,'baseline_freeze':baseline_info,
        'code':{str(Path(__file__)):prior.sha(__file__)},
        'outputs':{p.name:prior.sha(p) for p in out.iterdir() if p.is_file()},'api_calls':0,'train_admitted':0})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=OUT)
    print(__import__('json').dumps(run(parser.parse_args().out),ensure_ascii=False))
