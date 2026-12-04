"""Read-only evaluation feasibility dispositions; never opens excluded scopes by count."""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import SOURCE

BASE=ROOT/'reports/missing12-bounded-train-v1'
LINEAGE=ROOT/'reports/all33-baseline-lineage-v1/audit-v2'
OUT=ROOT/'reports/train432-pretrain-v1/04-evaluation-feasibility'


def classify_components(components: list[dict], training_families: set[str], exposed_families,
                        unlocated_training_instruments) -> list[dict]:
    rows=[]
    for c in components:
        families=set(c['families']);docs=set(c['instruments'])
        train=sorted(families&set(training_families));exposed=sorted(families&set(exposed_families))
        unlocated=sorted(docs&set(unlocated_training_instruments))
        if train:status='EXCLUDED_TRAIN_EXPOSURE'
        elif unlocated:status='EXCLUDED_BASELINE_UNLOCATED_TRAIN'
        elif exposed:status='EXCLUDED_EXPOSED_REGRESSION'
        else:status='HOLD_SCOPE_REVIEW_REQUIRED'
        rows.append({'component_id':c['component_id'],'families':c['families'],'instruments':c['instruments'],
            'evaluation_disposition':status,'exposed_training_families':train,
            'exposed_old_evaluation_families':exposed,'unlocated_baseline_train_instruments':unlocated,
            'authorized_evaluation_units':0,'source_semantics_certified_for_evaluation':False})
    return rows


def main():
    qs=load_jsonl(SOURCE/'train.jsonl');families=set();unlocated=set()
    for q in qs:
        if q.get('canonical_family'):families.add(q['canonical_family'])
        for c in q['candidates']:
            f=c.get('canonical_family') or c.get('candidate_family')
            if f:families.add(f)
    lineage=load_jsonl(LINEAGE/'baseline-train-chunks.jsonl')
    for row in lineage:
        family=row['family'];families.add(family)
        if row.get('location_status')!='exact_chunk_family':unlocated.add(family.split('::')[0])
    components=load_jsonl(BASE/'03-components/components.jsonl')
    exposed=load_jsonl(BASE/'04-split/exposed-old-evaluation.jsonl')
    rows=classify_components(components,families,{r['family'] for r in exposed},unlocated)
    owner={f:c['component_id'] for c in components for f in c['families']}
    unmapped=sorted(f for f in families if f not in owner and 'unlocated_baseline_chunk' not in f)
    units=load_jsonl(BASE/'02-answer-units/answer-units.jsonl');bycid={r['component_id']:r for r in rows}
    counts=Counter()
    for u in units:
        cid=owner.get(u['family'])
        if cid and u.get('article'):
            counts[bycid[cid]['evaluation_disposition']]+=1
    summary={'gate':'STOP_EVALUATION_CAPACITY','current_certified_validation_questions':0,
        'current_certified_test_questions':0,'required_validation_questions':70,'required_test_questions':100,
        'component_dispositions':dict(Counter(r['evaluation_disposition'] for r in rows)),
        'article_span_counts_by_disposition':dict(counts),'unmapped_training_families':unmapped,
        'unlocated_baseline_train_instruments':sorted(unlocated),
        'interpretation':'No frozen reviewed new evaluation exists. Unreviewed scopes are potential, not impossible or authorized capacity.',
        'next_required_work':'Review independent answer-unit/effect scopes and complete source/alias closure before allocation; never move TRAIN queries to test.',
        'new_split_frozen':False,'model_training_authorized':False}
    write_stage(OUT,{'component-dispositions.jsonl':rows,'summary.json':summary,
        'training-exposure-families.json':sorted(families)},schema='train432-evaluation-feasibility-v1',
        inputs=[SOURCE/'manifest.json',SOURCE/'train.jsonl',LINEAGE/'manifest.json',
            LINEAGE/'baseline-train-chunks.jsonl',BASE/'03-components/manifest.json',
            BASE/'04-split/manifest.json',Path(__file__)],passed=False)
    print(json.dumps(summary,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
