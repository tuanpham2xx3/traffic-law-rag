"""Bounded lexical nearest-fact packets for independent semantic leakage review.

This does not authorize evaluation or certify semantic novelty. Original and
corrected TRAIN facts both remain exposed for screening.
"""
import json
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import SOURCE,digest

SCOPES=ROOT/'reports/train432-pretrain-v2/evaluation-scope-audit/reviewed-source-scopes.jsonl'
CORRECTED=ROOT/'reports/train432-pretrain-v1/07-audited-stop-handoff/questions-content-reviewed.jsonl'
OUT=ROOT/'reports/train432-pretrain-v2/evaluation-nearest-fact-review'


def main():
    original=load_jsonl(SOURCE/'train.jsonl');corrected=load_jsonl(CORRECTED)
    facts=[];seen=set()
    for q in original+corrected:
        for i,f in enumerate(q['required_facts']):
            text=f.get('fact','') if isinstance(f,dict) else str(f)
            quote=f.get('quote','') if isinstance(f,dict) else ''
            key=(q['id'],text,quote)
            if key in seen:continue
            seen.add(key);facts.append({'query_id':q['id'],'fact_index':i,'fact':text,
                'quote':quote,'family':q['canonical_family'],'fact_digest':digest(f)})
    scopes=load_jsonl(SCOPES)
    vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=1,max_features=120000,sublinear_tf=True)
    matrix=vec.fit_transform([f['fact']+' '+f['quote'] for f in facts])
    texts=[s['fact_quote'] for s in scopes];scores=vec.transform(texts)@matrix.T
    packets=[]
    for i,s in enumerate(scopes):
        dense=scores.getrow(i).toarray().reshape(-1);indices=sorted(range(len(facts)),key=lambda j:(-float(dense[j]),j))[:5]
        packets.append({'scope_id':s['scope_id'],'scope_digest':digest(s),'source_scope':s,
            'nearest_train_facts':[{**facts[j],'lexical_score':round(float(dense[j]),6)} for j in indices],
            'review_status':'PENDING_INDEPENDENT_SEMANTIC_LEAKAGE_REVIEW',
            'limits':'Five lexical nearest facts, not exhaustive semantic search; same-source/family/span exposure checked separately.'})
    write_stage(OUT,{'review-packets.jsonl':packets,'train-fact-registry.jsonl':facts,
        'summary.json':{'source_scopes':len(scopes),'exposed_training_facts':len(facts),
            'nearest_records':len(scopes)*5,'authorized_evaluation_units':0,'provider_calls':0}},
        schema='train432-evaluation-nearest-fact-review-v1',
        inputs=[SCOPES,SOURCE/'manifest.json',CORRECTED,Path(__file__)],passed=False)
    print(json.dumps({'source_scopes':len(scopes),'nearest_records':len(scopes)*5,'facts':len(facts)}))


if __name__=='__main__':main()
