"""Screen the seven replacement claims without hiding other prior reviews."""
import json
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.missing12_screen_fact_novelty import training_answer


def main():
    parent=ROOT/'reports/missing12-atomic-candidates-v1'
    train_path=ROOT/'reports/train382-r26-source-relative-v1/train.jsonl'
    replacements={8,9,11,12,13,14,15}
    claims=[r for r in load_jsonl(parent/'atomic-candidates.jsonl') if int(r['fact_id'].rsplit('-',1)[1]) in replacements]
    train=load_jsonl(train_path)
    texts=[r['atomic_claim'] for r in claims]+[q['query']+' '+training_answer(q) for q in train]
    matrix=TfidfVectorizer(analyzer='char',ngram_range=(3,5)).fit_transform(texts)
    scores=cosine_similarity(matrix[:len(claims)],matrix[len(claims):]);rows=[]
    for c,s in zip(claims,scores):
        nearest=[int(i) for i in s.argsort()[-5:][::-1]]
        rows.append(dict(fact_id=c['fact_id'],claim=c['atomic_claim'],source=c['source'],
            nearest=[dict(id=train[i]['id'],query=train[i]['query'],family=train[i]['canonical_family'],
                          facts=train[i]['required_facts'],similarity=float(s[i])) for i in nearest],
            semantic_review_complete=False,authoring_authorized=False))
    write_stage(ROOT/'reports/missing12-replacement-novelty-v1',{'review-packet.jsonl':rows,
        'summary.json':dict(gate='SCREEN_ONLY_ROOT_READ_PENDING',claims=7,screened_train=382,nearest_records=35,authoring_slots=0)},
        schema='missing12-replacement-claim-novelty-screen-v1',inputs=[parent/'manifest.json',train_path,Path(__file__)],passed=False)
    print(json.dumps(dict(claims=7,nearest_records=35)))


if __name__=='__main__':main()
