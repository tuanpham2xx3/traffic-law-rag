"""Postgeneration gates for a NEW immutable corrected-source expansion wave.

No old rejudge input or label is overwritten. All requests share the expansion
qualification budget. Use this adapter for semantic run AND audit: baseline
questions are comparison-only neighbors, never new review targets.
"""
from __future__ import annotations
import argparse
from collections import Counter
import json,os,hashlib
from pathlib import Path
from types import SimpleNamespace
from sklearn.feature_extraction.text import TfidfVectorizer
from tools.data import run_corrected_coverage_generation as generation
from tools.data import coverage_scope_review as scope
from tools.data import coverage_negatives as negatives
from tools.data import review_source_revision_semantics as semantic
from tools.data import review_coverage_edition as protocol
from tools.data.run_source_revision_review import configure as configure_scope
from tools.data.prepare_source_revision_review import read,lines,jsonl,sha,CORRECTION
from tools.data.coverage_campaign import write,digest
from tools.data.revision_review_client import RevisionClient
from tools.data.freeze_source_revision_review import compose_draft
from tools.data.prepare_corrected_coverage_wave import verify_baseline
from tools.data.verify_reranker_negatives import accepts_negative


def check_generation_ready(state):
    if not state.get('records') or any(r.get('status') not in ('accepted_positive','quarantine') for r in state['records'].values()):
        raise ValueError('generation_incomplete')


def check_veto(positives,veto):return [p for p in positives if p['id'] not in veto]


def check_request_bound(usage,required):
    if type(required) is not int or required<0:raise ValueError('invalid_request_estimate')
    if usage['reserved_or_sent_requests']+required>usage['request_limit']:
        raise RuntimeError('STOP_EXPANSION_REQUEST_PREFLIGHT')


def assert_global_caps(rows):
    from tools.data.improve_synthetic_pilot import family
    sources=Counter(p['positive_chunk_id'] for p in rows)
    families=Counter(family(p['positive_chunk_id']) for p in rows)
    if max(sources.values(),default=0)>3 or max(families.values(),default=0)>8:
        raise ValueError('combined_source_or_family_cap')


def select_target_rows(baseline,additions,target=550):
    if len({p['id'] for p in baseline+additions})!=len(baseline+additions):raise ValueError('merge_duplicate_ids')
    if len(baseline)>target:raise ValueError('baseline_already_exceeds_target')
    ordered=sorted(additions,key=lambda p:p['id'])
    room=target-len(baseline)
    return baseline+ordered[:room],ordered[room:]


def verify_merged_pair(pair,positive):
    if (pair.get('query')!=positive['query'] or pair.get('fact_revision_sha256')!=digest(positive['required_facts'])
        or pair.get('required_facts')!=[f['fact'] for f in positive['required_facts']]):
        raise ValueError('merged_negative_fact_revision_mismatch')
    if (pair.get('verified_negative') is not True or type(pair.get('label')) is not int or pair['label']!=0
        or not accepts_negative(pair.get('verdict'))):raise ValueError('merged_pair_not_verified_none')


def build_expansion_neighbors(positives,baseline,gold,tokenizer):
    if {p['id'] for p in positives}&{p['id'] for p in baseline}:raise ValueError('new_baseline_id_collision')
    new=[protocol.query_row(p,'new',tokenizer) for p in positives]
    base=[protocol.query_row(p,'baseline',tokenizer) for p in baseline]
    gs=[protocol.query_row({**g,'id':str(i)+':'+g['id'],'original_id':g['id']},'gold',tokenizer) for i,g in enumerate(gold)]
    rows=new+base+gs
    if not rows:return {}
    vec=TfidfVectorizer(analyzer='char',ngram_range=(3,5))
    try:matrix=vec.fit_transform([r['query'] for r in rows])
    except ValueError:
        vec=TfidfVectorizer(analyzer='char',ngram_range=(1,2));matrix=vec.fit_transform([r['query'] for r in rows])
    jobs={}
    for left in new:
        scores=(vec.transform([left['query']])@matrix.T).toarray()[0]
        selected={i for i,r in enumerate(rows) if r['id']!=left['id'] and left['source_group'] and r['source_group']==left['source_group']}
        for kind in ('new','baseline','gold'):
            nearest=[i for i in sorted(range(len(rows)),key=lambda i:(-scores[i],rows[i]['id']))
                     if rows[i]['id']!=left['id'] and rows[i]['source_group']!=left['source_group'] and rows[i]['kind']==kind]
            selected.update(nearest[:2])
        for i in selected:
            a,b=sorted((left,rows[i]),key=lambda r:r['id'])
            j=protocol.job('dedup',{'left':a,'right':b});jobs[j['id']]=j
    return jobs


def verify_dependencies(root):
    root=Path(root);client=RevisionClient(root);client.check_gate()
    binding=read(root/'expansion-binding.json')
    for name,h in binding['inputs'].items():
        if sha(name)!=h:raise ValueError('expansion_input_changed:'+name)
    return client,binding


def prepare(root=generation.ROOT,out=None):
    root=Path(root);out=Path(out) if out else root/'gates-wave-v1'
    if out.exists():raise FileExistsError('Immutable expansion gates output already exists')
    # Reconstruct author/judge accepted outputs from raw first. The pilot must
    # have actual full Codex review on the identical positive/slot revision.
    generation.validate_raw(root)
    gen=root/'generation-stage';state=read(gen/'generation-state.json');check_generation_ready(state)
    allslots=read(gen/'slots-all.json');pilotids={s['slot_id'] for s in allslots[:20]}
    manual=read(gen/'pilot-codex-review.json')
    generation.require_pilot_review({k:v for k,v in state['records'].items() if k in pilotids},manual)
    veto={d['id'] for d in manual['decisions'] if d['accepted'] is False}
    positives=check_veto(lines(gen/'positives-new.jsonl'),veto)
    if not positives:raise ValueError('empty_generated_positive_set_after_veto')
    baseline=lines(generation.BASELINE)
    if len({p['id'] for p in positives+baseline})!=len(positives+baseline):raise ValueError('new_baseline_id_collision')
    counts=Counter(p['positive_chunk_id'] for p in positives+baseline)
    from tools.data.improve_synthetic_pilot import family
    families=Counter(family(p['positive_chunk_id']) for p in positives+baseline)
    if max(counts.values(),default=0)>3 or max(families.values(),default=0)>8:raise ValueError('combined_source_or_family_cap')
    out.mkdir(parents=True)
    jsonl(out/'positives-new.jsonl',positives)
    (out/'source-inventory.jsonl').write_bytes((gen/'source-inventory.jsonl').read_bytes())
    (out/'budget.json').write_bytes((root/'budget.json').read_bytes())
    write(out/'billing.json',{'root':str(root)})
    write(out/'review-contract.json',{'optional_prose_answer':True,'revision':'optional-prose-answer-facts-authoritative-v2'})
    paths=[gen/'prepared-manifest.json',gen/'generation-state.json',gen/'positives-new.jsonl',gen/'pilot-codex-review.json',
           gen/'generation-raw-integrity.json',generation.BASELINE,generation.BASELINE.parent/'manifest.json',
           Path(__file__),out/'positives-new.jsonl',out/'source-inventory.jsonl',out/'review-contract.json']
    gate=read(gen/'admission-gate.json');gate['inputs'].update({str(p):sha(p) for p in paths})
    write(out/'admission-gate.json',gate)
    write(out/'expansion-binding.json',{'baseline':str(generation.BASELINE),'inputs':{str(p):sha(p) for p in paths},
        'semantic_policy':'newtargets-vs-newpeers-baseline299-and-gold-all-samegroup-top2-each-kind-v1',
        'manual_veto_ids':sorted(veto),'train_admitted':0})
    minimum=(len(positives)+2)//3+(len(positives)*3+11)//12
    result={'gate':'PREPARED_EXPANSION_GATES_ONLY','new_queries':len(positives),'baseline_queries':len(baseline),
        'target550_remaining_before_gates':max(0,550-len(baseline)-len(positives)),
        'request_lower_bound_scope_initial_negative':minimum,'semantic_requests_not_yet_estimated':True,
        'train_admitted':0,'api_calls':0,'limitations':'New wave only. Baseline remains immutable; all final gate attrition must be counted before claiming550.'}
    write(out/'prepare-summary.json',result)
    check_request_bound(RevisionClient(out).usage(),minimum)
    return result


def run_scope(root):
    verify_dependencies(root);configure_scope(root)
    result=scope.run(root)
    errors,_=scope.verify_scope(root)
    if errors:raise ValueError('scope_raw_integrity:'+repr(errors))
    write(Path(root)/'scope-integrity.json',{'gate':'PASS_RAW_SCOPE_INTEGRITY','errors':[]})
    return result


def configure_negative(root):
    root=Path(root);client,_=verify_dependencies(root);configure_scope(root)
    errors,reviews=scope.verify_scope(root)
    if errors:raise ValueError('scope_raw_integrity:'+repr(errors))
    positives=[p for p in lines(root/'positives-new.jsonl') if reviews[p['id']]['admitted']]
    if not positives:raise ValueError('no_scope_supported_expansion_positives')
    stage=root/'negative-stage';stage.mkdir(exist_ok=True)
    for name,payload in [('positives-new.jsonl',''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in positives).encode()),
                         ('source-inventory.jsonl',(root/'source-inventory.jsonl').read_bytes())]:
        dest=stage/name
        if dest.exists() and dest.read_bytes()!=payload:raise ValueError('negative_stage_input_changed:'+name)
        dest.write_bytes(payload)
    def request(prompt,kind,attempt=0):
        result,prov=client.request(prompt,kind,attempt)
        return result,{**prov,'raw':os.path.relpath(root/prov['raw'],stage).replace('\\','/')}
    negatives.ROOT=stage;negatives.CORPUS=generation.CORPUS
    negatives.campaign=SimpleNamespace(ROOT=stage,digest=digest,write=write,request=request,usage=client.usage)
    return client


def run_negative(root):
    configure_negative(root)
    result=negatives.run()
    semantic.verify_negative_stage(root)
    return result


def configure_semantic(root):
    root=Path(root);_,binding=verify_dependencies(root)
    baseline=lines(binding['baseline'])
    # This adapter is the pinned entry point for both prepare/run/audit, so
    # reconstruction uses the same expanded neighbor protocol every time.
    semantic.build_neighbor_jobs=lambda ps,gold,tok:build_expansion_neighbors(ps,baseline,gold,tok)
    semantic.POLICY='corrected-expansion-newtargets-vs-baseline-peers-gold-v1'


def run_semantic(root):
    configure_semantic(root)
    # Prepare derives actual finite jobs without API. Allow retries and the
    # full already-mined hard set/exemptions before starting expensive R3.
    positives,candidates,jobs,_,_,estimate=semantic.prepare(root)
    dedup=sum(j['kind']=='dedup' for j in jobs.values())
    upper=2*((dedup+5)//6+(len(candidates)+11)//12+(len(positives)+5)//6)
    client=RevisionClient(root)
    write(Path(root)/'semantic-request-preflight.json',{'first_attempt_initial':estimate['first_attempt_requests_initial'],
        'max_two_attempts_finite_pool_upper':upper,'usage_before':client.usage(),
        'limits':'Conservative request bound, not actual provider token/cost forecast. No extra source mining admitted.'})
    check_request_bound(client.usage(),upper)
    return semantic.run(root)


def audit(root):
    root=Path(root);verify_dependencies(root);configure_scope(root)
    errors,_=scope.verify_scope(root)
    if errors:raise ValueError('scope_raw_integrity:'+repr(errors))
    neg=semantic.verify_negative_stage(root)
    configure_semantic(root);sem=semantic.audit(root)
    result={'gate':'PASS_RAW_EXPANSION_GATES' if sem['gate']=='PASS_RAW_SEMANTIC_INTEGRITY' else 'STOP_INCOMPLETE_EXPANSION_SEMANTICS',
        'negative':neg,'semantic':sem,'train_admitted':0,'train_ready':False}
    write(root/'expansion-gates-audit.json',result)
    return result


def freeze(root,out=None):
    root=Path(root);out=Path(out) if out else root/'merge-freeze-v1'
    if out.exists():raise FileExistsError('Immutable merged freeze output exists')
    if not out.resolve().is_relative_to(root.resolve()):raise ValueError('freeze_output_outside_wave')
    audit_result=audit(root)
    if audit_result['gate']!='PASS_RAW_EXPANSION_GATES':raise ValueError('expansion_raw_audit_not_pass')
    client,binding=verify_dependencies(root)
    baseline_path=Path(binding['baseline']);baseline_info=verify_baseline(baseline_path,False)
    base=lines(baseline_path);base_neg=lines(baseline_path.parent/'frozen-negatives.jsonl')
    # Recheck the original actual pilot review, not only its stored veto list.
    gen=client.budget_root/'generation-stage'
    generation.validate_raw(client.budget_root)
    state=read(gen/'generation-state.json');slots=read(gen/'slots-all.json')
    pilotids={s['slot_id'] for s in slots[:20]};manual=read(gen/'pilot-codex-review.json')
    generation.require_pilot_review({k:v for k,v in state['records'].items() if k in pilotids},manual)
    veto={d['id'] for d in manual['decisions'] if d['accepted'] is False}
    if sorted(veto)!=binding['manual_veto_ids']:raise ValueError('pilot_veto_changed')
    configure_scope(root);scope_errors,scope_reviews=scope.verify_scope(root)
    if scope_errors:raise ValueError('scope_raw_integrity:'+repr(scope_errors))
    positives=lines(root/'positives-new.jsonl')
    if {p['id'] for p in positives}&veto:raise ValueError('manual_veto_entered_postgeneration_queue')
    sem=read(root/'semantic-stage/edition-semantic-review.json')
    new_neg=lines(root/'negative-stage/negative-new.jsonl')
    new_kept,new_ns,quarantine=compose_draft(positives,scope_reviews,sem['query_reviews'],new_neg)
    assert_global_caps(base+new_kept)
    selected,surplus=select_target_rows(base,new_kept)
    selected_ids={p['id'] for p in selected};surplus_ids={p['id'] for p in surplus}
    selected_ns=[n for n in base_neg+new_ns if n['query_id'] in selected_ids]
    surplus_ns=[n for n in new_ns if n['query_id'] in surplus_ids]
    if {n['query_id'] for n in selected_ns}-selected_ids:raise ValueError('negative_query_outside_merged_freeze')
    byid={p['id']:p for p in selected+surplus}
    seen=set();counts=Counter()
    for n in selected_ns+surplus_ns:
        p=byid[n['query_id']]
        verify_merged_pair(n,p)
        key=(n['query_id'],hashlib.sha256(n['candidate_passage_visible'].encode()).hexdigest())
        if key in seen:raise ValueError('merged_negative_visible_duplicate')
        seen.add(key);counts[n['query_id']]+=1
    if any(counts[p['id']]<2 for p in selected+surplus):raise ValueError('merged_minimum2_negatives_missing')
    gate='PASS_TARGET550_SILVER_DRAFT' if len(selected)==550 else 'DRAFT_NOT_TARGET550'
    usage=client.usage()
    result={'gate':gate,'baseline_queries':len(base),'new_queries_audited':len(new_kept),
        'selected_queries':len(selected),'selected_negatives':len(selected_ns),'remaining_target550':max(0,550-len(selected)),
        'surplus_queries':len(surplus),'new_quarantined':len(quarantine),'scope_new_queries':len(positives),
        'training_ready':False,'train_ready':False,'train_admitted':0,'evaluation_ready':False,'production_modified':False,
        'reviewer_type':'Gemini_Silver','Codex_full_review_claimed':False,
        'Codex_actual_pilot_review_ids':[d['id'] for d in manual['decisions']],
        'baseline_freeze':baseline_info,'usage':usage,
        'limits':['Source-relative Silver only, not expert certification/current-law validity.',
                  'Codex manually reviewed generation pilot only; all other Silver decisions are attributed to actual raw model reviewer.',
                  'Independent validation/test, same-protocol retrieval baseline and deployed query/passage capture remain required before training.',
                  'Surplus keeps qualified rows outside selected550; under-target does not fabricate or duplicate rows.'],
        'next':'If under target, prepare a separate bounded wave/replacement revision from remaining capacity; if550, lock data and move to independent evaluation before training.'}
    out.mkdir(parents=True)
    jsonl(out/'frozen-draft.jsonl',selected);jsonl(out/'frozen-negatives.jsonl',selected_ns)
    jsonl(out/'surplus-silver-pool.jsonl',surplus);jsonl(out/'surplus-negatives.jsonl',surplus_ns)
    write(out/'new-quarantine.json',quarantine);write(out/'summary.json',result)
    (out/'REPORT.md').write_text(f"# Corrected expansion merged Silver draft\n\nGate: **{gate}**. Selected{len(selected)} = baseline{len(base)} + new{len(selected)-len(base)}; negatives{len(selected_ns)}; surplus{len(surplus)}. Remainingtarget550:{max(0,550-len(selected))}.\n\nR1/R2/R3 rebuilt from raw, generation pilot veto retained, combined sourcecap3/familycap8 enforced. Reviewer labels are Gemini Silver; only actual generation pilot IDs were manually reviewed by Codex. No claim of full Codex review or current-law validity.\n\nNo training or deployment admitted. Independent evaluation/test and live reranker contract capture remain required.\n",encoding='utf-8')
    files={str(p.relative_to(client.budget_root)).replace('\\','/'):sha(p)
           for p in sorted(client.budget_root.rglob('*')) if p.is_file() and p!=out/'manifest.json'}
    baseline_manifest=read(baseline_path.parent/'manifest.json')
    external={**read(root/'admission-gate.json')['inputs'],**baseline_manifest.get('external_inputs',{})}
    old_billing=Path(baseline_manifest['billing_root'])
    external.update({str(old_billing/name):h for name,h in baseline_manifest['files_relative_to_billing_root'].items()})
    external.update({str(p):sha(p) for p in [Path(__file__),baseline_path,baseline_path.parent/'manifest.json']})
    external.update({str(p):sha(p) for p in [Path('tools/data/coverage_scope_review.py'),Path('tools/data/coverage_negatives.py'),
        Path('tools/data/review_source_revision_semantics.py'),Path('tools/data/review_coverage_edition.py'),
        Path('tools/data/revision_review_client.py'),Path('tools/data/freeze_source_revision_review.py')]})
    write(out/'manifest.json',{'gate':gate,'billing_root':str(client.budget_root),
        'files_relative_to_billing_root':files,'external_inputs':external,'train_admitted':0})
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['prepare','scope','negatives','semantic','audit','freeze','all'])
    parser.add_argument('--qualification-root',type=Path,default=generation.ROOT)
    parser.add_argument('--root',type=Path,default=generation.ROOT/'gates-wave-v1')
    args=parser.parse_args()
    if args.stage=='prepare':result=prepare(args.qualification_root,args.root)
    elif args.stage=='scope':result=run_scope(args.root)
    elif args.stage=='negatives':result=run_negative(args.root)
    elif args.stage=='semantic':result=run_semantic(args.root)
    elif args.stage=='audit':result=audit(args.root)
    elif args.stage=='freeze':result=freeze(args.root)
    else:
        run_scope(args.root);run_negative(args.root);run_semantic(args.root);result=audit(args.root)
    print(json.dumps(result,ensure_ascii=False))
