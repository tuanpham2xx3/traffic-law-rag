"""Review the three legacy easy-only queries, without changing frozen labels."""
import concurrent.futures
import hashlib
import json
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer
from tools.data import coverage_campaign as campaign
from tools.data.coverage_negatives import candidate_pool,select_candidates,build_job,_packet,accept_verdict,readlines
from tools.data.repair_reranker_dataset import TOKENIZER
from tools.data.verify_reranker_negatives import PROMPT

PROMPT_HARD=PROMPT+'Also include confusable (boolean) and confusion_reason (nonempty string) per verdict: true only if the actual visible passage could plausibly be mistaken for the requested legal rule through shared action/subject/threshold, despite supporting zero requested facts. Lexical rank alone is not proof.\n'


def run():
    root=campaign.ROOT;inventory=readlines(root/'source-inventory.jsonl')
    pool=candidate_pool(inventory)
    positives=[p for p in readlines(campaign.BASE/'frozen-draft.jsonl') if p['id'] in {'s500_0022','s500_0265','s500_0466'}]
    if len(positives)!=3:raise ValueError('Expected exactly the three frozen easy-only queries')
    vector=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True)
    matrix=vector.fit_transform([s['runtime_passage'] for s in pool]);tok=Tokenizer.from_file(str(TOKENIZER));jobs=[]
    for p in positives:
        scores=(vector.transform([p['query']])@matrix.T).toarray()[0]
        jobs.extend(build_job(p,pool[i],scores[i],kind,tok) for i,kind in select_candidates(p,pool,scores))
    campaign.lock_json(root/'baseline-hard-packet.json',{'positive_hashes':{p['id']:campaign.digest(p) for p in positives},'jobs':jobs,'prompt_sha256':hashlib.sha256(PROMPT_HARD.encode()).hexdigest()})
    def send(batch):
        response,provenance=campaign.request(PROMPT_HARD+json.dumps([_packet(j) for j in batch],ensure_ascii=False),'baseline-hard-recheck')
        rows=response.get('response',{}).get('verdicts',[]) if isinstance(response.get('response'),dict) else []
        result=[]
        for j in batch:
            matches=[v for v in rows if isinstance(v,dict) and v.get('id')==j['id']] if isinstance(rows,list) else []
            v=matches[0] if response.get('ok') and len(matches)==1 else None
            negative=bool(v and accept_verdict(v,j['id'],len(j['required_facts'])))
            hard=bool(negative and v.get('confusable') is True and isinstance(v.get('confusion_reason'),str) and v['confusion_reason'].strip())
            result.append({'job':j,'verdict':v,'verified_none':negative,'hard_verified':hard,'provenance':provenance})
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        rows=[r for batch in executor.map(send,[jobs[i:i+6] for i in range(0,len(jobs),6)]) for r in batch]
    hard=Counter(r['job']['query_id'] for r in rows if r['hard_verified'])
    report={'reviewer':campaign.api.MODEL,'reviewer_type':'Gemini_Silver','queries':3,'pairs':rows,
        'queries_with_reviewed_hard':dict(hard),'without_verified_hard_in_mined_scope':[p['id'] for p in positives if not hard[p['id']]],
        'baseline_mutated':False,'labels_promoted_to_final_edition':0,
        'limitation':'Finite diagnostic candidate review only; no global absence claim or automatic frozen label replacement.'}
    campaign.write(root/'baseline-hard-review.json',report)
    print(json.dumps({'queries_with_reviewed_hard':dict(hard),'baseline_mutated':False}),flush=True)
    return report


if __name__=='__main__':run()
