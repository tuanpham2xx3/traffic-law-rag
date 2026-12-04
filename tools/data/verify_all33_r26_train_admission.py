"""Read-only verification of the admitted R26 source-relative dataset."""
from __future__ import annotations
import json
from tools.data.admit_all33_r26_next50 import verify,OUT,PRIOR
from tools.data.all33_answer_units import load_jsonl
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def main():
    _,_,errors,_=verify()
    errors.extend(_verify_stage_manifest(OUT))
    combined=load_jsonl(OUT/'train.jsonl');pairs=load_jsonl(OUT/'training-pairs.jsonl')
    new=load_jsonl(OUT/'new-train.jsonl');old=load_jsonl(PRIOR/'train.jsonl');oldpairs=load_jsonl(PRIOR/'training-pairs.jsonl')
    if len(new)!=50 or any(q.get('train_admitted') is not True for q in new):errors.append('new50_not_admitted')
    if len(combined)!=382 or len({q['id'] for q in combined})!=382:errors.append('combined_query_count_or_identity')
    if len(pairs)!=1191:errors.append('combined_pair_count')
    if combined[:332]!=old or pairs[:1041]!=oldpairs:errors.append('prior_train_changed')
    if sum(p['label']==1.0 for p in pairs[1041:])!=50 or sum(p['label']==0.0 for p in pairs[1041:])!=100:
        errors.append('new_pair_labels')
    report={'gate':'PASS_SOURCE_RELATIVE_TRAIN_DATA_ADMISSION' if not errors else 'HOLD_ADMISSION_VERIFICATION_FAILED',
            'new_train_queries':50,'combined_queries':len(combined),'combined_pairs':len(pairs),
            'prior332_preserved':combined[:332]==old,'prior1041_pairs_preserved':pairs[:1041]==oldpairs,
            'errors':sorted(set(errors)),'model_trained':False}
    print(json.dumps(report,ensure_ascii=False,indent=2))
    raise SystemExit(2 if errors else 0)


if __name__=='__main__':main()
