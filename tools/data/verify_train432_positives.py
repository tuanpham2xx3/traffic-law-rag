"""Read-only binding and completeness gate for actual content-review receipts."""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.build_train432_positive_review import OUT


def validate_reviews(packets: list[dict], reviews: list[dict]) -> dict:
    errors=[];byid={p['query_id']:p for p in packets};counts=Counter(r.get('query_id') for r in reviews)
    positive_pass=0;negative_pass=0;positive_holds=[];negative_holds=[]
    for qid in byid:
        if not counts[qid]:errors.append('missing_review:'+qid)
        if counts[qid]>1:errors.append('duplicate_review:'+qid)
    for r in reviews:
        qid=r.get('query_id');p=byid.get(qid)
        if not p:errors.append('unknown_review:'+str(qid));continue
        if r.get('record_sha256')!=p['record_sha256']:errors.append('stale_record:'+qid)
        if not r.get('reviewer'):errors.append('reviewer_missing:'+qid)
        if not str(r.get('positive_reason','')).strip():errors.append('positive_reason_missing:'+qid)
        verdict=r.get('positive_verdict')
        if verdict=='PASS':positive_pass+=1
        elif verdict=='HOLD':positive_holds.append(qid)
        else:errors.append('invalid_positive_verdict:'+qid)
        if p.get('preparation_holds') and verdict=='PASS':errors.append('preparation_hold_marked_pass:'+qid)
        expected={c['candidate_index']:c for c in p['candidates'] if c['proposed_label']=='negative'}
        ns=r.get('negative_reviews',[]);indices=[n.get('candidate_index') for n in ns]
        if len(indices)!=len(set(indices)) or set(indices)!=set(expected):errors.append('negative_review_index_set:'+qid)
        for n in ns:
            i=n.get('candidate_index');c=expected.get(i)
            if not c:continue
            if any(n.get(k)!=c[k] for k in ('original_sha256','visible_sha256')):errors.append('stale_negative:'+qid+':'+str(i))
            if not str(n.get('reason','')).strip():errors.append('negative_reason_missing:'+qid+':'+str(i))
            if 'supported_fact_indices' not in n:errors.append('support_disposition_missing:'+qid+':'+str(i))
            if n.get('verdict')=='PASS_ZERO_FACT':
                if n.get('supported_fact_indices')!=[]:errors.append('negative_partial_marked_pass:'+qid+':'+str(i))
                negative_pass+=1
            elif n.get('verdict')=='HOLD':negative_holds.append({'query_id':qid,'candidate_index':i})
            else:errors.append('invalid_negative_verdict:'+qid+':'+str(i))
    return {'errors':sorted(set(errors)),'positive_pass':positive_pass,'positive_holds':positive_holds,
            'negative_pass':negative_pass,'negative_holds':negative_holds}


def verify() -> dict:
    if not (OUT/'manifest.json').is_file():return {'gate':'HOLD_DATA','errors':['review_packets_missing']}
    errors=_verify_stage_manifest(OUT)
    packets=load_jsonl(OUT/'all-packets.jsonl');reviews=[]
    for i in range(1,4):
        p=ROOT/f'reports/train432-pretrain-v1/reviews/reviewer-{i}.jsonl'
        if p.is_file():reviews+=load_jsonl(p)
    result=validate_reviews(packets,reviews);result['errors']=sorted(set(errors+result['errors']))
    result['gate']='PASS_REVIEW_RECEIPT_BINDINGS' if not result['errors'] else 'HOLD_REVIEW_RECEIPTS'
    result['positive_semantics_gate']='PASS_POSITIVE_PASSAGE_REVIEW' if not result['errors'] and not result['positive_holds'] else 'HOLD_POSITIVE_SEMANTICS'
    result['negative_labels_gate']='PASS_EXISTING_NEGATIVE_PASSAGE_REVIEW' if not result['errors'] and not result['negative_holds'] else 'HOLD_NEGATIVE_LABELS'
    result['ready_to_train']=False
    return result


if __name__=='__main__':
    result=verify();print(json.dumps(result,ensure_ascii=True,indent=2))
    raise SystemExit(bool(result.get('errors') or result.get('positive_holds') or result.get('negative_holds')))
