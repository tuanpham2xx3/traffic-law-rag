"""Screen source fact foci against TRAIN382; export evidence, never certify it."""
import json
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def training_answer(q):
    answer=q.get('positive',{}).get('answer') or q.get('expected_answer')
    if not answer:
        answer=' '.join(q.get('positive',{}).get('fact_strings',[]))
    if not answer:
        answer=' '.join(f['fact'] for f in q.get('required_facts',[]))
    if not isinstance(answer,str) or not answer.strip():raise ValueError('missing_training_answer:'+q['id'])
    return answer


def main():
    parent=ROOT/'reports/missing12-fact-focus-review-v1'
    train_stage=ROOT/'reports/train382-r26-source-relative-v1'
    for stage in (parent,train_stage):
        errors=_verify_stage_manifest(stage)
        if errors:raise ValueError(errors)
    facts=load_jsonl(parent/'fact-focus-receipts.jsonl');train=load_jsonl(train_stage/'train.jsonl')
    if len(train)!=382:raise ValueError('wrong_train_baseline')
    train_texts=[]
    for q in train:
        fact_text=' '.join(f['fact'] for f in q['required_facts'])
        train_texts.append(q['query']+' '+fact_text+' '+training_answer(q))
    texts=[r['reviewed_focus']+' '+r['heading_context']+' '+r['inherited_clause_context']+' '+r['raw_quote'] for r in facts]+train_texts
    matrix=TfidfVectorizer(analyzer='char',ngram_range=(3,5)).fit_transform(texts)
    scores=cosine_similarity(matrix[:len(facts)],matrix[len(facts):]);rows=[]
    for fact,sim in zip(facts,scores):
        nearest=[int(i) for i in sim.argsort()[-5:][::-1]]
        rows.append(dict(fact_review_id=fact['fact_review_id'],instrument_id=fact['instrument_id'],
            source_unit_id=fact['unit_id'],source_quote_sha256=fact['quote_sha256'],focus=fact['reviewed_focus'],
            source_quote=fact['raw_quote'],source_heading=fact['heading_context'],source_parent=fact['inherited_clause_context'],
            nearest_train=[dict(id=train[i]['id'],similarity=float(sim[i]),query=train[i]['query'],
                required_facts=train[i]['required_facts'],answer_or_fact_text=training_answer(train[i]),
                source_family=train[i]['canonical_family']) for i in nearest],
            verdict='PENDING_ROOT_FACT_EQUIVALENCE_REVIEW',semantic_novelty_certified=False,
            authoring_authorized=False,train_admitted=False))
    summary=dict(gate='NOVELTY_SCREEN_EVIDENCE_NOT_ACCEPTANCE',fact_foci=len(facts),train_queries_compared=len(train),
        lexical_comparisons=len(facts)*len(train),nearest_pairs_to_read=len(rows)*5,
        semantic_reviews_completed=0,authoring_authorized=0,train_admissions=0,
        limits=['All382 were screened lexically, not all read for semantic equivalence',
                'Similarity scores cannot authorize slots or certify novelty',
                'No Gold/heldout questions or provider calls used'])
    write_stage(ROOT/'reports/missing12-fact-novelty-screen-v1',{'review-packet.jsonl':rows,'summary.json':summary},
        schema='missing12-source-fact-novelty-screen-v1',inputs=[parent/'manifest.json',train_stage/'manifest.json',Path(__file__)],passed=False)
    print(json.dumps(summary))


if __name__=='__main__':main()
