"""Export all original positive/negative text for content review; preparation never grants PASS."""
from __future__ import annotations
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.train432_normalize_metadata import SOURCE,OUTPUT,digest
from tools.data.verify_train432_metadata import verify

OUT=ROOT/'reports/train432-pretrain-v1/02-review-packets'


def passage(c: dict) -> str:
    return c.get('candidate_passage_visible') or c.get('passage') or c.get('candidate_passage') or ''


def make_packet(q: dict) -> dict:
    positive=q.get('positive') or next((c for c in q.get('candidates',[]) if c.get('label')=='positive'),{})
    text=q.get('positive_passage') or passage(positive)
    holds=[]
    if not text:holds.append('missing_positive_passage')
    if not q.get('required_facts'):holds.append('missing_required_facts')
    candidates=[]
    for i,c in enumerate(q.get('candidates',[])):
        label=c.get('label')
        if label is None and c==positive:label='positive'
        if label not in {'positive','negative'}:holds.append('unknown_candidate_label:'+str(i))
        candidates.append({'candidate_index':i,'original_sha256':digest(c),'proposed_label':label,
            'visible_passage':passage(c),'visible_sha256':sha_bytes(passage(c).encode('utf8')),
            'declared_mining_kind':c.get('mining_kind'),
            'canonical_family':c.get('canonical_family') or c.get('candidate_family'),
            'original_candidate':c})
    return {'query_id':q['id'],'record_sha256':digest(q),'query':q['query'],
        'expected_answer':q.get('expected_answer') or positive.get('answer'),
        'required_facts':q.get('required_facts',[]),'positive_passage':text,
        'positive_passage_sha256':sha_bytes(text.encode('utf8')),
        'source_identity':{k:q.get(k,positive.get(k)) for k in ('instrument_id','canonical_family',
            'source_md','source_sha256','source_char_start','source_char_end','source_locator','pdf_bindings','physical_pages')},
        'declared_topic':q.get('topic'),'candidates':candidates,
        'review_status':'PENDING_CONTENT_REVIEW','preparation_holds':holds,
        'review_contract':'Read every query/fact/positive and every negative; source-relative entailment only. Do not infer PASS from old flags.'}


def main():
    gate=verify()
    if gate['errors']:raise ValueError(gate['errors'])
    rows=[make_packet(q) for q in load_jsonl(SOURCE/'train.jsonl')]
    payload={'all-packets.jsonl':rows,'summary.json':{'queries':len(rows),
        'negative_candidates':sum(c['proposed_label']=='negative' for q in rows for c in q['candidates']),
        'preparation_hold_count':sum(bool(q['preparation_holds']) for q in rows),
        'semantic_pass_count':0,'gate':'READY_FOR_CONTENT_REVIEW_NOT_TRAIN_READY'}}
    for i in range(3):payload[f'reviewer-{i+1}.jsonl']=rows[i*144:(i+1)*144]
    write_stage(OUT,payload,schema='train432-content-review-packets-v1',
        inputs=[SOURCE/'manifest.json',SOURCE/'train.jsonl',OUTPUT/'manifest.json',Path(__file__)],passed=True)
    print(json.dumps(payload['summary.json'],indent=2))


if __name__=='__main__':main()
