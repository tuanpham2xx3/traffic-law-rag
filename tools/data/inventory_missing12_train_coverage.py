"""Inventory absent TRAIN instruments without creating authoring quota."""
import json
from collections import Counter
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage


def main():
    train=ROOT/'reports/train382-r26-source-relative-v1/train.jsonl'
    base=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts'
    rows=load_jsonl(train)
    present={r.get('instrument_id') or r.get('canonical_family','').split('::')[0] for r in rows}
    units=load_jsonl(base/'02-answer-units/answer-units.jsonl')
    components={r['component_id']:r for r in load_jsonl(base/'03-components/components.jsonl')}
    membership={r['unit_id']:r['component_id'] for r in load_jsonl(base/'03-components/unit-membership.jsonl')}
    splits={r['component_id']:r['split'] for r in load_jsonl(base/'04-split/component-split.jsonl')}
    targets={'ND-165-2024':6,'ND-168-2024':8,'ND-238-2026':5,'ND-241-2026':5,'TT-105-2026-BCA':3,
             'TT-13-2025-BCA':4,'TT-47-2024-BGTVT':5,'TT-51-2025-BCA':3,'TT-65-2024-BCA':4,'TT-79-2024-BCA':7}
    blocked={'TT-11-2024-BGTVT','TT-73-2024-BCA'}
    missing=sorted({u['instrument_id'] for u in units}-present)
    ledger=[]
    for doc in missing:
        us=[u for u in units if u['instrument_id']==doc]
        ids={membership[u['unit_id']] for u in us}
        ledger.append({'instrument_id':doc,'train_queries':0,'planned_target_not_quota':targets.get(doc,0),
                       'status':'PROTECTED_NO_AUTHORING' if doc in blocked else 'RELATION_REVIEW_REQUIRED',
                       'authorized_slots':0,'unit_count':len(us),'semantic_reviewed_units':sum(u.get('semantic_reviewed') is True for u in us),
                       'eligible_units_by_split':dict(Counter(splits[membership[u['unit_id']]] for u in us if u['disposition']=='eligible')),
                       'component_reasons':dict(Counter(reason for cid in ids for reason in components[cid].get('reasons',[])))})
    summary={'gate':'STOP_MISSING_DOCUMENT_RELATION_GATES','train_queries':len(rows),'represented_instruments':len(present),
             'missing_instruments':len(missing),'protected_missing_instruments':sorted(blocked),'target_questions_not_quota':sum(targets.values()),
             'target_instruments_pending_review':len(targets),'authorized_slots':0,'questions_authored':0,'train_admissions':0}
    write_stage(ROOT/'reports/missing12-next50-inventory-v1',{'instrument-ledger.jsonl':ledger,'summary.json':summary},
                schema='missing12-train-coverage-inventory-v1',inputs=[train,base/'02-answer-units/manifest.json',base/'03-components/manifest.json',base/'04-split/manifest.json',Path(__file__)],passed=False)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
