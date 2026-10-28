"""Bounded source-relative Gemini feasibility pilot; no training queries."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[2]
sys.path.insert(0,str(REPO))
from tools.data import pilot_synthetic_questions as api
from tools.data.prepare_proposition_review import inspect_preflight


def write(name,value):
    path=ROOT/name
    if path.exists():raise FileExistsError(str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def usage():
    receipts=list((ROOT/'raw').glob('*.request.json')); totals={};completed=0
    for path in (ROOT/'raw').glob('api-*.json'):
        if path.name.endswith('.request.json'):continue
        result=json.loads(path.read_text(encoding='utf8'));completed+=1
        for key,value in result.get('usage',{}).items():
            if isinstance(value,(int,float)) and not isinstance(value,bool):totals[key]=totals.get(key,0)+value
    return {'reserved_or_sent_requests':len(receipts),'completed':completed,'reported_usage':totals,
            'request_limit':4,'reported_token_limit':50000}


def request(prompt,stage):
    used=usage()
    if used['reserved_or_sent_requests']>=4 or used['reported_usage'].get('total_tokens',0)>=50000:
        raise RuntimeError('STOP_BUDGET')
    name='api-'+stage+'-'+hashlib.sha256(prompt.encode()).hexdigest()[:16]
    write('raw/'+name+'.request.json',{'stage':stage,'prompt':prompt,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),
        'model':api.MODEL,'state':'reserved_before_send','max_output_tokens':7000})
    return api.call(prompt,name,timeout_seconds=180)


def main():
    if (ROOT/'budget.json').exists():raise FileExistsError('pilot_already_started')
    write('budget.json',{'request_limit':4,'reported_token_limit':50000,'timeout_seconds':180,
        'model':'ag/gemini-3.8-flash-high','scope':'2articlefeasibilitypilot;author+independentjudge;noqueries/train',
        'author_requests':1,'judge_requests':1,'retry_requests_max':2})
    api.ROOT=ROOT/'raw';api.ROOT.mkdir();api.MODEL='ag/gemini-3.8-flash-high'
    split=REPO/'reports/reranker-balanced-v1/P1-split-v2'
    preflight=inspect_preflight(split)
    train={r['canonical_family']:r for r in preflight['training_articles']}
    selected=['LAW-TTATGTDB-2024::dieu_83','LAW-DUONGBO-2024::dieu_39']
    corpuspath=REPO/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
    corpus={r['chunk_id']:r for r in [json.loads(s) for s in corpuspath.read_text(encoding='utf8').splitlines()]}
    packets=[]
    for family in selected:
        rows=[corpus[cid] for cid in train[family]['chunk_ids']]
        packets.append({'family':family,'train_component_verified_by_split':True,
            'sources':[{'chunk_id':r['chunk_id'],'text':r['text'],'heading_chain':r.get('heading_chain'),
                        'page_start':r.get('page_start'),'page_end':r.get('page_end')} for r in rows]})
    write('packets.json',{'packets':packets,'split_manifest_sha256':preflight['source_manifest_sha256'],
        'corpus_sha256':hashlib.sha256(corpuspath.read_bytes()).hexdigest(),'packet_sha256':digest(packets)})
    authorprompt='''Source-relative feasibility pilot only, not query generation. For each supplied family enumerate DISTINCT independently answerable legal propositions. Do not inflate paraphrases or fragment a single cumulative rule. Preserve subject, conditions, exceptions, numbers. Use only supplied exact text. Assess whether more than 6 independent query slots per article could be justified, but this is only a Silver estimate, not final exception approval or whole-corpus capacity. Return JSON {"articles":[{"family":"...","propositions":[{"id":"family:p1","fact":"concrete legal fact","chunk_id":"...","quote":"exact continuous substring of that chunk text"}],"over_six_justified":true,"reason":"specific source-based reason","limitations":["..."]}]}. No training questions. Source packets:\n'''+json.dumps(packets,ensure_ascii=False)
    authored=request(authorprompt,'author')
    if not authored.get('ok'):
        write('summary.json',{'gate':'STOP_PROVIDER','author_error':authored,'usage':usage(),'train_admitted':0});return
    articles=authored.get('response',{}).get('articles');errors=[];facts=[]
    if not isinstance(articles,list):errors.append('invalid_articles')
    else:
        if {a.get('family') for a in articles if isinstance(a,dict)}!=set(selected):errors.append('article_id_mismatch')
        for article in articles:
            if not isinstance(article,dict):errors.append('invalid_article');continue
            if type(article.get('over_six_justified')) is not bool:errors.append('invalid_exception_boolean')
            props=article.get('propositions')
            if not isinstance(props,list):errors.append('invalid_propositions');continue
            allowed=set(train[article['family']]['chunk_ids'])
            for prop in props:
                if not isinstance(prop,dict) or not all(isinstance(prop.get(k),str) and prop[k] for k in ('id','fact','chunk_id','quote')):
                    errors.append('invalid_proposition');continue
                if prop['chunk_id'] not in allowed or prop['quote'] not in corpus[prop['chunk_id']]['text']:
                    errors.append('quote_or_source_invalid:'+prop['id'])
                facts.append(prop)
    write('author-validation.json',{'errors':errors,'propositions':len(facts),'reviewer':'Codex deterministic validation'})
    judgeprompt='''Independent reviewer call. Review author proposal against full supplied source. Check each proposition is distinct, legally meaningful and actually supported by exact quote with subject/conditions/exceptions; shared wording is insufficient. Assess over6exception conservatively. Return {"reviews":[{"family":"...","all_quotes_exact":true,"facts_supported":true,"distinct_units":true,"scope_complete":true,"over_six_justified":true,"reasons":["specific reasons"]}]}. Every boolean actual JSON boolean. Do not certify current law or corpus coverage. SOURCES:\n'''+json.dumps(packets,ensure_ascii=False)+'\nAUTHOR PROPOSAL:\n'+json.dumps(authored['response'],ensure_ascii=False)
    judged=request(judgeprompt,'judge')
    reviews=judged.get('response',{}).get('reviews',[]) if judged.get('ok') else []
    judgeerrors=[]
    if not isinstance(reviews,list) or {r.get('family') for r in reviews if isinstance(r,dict)}!=set(selected):judgeerrors.append('review_family_mismatch')
    else:
        for review in reviews:
            if not all(type(review.get(k)) is bool for k in ('all_quotes_exact','facts_supported','distinct_units','scope_complete','over_six_justified')):judgeerrors.append('invalid_review_boolean')
            if not isinstance(review.get('reasons'),list) or not review['reasons']:judgeerrors.append('missing_review_reasons')
    write('judge-validation.json',{'errors':judgeerrors,'reviewer':'Codex deterministic schema validation'})
    write('summary.json',{'gate':'SILVER_FEASIBILITY_PILOT_ONLY' if not errors and not judgeerrors and judged.get('ok') else 'STOP_NOT_MET_PILOT',
        'families':selected,'proposition_counts':{a['family']:len(a.get('propositions',[])) for a in articles},
        'deterministic_errors':errors,'judge_schema_errors':judgeerrors,'judge_ok':judged.get('ok'),
        'judge_article_accept_count':sum(all(r.get(k) is True for k in ('all_quotes_exact','facts_supported','distinct_units','scope_complete')) for r in reviews),
        'judge_article_reject_count':sum(not all(r.get(k) is True for k in ('all_quotes_exact','facts_supported','distinct_units','scope_complete')) for r in reviews),
        'judge_proposition_level_accept_count':None,
        'judge_review_granularity':'article-level; no individual proposition accept count was requested or inferred',
        'usage_interpretation':'Reported total_tokens; nested reasoning_tokens retained raw and not added because overlap unspecified.',
        'cap_exceptions_approved':0,'dataset_readiness_certified':False,
        'judge_reviews':reviews,'usage':usage(),'train_admitted':0,'api_provider':'9router Antigravity',
        'model':api.MODEL,'limitations':['Same model separate calls; correlated judge error possible.',
        'Pilot only two selected train articles; no all-corpus semantic capacity conclusion.',
        'No training queries generated; no cap exception approved automatically.']})


if __name__=='__main__':main()
