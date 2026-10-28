"""Read-only qualified-atom union capacity; never writes pinned input stages."""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path

from tools.data.coverage_campaign import digest
from tools.data.improve_synthetic_pilot import family, normalize
from tools.data.prepare_corrected_coverage_wave import verify_baseline
from tools.data.prepare_remaining_coverage import verify_prior_qualification_readonly
from tools.data.prepare_source_revision_review import BASE, OLD, read, lines, jsonl, sha
from tools.data.run_corrected_coverage_qualification import verify_activation, verify_state, assemble
from tools.data.prepare_corrected_coverage_wave import write

ROOT=Path('reports/reranker-expansion-20261028/qualification-v1')
SECOND=ROOT/'remaining-sources-v4'
BASELINE=Path('reports/reranker-rejudge-20261027/scope-v2/freeze-v1/frozen-draft.jsonl')


def prepare_atoms(atoms,prior,priority_slots):
    """Reproduce the locked exact fact/quote guard, retaining every disposition."""
    facts={normalize(f['fact']) for r in prior for f in r.get('required_facts',[])}
    quotes={normalize(f['quote']) for r in prior for f in r.get('required_facts',[])}
    reserved_ids={a for s in priority_slots for a in s['atom_ids']}
    facts.update(normalize(f['fact']) for s in priority_slots for f in s['facts'])
    quotes.update(normalize(f['quote']) for s in priority_slots for f in s['facts'])
    seen_facts=set();seen_quotes=set();kept=[];rejected=[];ids=set()
    for a in atoms:
        aid=a['atom_id']
        if aid in ids:raise ValueError('duplicate_atom_id:'+aid)
        ids.add(aid);reason=None
        if a.get('qualified') is not True:reason='unqualified'
        elif a.get('coverage')!='new':reason='covered_or_uncertain'
        elif aid in reserved_ids:reason='existing_priority_slot_atom'
        elif normalize(a['fact']) in facts or normalize(a['quote']) in quotes:reason='prior_attempted_or_priority_fact_quote'
        elif normalize(a['fact']) in seen_facts or normalize(a['quote']) in seen_quotes:reason='duplicate_union_atom'
        if reason:rejected.append({'atom_id':aid,'source_id':a['source_id'],'reason':reason});continue
        seen_facts.add(normalize(a['fact']));seen_quotes.add(normalize(a['quote']));kept.append(a)
    return kept,rejected


def allocate_union(atoms,baseline,priority_slots,veto_ids):
    """Priority intents stay unchanged. Veto facts are never recycled."""
    su=Counter(r['positive_chunk_id'] for r in baseline)
    fu=Counter(family(r['positive_chunk_id']) for r in baseline)
    priority=[]
    for s in priority_slots:
        if s['slot_id'] in veto_ids:continue
        sid=s['source_id'];f=family(sid)
        if su[sid]>=3 or fu[f]>=8:raise ValueError('priority_slot_cap_violation:'+s['slot_id'])
        su[sid]+=1;fu[f]+=1;priority.append(s['slot_id'])
    eligible,why=prepare_atoms(atoms,baseline,priority_slots)
    backlog=[]
    for a in eligible:
        sid=a['source_id'];f=family(sid)
        if su[sid]>=3:reason='source_cap'
        elif fu[f]>=8:reason='family_cap'
        else:
            su[sid]+=1;fu[f]+=1;backlog.append(a);continue
        why.append({'atom_id':a['atom_id'],'source_id':sid,'reason':reason})
    return {'priority_slot_ids':priority,'veto_slot_ids':sorted(veto_ids),'additional_backlog':backlog,
            'candidate_query_upper_bound':len(baseline)+len(priority)+len(backlog),
            'dispositions':why,'source_counts':dict(su),'family_counts':dict(fu)}


def read_fresh_verified(root,require_manifest=False):
    root=Path(root)
    if require_manifest:verify_prior_qualification_readonly(root)
    else:verify_activation(root)
    jobs=read(root/'qualification-jobs.json');state=read(root/'qualification-state.json')
    verify_state(root,jobs,state,True)
    atoms,dispositions=assemble(jobs,state)
    if lines(root/'atoms.jsonl')!=atoms or read(root/'atom-source-dispositions.json')!=dispositions:
        raise ValueError('fresh_export_not_derived_from_raw:'+str(root))
    return jobs,atoms,dispositions


def run(out=ROOT/'final-capacity-v1'):
    out=Path(out)
    if out.exists():raise FileExistsError('Immutable capacity edition already exists')
    baseline_info=verify_baseline(BASELINE,False);baseline=lines(BASELINE)
    jobs1,atoms1,ds1=read_fresh_verified(ROOT,True)
    jobs2,atoms2,ds2=read_fresh_verified(SECOND)
    if {p['id'] for p in jobs1}&{p['id'] for p in jobs2}:raise ValueError('source_review_overlap')
    inventory=lines(ROOT/'source-inventory.jsonl')+lines(SECOND/'source-inventory.jsonl')
    byid={r['source_id']:r for r in inventory}
    if len(byid)!=len(inventory):raise ValueError('source_inventory_overlap')
    pool_decisions=read(Path('reports/reranker-source-correction-20261027/relations-v2/chunk-decisions.json'))
    eligible_pool={r['chunk_id'] for r in pool_decisions if r['eligible_for_rejudge_only'] is True}
    if not set(byid).issubset(eligible_pool):raise ValueError('inventory_outside_relation_eligible_pool')
    raw_atoms=atoms1+atoms2
    for a in raw_atoms:
        s=byid.get(a['source_id'])
        if not s or s.get('status')!='structural_pending_semantic' or s.get('split')!='train':
            raise ValueError('atom_outside_frozen_train_pool:'+a['atom_id'])
        if a['source_group']!=s['source_group'] or a['quote'] not in s['runtime_passage']:
            raise ValueError('atom_source_quote_changed:'+a['atom_id'])
    stage=ROOT/'generation-stage'
    slots=read(stage/'slots-all.json')
    manual=read(stage/'pilot-codex-review.json')
    detail=stage/'pilot-codex-detailed-review.json'
    if manual.get('detailed_review_sha256')!=sha(detail):raise ValueError('pilot_manual_detail_changed')
    first20={s['slot_id']:s for s in slots[:20]}
    if {d['id'] for d in manual['decisions']}!=set(first20):raise ValueError('pilot_review_scope_changed')
    for d in manual['decisions']:
        if type(d.get('accepted')) is not bool or d['slot_sha256']!=digest(first20[d['id']]):
            raise ValueError('pilot_manual_slot_changed')
    veto={d['id'] for d in manual['decisions'] if not d['accepted']}
    prior=lines(BASE/'frozen-draft.jsonl')+lines(OLD/'positives-new.jsonl')
    # Do not let the new union bring back a prior-attempted exact fact/quote.
    admissible,prior_dispositions=prepare_atoms(raw_atoms,prior,[])
    allocation=allocate_union(admissible,baseline,slots,veto)
    # A relaxed bound omits dedup, source/family caps and multi-intent pairing.
    # If even that count is below550 the finite extracted atom set cannot fill
    # the target under the one-distinct-atom/intent contract. It says nothing
    # about all facts in the corpus, because extraction is capped at4/source.
    prior_facts={normalize(f['fact']) for p in prior for f in p['required_facts']}
    prior_quotes={normalize(f['quote']) for p in prior for f in p['required_facts']}
    relaxed=[a for a in raw_atoms if a.get('qualified') is True and a.get('coverage')=='new'
             and normalize(a['fact']) not in prior_facts and normalize(a['quote']) not in prior_quotes]
    relaxed_upper=len(baseline)+len(relaxed)
    pending_old=set(allocation['priority_slot_ids'])-set(first20)
    summary={'gate':'STOP_NOT_MET_CURRENT_POOL_CAPACITY' if relaxed_upper<550 else 'REQUIRES_FURTHER_SEMANTIC_ALLOCATION',
        'baseline_queries':len(baseline),'target':550,'target_gap':550-len(baseline),
        'reviewed_sources_first':len(jobs1),'reviewed_sources_second':len(jobs2),
        'reviewed_sources_total':len(jobs1)+len(jobs2),'eligible_pool':len(eligible_pool),
        'unreviewed_at_current_cap':len(eligible_pool)-len(jobs1)-len(jobs2),
        'raw_atoms':len(raw_atoms),'qualified_new_atoms':sum(a['qualified'] and a['coverage']=='new' for a in raw_atoms),
        'relaxed_one_intent_per_qualified_atom_upper':relaxed_upper,
        'protocol_fixed_backlog_candidate_upper':allocation['candidate_query_upper_bound'],
        'new_union_backlog':len(allocation['additional_backlog']),
        'old_priority_nonveto_slots':len(allocation['priority_slot_ids']),'old_unattempted_nonveto_slots':len(pending_old),
        'pilot_manual_pass':sum(d['accepted'] for d in manual['decisions']),'pilot_veto':len(veto),
        'prior_fact_quote_dispositions':dict(Counter(d['reason'] for d in prior_dispositions)),
        'source_cap':3,'family_cap':8,'extraction_atom_limit_per_source':4,
        'more_atoms_possible_sources':sum(d.get('more_atoms_possible') is True for d in ds1+ds2),
        'train_admitted':0,'api_calls':0,'old_manifests_modified':False,
        'limits':['Finite extraction capped4 atoms/source; not proof that law/corpus knowledge is exhausted.',
                  'Protocol-fixed backlog bound depends on locked dedup/priority intent choices; relaxed count omits caps/dedup.',
                  'Old priority slots include unattempted candidates, not accepted questions; new backlog needs generation and all gates.',
                  'All labels are Silver; no current-law, independent evaluation or training-readiness certification.'],
        'next_locked_action':'Do not inflate count. If target fails, version the source/context/split expansion or further atom extraction explicitly; keep Gold/heldout excluded and rejudge every new runtime contract.'}
    provenance=[]
    for qroot,aa in [(ROOT,atoms1),(SECOND,atoms2)]:
        provenance.extend({**a,'qualification_root':str(qroot),'qualification_state_sha256':sha(qroot/'qualification-state.json')} for a in aa)
    inputs=[BASELINE,ROOT/'qualification-manifest.json',ROOT/'qualification-state.json',ROOT/'atoms.jsonl',
        ROOT/'source-inventory.jsonl',SECOND/'source-inventory.jsonl',SECOND/'manifest.json',SECOND/'qualification-state.json',SECOND/'atoms.jsonl',
        Path('reports/reranker-source-correction-20261027/relations-v2/chunk-decisions.json'),
        SECOND/'qualification-jobs.json',SECOND/'qualification-activation.json',stage/'slots-all.json',
        stage/'pilot-codex-review.json',detail,BASE/'frozen-draft.jsonl',OLD/'positives-new.jsonl']
    for qr in (ROOT,SECOND):inputs.extend(p for p in (qr/'raw').glob('*') if p.is_file())
    before={str(p):sha(p) for p in inputs}
    out.mkdir(parents=True)
    jsonl(out/'union-atoms.jsonl',provenance);write(out/'additional-backlog.json',allocation['additional_backlog'])
    write(out/'allocation.json',allocation);write(out/'prior-dispositions.json',prior_dispositions);write(out/'summary.json',summary)
    report=(f"# Final finite-pool capacity audit\n\nGate: **{summary['gate']}**.\n\n"
        f"Baseline remains {len(baseline)} frozen Silver queries. Reviewed {len(jobs1)+len(jobs2)}/{len(eligible_pool)} eligible sources; "
        f"{summary['unreviewed_at_current_cap']} sources remain blocked by current caps. "
        f"Fresh raw review yielded {len(raw_atoms)} atoms, of which {summary['qualified_new_atoms']} are qualified new.\n\n"
        f"Even ignoring exact-content dedup and source/family caps, one new distinct intent per qualified atom gives "
        f"a relaxed upper bound of {relaxed_upper}, below550. The locked priority/dedup/cap protocol offers "
        f"{allocation['candidate_query_upper_bound']} candidate positions: {len(baseline)} baseline + "
        f"{len(allocation['priority_slot_ids'])} prior non-veto candidate slots + {len(allocation['additional_backlog'])} further atom positions. "
        "These are candidates, not accepted queries. Pilot16 source-review passes still require negative and semantic gates; 4veto facts are never recycled.\n\n"
        f"This is a finite extraction audit capped4 atoms/source; {summary['more_atoms_possible_sources']} sources explicitly say more atoms may exist. "
        "It does not prove the legal corpus lacks further knowledge. Next requires an explicit further-extraction or source/context/split revision, "
        "preserving Gold/heldout exclusions and rejudging the new runtime contract. No API call, source admission, training or deployment occurred here.\n")
    (out/'REPORT.md').write_text(report,encoding='utf-8')
    if any(sha(p)!=h for p,h in before.items()):raise ValueError('completed_input_changed_during_readonly_audit')
    write(out/'manifest.json',{'inputs':before,'baseline_freeze':baseline_info,'code':{str(Path(__file__)):sha(__file__)},
          'outputs':{p.name:sha(p) for p in out.iterdir() if p.is_file()},'api_calls':0,'train_admitted':0})
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=ROOT/'final-capacity-v1')
    print(__import__('json').dumps(run(parser.parse_args().out),ensure_ascii=False))
