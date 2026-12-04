"""Freeze a lineage-safe split; allocate only independently reviewed TRAIN units."""
import json
import shutil
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS
from tools.data.all33_freeze_split import freeze_split
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest,check_authoring_preflight


def main():
    base=ROOT/'reports/missing12-bounded-train-v1'
    lineage=ROOT/'reports/all33-baseline-lineage-v1/audit-v2'
    repaired=ROOT/'reports/all33-lineage-repaired-split-v2'
    atomic=ROOT/'reports/missing12-atomic-candidates-v1'
    prior=ROOT/'reports/train382-r26-source-relative-v1'
    for s in (base/'02-answer-units',base/'03-components',lineage,repaired,atomic,prior):
        if errors:=_verify_stage_manifest(s):raise ValueError(errors)
    closure=json.loads((base/'03-components/summary.json').read_text(encoding='utf-8'))
    audit=json.loads((repaired/'split-audit.json').read_text(encoding='utf-8'))
    ls=json.loads((lineage/'summary.json').read_text(encoding='utf-8'))
    lineage_ok=ls.get('baseline_model_origin_hash_verified') and ls.get('training_lineage_recovered') and audit.get('passed') and audit.get('baseline_lineage_overlap_after_repair')==[]
    decisions_path=ROOT/'reports/train332-freeze-v1/split-decisions.json'
    decisions=json.loads(decisions_path.read_text(encoding='utf-8-sig'))
    # Actual admitted DATA is now382. All its families are exposed to TRAIN,
    # regardless of a historical332 decision. Never reuse them as blind eval.
    decisions += [dict(canonical_family=q['canonical_family'],split='train') for q in load_jsonl(prior/'train.jsonl')]
    metadata=load_jsonl(lineage/'baseline-train-chunks.jsonl')+load_jsonl(lineage/'baseline-protected-chunk-metadata.jsonl')
    components=load_jsonl(base/'03-components/components.jsonl')
    split,exposed,sa=freeze_split(components,decisions,metadata,PROTECTED_INSTRUMENTS,
        closure.get('semantic_duplicate_closure_reviewed') is True,lineage_ok)
    if not sa['passed']:raise ValueError(sa)
    write_stage(base/'04-split',{'component-split.jsonl':split,'exposed-old-evaluation.jsonl':exposed,
        'split-audit.json':{**sa,'model_experiment_authorized':False,
                          'evaluation_policy':'New blind evaluation still required before model experiment; exposed old Gold is regression.'}},
        schema='missing12-baseline-lineage-frozen-split-v1',
        inputs=[base/'03-components/manifest.json',lineage/'manifest.json',repaired/'manifest.json',prior/'train.jsonl',decisions_path,Path(__file__)],passed=True)
    units={u['unit_id']:u for u in load_jsonl(base/'02-answer-units/answer-units.jsonl')}
    membership={m['unit_id']:m['component_id'] for m in load_jsonl(base/'03-components/unit-membership.jsonl')}
    by_split={s['component_id']:s for s in split};slots=[];blocked=[]
    for fact in load_jsonl(atomic/'atomic-candidates.jsonl'):
        u=units[fact['unit_id']];cid=membership[u['unit_id']];assigned=by_split[cid]
        if assigned['split']!='train' or u['disposition']!='eligible' or not u['semantic_reviewed']:
            blocked.append(dict(fact_id=fact['fact_id'],family=u['family'],split=assigned['split'],basis=assigned['basis']));continue
        slots.append(dict(slot_id='missing12-slot::'+u['unit_id'],fact_id=fact['fact_id'],unit_id=u['unit_id'],
            component_id=cid,instrument_id=u['instrument_id'],source_id=u['source_id'],source_sha256=u['source_sha256'],
            family=u['family'],split='train',status='authorized',authoring_authorized=True,train_admitted=False,
            allocation_basis='reviewed_eligible_fact_component_has_actual_prior_or_baseline_training_exposure',
            split_basis=assigned['basis'],topic=u['topic'],priority=u['priority']))
    targets=dict(passed=not blocked and len(slots)==50,authorized_train_slots=len(slots),reviewed_source_foci=50,
        denominator_kind='only50 source-relative reviewed claim foci; unreviewed units remain quarantined',
        quota_override_performed=False,protected_instruments=sorted(PROTECTED_INSTRUMENTS),
        semantic_exhaustiveness_claim=False,model_training_authorized=False)
    write_stage(base/'05-allocation',{'question-slots.jsonl':slots,'coverage-targets.json':targets,'blockers.jsonl':blocked},
        schema='missing12-review-and-lineage-derived-allocation-v1',
        inputs=[base/'02-answer-units/manifest.json',base/'03-components/manifest.json',base/'04-split/manifest.json',atomic/'manifest.json',Path(__file__)],passed=targets['passed'])
    preflight=check_authoring_preflight(reports_root=base,requested_count=50)
    print(json.dumps(preflight,ensure_ascii=True,indent=2))
    if not preflight['passed']:raise SystemExit(2)


if __name__=='__main__':main()
