"""Create nearest-exposure packets for the separate115 extra evaluation scopes."""
from pathlib import Path
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import digest


def main():
    scopes_path=ROOT/'reports/train432-pretrain-v2/evaluation-scope-audit/extra-scopes-v2.jsonl'
    facts_path=ROOT/'reports/train432-pretrain-v2/evaluation-nearest-fact-review/train-fact-registry.jsonl'
    scopes=load_jsonl(scopes_path);facts=load_jsonl(facts_path)
    vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),max_features=120000,sublinear_tf=True)
    matrix=vec.fit_transform([f['fact']+' '+f['quote'] for f in facts])
    scores=vec.transform([s['fact_quote'] for s in scopes])@matrix.T
    packets=[]
    for i,s in enumerate(scopes):
        row=scores.getrow(i).toarray().reshape(-1)
        selected=sorted(range(len(facts)),key=lambda j:(-float(row[j]),j))[:5]
        packets.append({'scope_id':s['scope_id'],'scope_digest':digest(s),'source_scope':s,
            'nearest_train_facts':[{**facts[j],'lexical_score':round(float(row[j]),6)} for j in selected],
            'review_status':'PENDING_INDEPENDENT_SEMANTIC_LEAKAGE_REVIEW',
            'limits':'Five lexical nearest positives are a review aid, not full negative-exposure or semantic closure certification.'})
    out=ROOT/'reports/train432-pretrain-v2/evaluation-extra-nearest-review'
    write_stage(out,{'review-packets.jsonl':packets,'summary.json':{'scopes':len(scopes),
        'nearest_records':len(scopes)*5,'evaluation_authorized':False,'provider_calls':0}},
        schema='train432-extra-evaluation-nearest-review-v1',inputs=[scopes_path,facts_path,Path(__file__)],passed=False)
    print(json.dumps({'scopes':len(scopes),'nearest_records':len(scopes)*5,'evaluation_authorized':False}))


if __name__=='__main__':main()
