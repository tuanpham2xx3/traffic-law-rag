"""Combine reviewed content corrections while leaving training/evaluation gates closed."""
import json
from pathlib import Path
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import digest
from tools.data.verify_train432_positives import validate_reviews


def main():
    base=ROOT/'reports/train432-pretrain-v1/07-audited-stop-handoff'
    fix=ROOT/'reports/train432-pretrain-v2/remaining-repair-packets'
    packets=load_jsonl(fix/'review-packets.jsonl');receipts=load_jsonl(fix/'independent-review.jsonl')
    result=validate_reviews(packets,receipts)
    if result['errors'] or result['positive_holds'] or result['negative_holds']:raise ValueError(result)
    questions={q['id']:q for q in load_jsonl(base/'questions-content-reviewed.jsonl')}
    for p in packets:
        q=p['proposed_record']
        if digest(q)!=p['record_sha256']:raise ValueError('stale_proposal:'+p['query_id'])
        questions[p['query_id']]=q
    topicpath=ROOT/'reports/train432-pretrain-v2/overlap-topic-review/query-topics.jsonl'
    topics={r['query_id']:r for r in load_jsonl(topicpath)}
    pairs=[];rows=[]
    for q in questions.values():
        row=dict(q);row['_content_reviewed_topic']=topics[q['id']]['topic']
        row['_pretrain_status']='CONTENT_REVIEWED_PENDING_SPLIT_EVALUATION_AND_FINAL_ADMISSION'
        rows.append(row)
        for c in p_candidates(q):
            pairs.append({'query_id':q['id'],'query':q['query'],'passage':c['passage'],'label':c['label']})
    if len(rows)!=432 or len(pairs)!=1341:raise ValueError('expected432_1341')
    out=ROOT/'reports/train432-pretrain-v2/content-corrected432'
    write_stage(out,{'questions.jsonl':rows,'pairs.jsonl':pairs,'summary.json':{
        'questions':len(rows),'pairs':len(pairs),'topic_counts':dict(Counter(r['_content_reviewed_topic'] for r in rows)),
        'prior_positive_issues_corrected':13,'additional_scope_corrections':4,
        'gate':'PASS_CONTENT_REVIEW_NOT_TRAIN_READY','model_training_authorized':False,
        'new_train_admissions':0,'provider_calls':0}},schema='train432-content-corrected-v2',
        inputs=[base/'manifest.json',fix/'manifest.json',fix/'independent-review.jsonl',topicpath,Path(__file__)],passed=True)
    print('432 content-reviewed questions/1341 pairs; no training authorization')


def p_candidates(q):
    from tools.data.build_train432_positive_review import passage
    pos=q.get('positive') or q['candidates'][0]
    return [{'passage':passage(c),'label':1.0 if c.get('label')=='positive' or c==pos else 0.0}
            for c in q['candidates']]


if __name__=='__main__':main()
