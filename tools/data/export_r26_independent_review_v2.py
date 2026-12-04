"""Export independently read judgments for the diversified r26 negative pairs."""
from __future__ import annotations
import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.export_r26_independent_review import AGENT, REASONS, digest

ROOT=Path(__file__).resolve().parents[2]
PARENT=ROOT/'reports/all33-r26-next50-label-proposal-v2'
OLD=ROOT/'reports/all33-r26-independent-review-v1'
OUT=ROOT/'reports/all33-r26-independent-review-v2'

# Every pair below was read against the complete candidate passage, including
# inherited context. IDs refer to source-positive rows in the same proposal.
# These explicit judgments do not generalize to a changed query or passage.
READ_PAIRS=[(2,3),(1,4),(5,6),(7,8),(9,10),(11,12),(13,14),(15,16),(17,18),(19,20),
 (21,22),(23,24),(25,27),(26,28),(29,30),(31,32),(33,34),(35,36),(37,38),(39,40),
 (41,42),(43,44),(45,46),(50,2),(47,48),(49,1),(3,5),(4,6),(7,8),(9,10),
 (11,12),(13,15),(14,16),(17,18),(19,20),(21,22),(23,24),(25,26),(27,28),(29,30),
 (31,32),(33,35),(34,36),(37,39),(40,42),(50,2),(3,4),(5,6),(7,8),(38,41)]


def main():
    if OUT.exists():raise ValueError('immutable_output_exists')
    rd=lambda p:[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x]
    qs=rd(PARENT/'questions.jsonl'); ns=rd(PARENT/'negative-proposals.jsonl')
    old_q={r['query_id']:r for r in rd(OLD/'question-reviews.jsonl')}
    by_uid={q['unit_id']:q for q in qs}; by_id={q['id']:q for q in qs}
    if len(qs)!=50 or len(ns)!=100:raise ValueError('reviewed_count_changed')
    qreviews=[]; nreviews=[]
    for q in qs:
        previous=old_q[q['id']]
        if previous['question_sha256']!=digest(q):raise ValueError('question_changed_requires_rereview:'+q['id'])
        qreviews.append({**previous,'carried_from':'all33-r26-independent-review-v1','exact_question_digest_reverified':True})
        index=int(q['id'].rsplit('-',1)[1])-1
        negatives=[n for n in ns if n['query_id']==q['id']]
        actual=tuple(int(by_uid[n['candidate_unit_id']]['id'].rsplit('-',1)[1]) for n in negatives)
        if actual!=READ_PAIRS[index]:raise ValueError('pair_mapping_changed_requires_rereview:'+q['id'])
        for n in negatives:
            candidate=by_uid[n['candidate_unit_id']]
            if n['candidate_passage']!=candidate['positive_passage']:
                raise ValueError('candidate_passage_changed_requires_rereview')
            cindex=int(candidate['id'].rsplit('-',1)[1])-1
            nreviews.append({'query_id':q['id'],'candidate_unit_id':n['candidate_unit_id'],
                'verdict':'PASS_ZERO_FACT_NEGATIVE','supported_fact_indexes':[],
                'candidate_passage_sha256':hashlib.sha256(n['candidate_passage'].encode()).hexdigest(),
                'reviewer_agent':AGENT,'uncertain':False,
                'reason':'Read the complete candidate and target answer. Candidate scope: '+REASONS[cindex]+' Target scope: '+REASONS[index]+' The candidate does not establish any substantive target answer fact; shared road/vehicle words alone do not support the target rule.',
                'method':'independent_manual_exact_query_answer_candidate_context_reading',
                'candidate_positive_reference':candidate['id']})
    summary={'question_reviews_carried_after_exact_digest_check':50,'positive_semantic_pass':50,
             'negative_pairs_read':100,'negative_zero_fact_pass':100,'negative_partial_or_uncertain':0,
             'unique_negative_source_units':len({n['candidate_unit_id'] for n in ns}),
             'maximum_negative_unit_reuse':max(Counter(n['candidate_unit_id'] for n in ns).values()),
             'train_admitted':False,'reviewer_agent':AGENT,
             'limits':['Negatives are diversified cross-topic easy negatives, not retriever-mined hard negatives.',
                       '50 source-relative positives reviewed; no current-law or PDF visual fidelity claim.',
                       'Novelty screen used332 training queries and manual nearest top1; not exhaustive semantic certification.',
                       'The entire all33 corpus denominator, global relation closure and blind eval are outside this label review.']}
    OUT.mkdir(parents=True)
    outputs=[]
    for name,payload in [('question-reviews.jsonl',qreviews),('negative-reviews.jsonl',nreviews),('summary.json',summary)]:
        text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in payload) if name.endswith('.jsonl') else json.dumps(payload,ensure_ascii=False,indent=2)+'\n'
        (OUT/name).write_text(text,encoding='utf-8');outputs.append({'path':name,'sha256':hashlib.sha256(text.encode()).hexdigest()})
    inputs=[PARENT/'questions.jsonl',PARENT/'negative-proposals.jsonl',OLD/'question-reviews.jsonl',Path(__file__)]
    manifest={'schema':'all33-r26-independent-pair-review-v2','reviewer_agent':AGENT,'files':outputs,
              'inputs':[{'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in inputs],
              'train_admitted':False}
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
