"""Screen every prospective evaluation scope against actual consumed TRAIN passages.

Containment and nearest passages are exposure review evidence, never semantic clearance.
"""
from pathlib import Path
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.train432_normalize_metadata import digest
from tools.data.build_train432_positive_review import passage


def normalized(s):return ' '.join(s.split())


def consumed_baseline_passages(rows):
    output=[];seen=set()
    for q in rows:
        cs=[q.get('positive',{}),*q.get('additional_positives',[]),*q.get('hard_negatives',[]),*q.get('candidates',[])]
        for c in cs:
            text=c.get('text') or c.get('passage') or ''
            if not text:continue
            key=(q['id'],c.get('chunk_id'),text)
            if key in seen:continue
            seen.add(key);output.append({'baseline_query_id':q['id'],'chunk_id':c.get('chunk_id'),
                'text':text,'origin':'baseline_consumed_training','candidate_sha256':digest(c)})
    return output


def exact_exposure_matches(text,passages):
    target=normalized(text)
    return [i for i,p in enumerate(passages) if target and target in normalized(p['text'])]


def main():
    scopesroot=ROOT/'reports/train432-pretrain-v2/evaluation-scope-audit'
    paths=[scopesroot/'reviewed-source-scopes.jsonl',scopesroot/'extra-scopes-v2.jsonl']
    scopes=[s for p in paths for s in load_jsonl(p)]
    baseline=ROOT/'reports/all33-baseline-lineage-v1/raw/train.jsonl'
    corrected=ROOT/'reports/train432-pretrain-v2/content-corrected432/questions.jsonl'
    original=ROOT/'reports/train432-missing12-source-relative-v1/train.jsonl'
    consumed=consumed_baseline_passages(load_jsonl(baseline));seen={digest([p['origin'],p['text']]) for p in consumed}
    for path in (original,corrected):
        for q in load_jsonl(path):
            for i,c in enumerate(q['candidates']):
                text=passage(c);key=digest(['TRAIN432',text])
                if key in seen:continue
                seen.add(key);consumed.append({'query_id':q['id'],'candidate_index':i,'text':text,
                    'family':c.get('canonical_family') or c.get('candidate_family') or q['canonical_family'],
                    'candidate_sha256':digest(c),'origin':'TRAIN432'})
    vectorizer=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True,max_features=120000)
    matrix=vectorizer.fit_transform([p['text'] for p in consumed])
    sims=vectorizer.transform([s['fact_quote'] for s in scopes])@matrix.T;packets=[]
    for i,s in enumerate(scopes):
        scores=sims.getrow(i).toarray().reshape(-1);nearest=sorted(range(len(consumed)),key=lambda j:(-float(scores[j]),j))[:3]
        exact=exact_exposure_matches(s['fact_quote'],consumed)
        packets.append({'scope_id':s['scope_id'],'scope_digest':digest(s),'source_scope':s,
            'exact_consumed_matches':[consumed[j] for j in exact],
            'nearest_consumed_passages':[{**consumed[j],'lexical_score':round(float(scores[j]),6)} for j in nearest],
            'disposition':'HOLD_EXACT_TRAIN_TEXT_EXPOSURE' if exact else 'PENDING_SEMANTIC_EXPOSURE_REVIEW'})
    write_stage(ROOT/'reports/train432-pretrain-v3/evaluation-consumed-exposure',
        {'review-packets.jsonl':packets,'consumed-passages.jsonl':consumed,
         'summary.json':{'scopes':len(scopes),'consumed_passages':len(consumed),
             'exact_exposure_holds':sum(bool(p['exact_consumed_matches']) for p in packets),
             'semantic_clearances':0,'provider_calls':0}},schema='train432-eval-consumed-exposure-v1',
        inputs=[*paths,baseline,original,corrected,Path(__file__)],passed=False)
    print(json.dumps({'scopes':len(scopes),'consumed_passages':len(consumed),
        'exact_exposure_holds':sum(bool(p['exact_consumed_matches']) for p in packets)}))


if __name__=='__main__':main()
