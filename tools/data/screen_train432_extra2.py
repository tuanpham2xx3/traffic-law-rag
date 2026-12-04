"""Prepare35 additional prospective heldout scopes for actual independent review."""
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import digest


def main():
    source=ROOT/'reports/train432-pretrain-v3/evaluation-extra2-scopes/scopes.jsonl'
    facts_path=ROOT/'reports/train432-pretrain-v2/evaluation-nearest-fact-review/train-fact-registry.jsonl'
    used_path=ROOT/'reports/train432-pretrain-v3/evaluation-consumed-exposure/consumed-passages.jsonl'
    scopes=load_jsonl(source);facts=load_jsonl(facts_path);used=load_jsonl(used_path)
    def nearest(texts,k):
        vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),max_features=120000,sublinear_tf=True)
        mat=vec.fit_transform(texts);scores=vec.transform([s['fact_quote'] for s in scopes])@mat.T
        return [sorted(range(len(texts)),key=lambda j:(-float(scores[i,j]),j))[:k] for i in range(len(scopes))]
    ns=nearest([f['fact']+' '+f['quote'] for f in facts],5);us=nearest([p['text'] for p in used],3)
    packets=[{'scope_id':s['scope_id'],'scope_digest':digest(s),'source_scope':s,
        'nearest_train_facts':[facts[j] for j in ns[i]],'nearest_consumed_passages':[used[j] for j in us[i]],
        'review_status':'PENDING_INDEPENDENT_REVIEW'} for i,s in enumerate(scopes)]
    write_stage(ROOT/'reports/train432-pretrain-v3/evaluation-extra2-review-packets',
        {'packets.jsonl':packets},schema='train432-extra2-leakage-review-v1',
        inputs=[source,facts_path,used_path,Path(__file__)],passed=False)
    print('35 source scopes /175 nearest facts /105 consumed passages, pending independent review')


if __name__=='__main__':main()
