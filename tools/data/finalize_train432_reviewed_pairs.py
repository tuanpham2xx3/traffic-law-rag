"""Sanitize reviewed432 records and admit only explicitly read mined negatives.

This DATA revision still does not authorize model training without independent
evaluation and the final reproducible-bundle verifier.
"""
from pathlib import Path
import json
from collections import Counter
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage,sha_bytes
from tools.data.train432_normalize_metadata import digest
from tools.data.build_train432_positive_review import passage


def main():
    content=ROOT/'reports/train432-pretrain-v2/content-corrected432/questions.jsonl'
    source=load_jsonl(content);qs={q['id']:q for q in source}
    rebindpath=ROOT/'reports/train432-pretrain-v2/appendix-rebinding/revision2/family-rebindings.jsonl'
    rebindings=load_jsonl(rebindpath)
    original=load_jsonl(ROOT/'reports/train432-missing12-source-relative-v1/train.jsonl')
    originals={q['id']:q for q in original}
    mapping=[]
    for r in rebindings:
        q=originals[r['query_id']];c=q['candidates'][0]
        mapping.append((r['legacy_family'],r['resolved_family'],' '.join(passage(c).split()),r))
    jobs_path=ROOT/'reports/train432-pretrain-v2/03-negative-mining/primary-review.jsonl'
    review_path=ROOT/'reports/train432-pretrain-v2/03-negative-mined-pilot-review/receipts.jsonl'
    jobs={j['review_id']:j for j in load_jsonl(jobs_path)};reviews=load_jsonl(review_path)
    mined={};mined_holds=[]
    for r in reviews:
        j=jobs[r['review_id']]
        if r['job_sha256']!=digest(j) or r['candidate_sha256']!=sha_bytes(j['candidate_passage'].encode('utf8')):raise ValueError('stale_mined_review')
        if r['verdict']!='PASS_ZERO_FACT':mined_holds.append(r);continue
        q=qs[r['query_id']]
        if q['query']!=j['query'] or q['required_facts']!=j['required_facts']:raise ValueError('mined_query_changed')
        if r['supported_fact_indices']!=[]:raise ValueError('mined_partial_negative')
        mined.setdefault(q['id'],[]).append((j,r))
    tokpath=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'
    tok=Tokenizer.from_file(str(tokpath));tok.no_truncation();tok.no_padding()
    rows=[];pairs=[];rebinding_occurrences=[]
    for q in source:
        candidates=[];positive=q.get('positive') or q['candidates'][0]
        for i,c in enumerate(q['candidates']):
            text=passage(c);family=c.get('canonical_family') or c.get('candidate_family') or q['canonical_family']
            bound=[]
            for old,new,match,receipt in mapping:
                if family==old and ' '.join(text.split())==match:
                    family=new;bound.append(receipt);rebinding_occurrences.append({'query_id':q['id'],'candidate_index':i,'resolved_family':new})
            candidates.append({'chunk_id':'train432-final::'+digest([family,text]),'passage':text,
                'label':1.0 if c.get('label')=='positive' or c==positive else 0.0,
                'canonical_family':family,'split':'train','input_candidate_sha256':digest(c),
                'source_receipt':c,'appendix_rebinding_receipts':bound,
                'mining_kind':'original_independently_content_reviewed_negative' if c!=positive and c.get('label')!='positive' else 'positive'})
        for j,r in mined.get(q['id'],[]):
            candidates.append({'chunk_id':j['candidate_chunk_id'],'passage':j['candidate_passage'],'label':0.0,
                'canonical_family':j['candidate_family'],'split':'train','review_receipt':r,
                'consumed_train_source_receipts':j['consumption_receipts'],
                'mining_kind':'runtime_bm25_bounded_train_pool_reviewed_zero_fact'})
        for c in candidates:
            n=len(tok.encode(q['query'],c['passage']).ids)
            if n>384 or not c['passage']:raise ValueError('invalid_pair:'+q['id'])
            c['pair_tokens']=n;c['visible_passage_sha256']=sha_bytes(c['passage'].encode('utf8'))
            pairs.append({'query_id':q['id'],'query':q['query'],'passage':c['passage'],'label':c['label']})
        family=next(c['canonical_family'] for c in candidates if c['label']==1.0)
        rows.append({'id':q['id'],'query':q['query'],'required_facts':q['required_facts'],
            'canonical_family':family,'instrument_id':family.split('::')[0],
            'topic':q['_content_reviewed_topic'],'validity_status':'source_relative',
            'current_law_certified':False,'input_record_sha256':digest(q),
            'split':'train','candidates':candidates})
    if len(rows)!=432 or len(pairs)!=1352:raise ValueError('expected432_1352')
    out=ROOT/'reports/train432-pretrain-v3/03-reviewed-training-data'
    summary={'gate':'PASS_REVIEWED_TRAINING_PAIRS_PENDING_EVALUATION','queries':432,'pairs':len(pairs),
        'labels':dict(Counter(str(p['label']) for p in pairs)),
        'reviewed_runtime_mined_negatives':11,'queries_with_reviewed_mined_negative':len(mined),
        'mined_coverage_fraction':len(mined)/432,'hardness_limit':'Actual BM25 retrieval in bounded consumed-TRAIN pool; not full production mining or uniform hard-negative certification.',
        'unreviewed_proposals_admitted':0,'mined_hold_count':len(mined_holds),
        'provider_calls':0,'model_training_authorized':False,
        'ruling':'70 percent mined-negative coverage is advisory in the approved plan. Retain reviewed original negatives; all unreviewed proposals remain excluded.'}
    write_stage(out,{'train.jsonl':rows,'train-pairs.jsonl':pairs,'summary.json':summary,
        'mined-negative-holds.jsonl':mined_holds,'appendix-rebinding-occurrences.jsonl':rebinding_occurrences},
        schema='train432-reviewed-pairs-v3',inputs=[content,rebindpath,jobs_path,review_path,tokpath,Path(__file__)],passed=True)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
