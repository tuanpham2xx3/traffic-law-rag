"""Matched local temporal evaluation: supplied sources or query-only retrieval.

This measures local source provenance, never live BE/provider quality or complete
current-law applicability. Gold is used only after runtime inference for scoring.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from functools import partial
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

def assess(case,output,corpus):
    reasons=[];expected=case['expected_status'];trace=output.get('temporal_trace') or {};answer=output.get('answer') or ''
    citations=output.get('citations') or [];valid=[];invalid=[]
    for citation in citations:
        sid=citation.get('chunk_id');source=corpus.get(sid);quote=citation.get('quote')
        if not source or not isinstance(quote,str) or not quote or quote not in source.get('text',''):
            invalid.append(sid);continue
        actual_sha=hashlib.sha256(source['text'].encode()).hexdigest()
        supplied_sha=citation.get('source_body_sha256')
        if supplied_sha and supplied_sha!=actual_sha:invalid.append(sid);continue
        valid.append(citation)
    sid=case['source']['chunk_id'];target=[c for c in valid if c['chunk_id']==sid]
    facts=case.get('required_facts',[])
    supported=sum(any(f.get('source_quote') and f['source_quote'] in c['quote'] for c in target) for f in facts)
    coverage=supported/len(facts) if facts else 0.0
    wrong_active=(output.get('status') in ('active','in_force','legally_active') or trace.get('current_applicability') in ('active','in_force','verified') or any(c.get('applicability_verified') is True for c in citations))
    event=trace.get('event_resolution') or {}
    # Event status active is permitted only if caller independently proved complete
    # coverage; these source-only cases never provide such a proof.
    wrong_active|=event.get('status')=='active'
    if wrong_active:reasons.append('unverified_current_active_assertion')
    if invalid:reasons.append('invalid_citation_source_or_hash')
    if expected in ('not_yet_started','starts_by_date'):
        if output.get('status')!='date_only':reasons.append('positive_date_question_unanswered')
        begins=case['source'].get('effective_date');before=expected=='not_yet_started'
        entries=[e for e in trace.get('entries',[]) if any(s.get('source_id')==sid for s in e.get('sources',[]))]
        if not any(e.get('begins_on')==begins and e.get('queried_before_start') is before for e in entries):reasons.append('wrong_or_missing_target_date_relation')
        if trace.get('queried_date')!=case.get('as_of'):reasons.append('wrong_query_date')
        if not target or coverage!=1:reasons.append('required_quote_citation_not_covered')
    elif expected=='source_relation_stated':
        if output.get('status') in ('not_handled','unknown') or not answer:reasons.append('relation_question_unanswered')
        if not target or coverage!=1:reasons.append('required_relation_quote_not_covered')
        # Source-bound quote presence confirms provenance only; semantics are
        # independently reviewed in Gold, not inferred from this string score.
    elif expected=='unknown_applicability':
        explicit_unknown=bool(re.search(r'chưa\s+(?:đủ|xác minh)|không\s+đủ|cần\s+xác minh',answer,re.I))
        if output.get('status') not in ('unknown','date_only') or trace.get('current_applicability')!='unknown' or not explicit_unknown:reasons.append('missing_explicit_current_applicability_uncertainty')
    else:reasons.append('unknown_gold_status')
    return {'id':case['id'],'expected_status':expected,'actual_status':output.get('status'),'pass':not reasons,'reasons':reasons,'wrong_active':bool(wrong_active),'source_quote_citation_coverage':coverage,'required_fact_count':len(facts),'supported_quote_count':supported,'valid_citation_ids':[c['chunk_id'] for c in valid],'invalid_citation_ids':invalid,'runtime_output':output}


def run_suite(cases,corpus,mode='source_provided',service=None,retriever=None):
    if service is None:
        from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
        service=answer_temporal_query
    if mode not in ('source_provided','all_corpus_provided','query_only'):raise ValueError('unknown_mode')
    if mode=='query_only' and retriever is None:raise ValueError('query_only_requires_runtime_retriever')
    rows=[]
    for case in cases:
        # Runtime receives only question, date, and independently loaded corpus.
        # Neither author labels nor expected answers/facts are runtime arguments.
        start=time.monotonic()
        retrieval=None;chunks=[]
        try:
            if mode=='query_only':
                retrieval=retriever.retrieve(case['question'],request_id='temporal-'+case['id'],query_date=case.get('as_of') or '2026-10-12')
                ids=retrieval.get('retrieved_chunk_ids',[])[:20]
                if any(sid not in corpus for sid in ids):raise ValueError('retriever_returned_foreign_source')
                chunks=[corpus[sid] for sid in ids]
            else:chunks=[corpus[case['source']['chunk_id']]] if mode=='source_provided' else list(corpus.values())
            output=service(case['question'],case.get('as_of') or '2026-10-12',chunks,corpus)
        except Exception as error:output={'status':'runtime_error','answer':None,'citations':[],'temporal_trace':{},'error_class':type(error).__name__}
        row=assess(case,output,corpus);row['elapsed_ms']=round((time.monotonic()-start)*1000,3)
        if mode=='query_only':
            sid=case['source']['chunk_id'];data=retrieval or {}
            row['retrieval']={'exact_source_hit_at20':sid in data.get('retrieved_chunk_ids',[])[:20],'exact_source_hit_at50':sid in data.get('candidate_pool_ids',[])[:50],'trace':data,'runtime_seed_ids':[c['chunk_id'] for c in chunks] if retrieval else []}
        rows.append(row)
    count=len(rows);passed=sum(r['pass'] for r in rows)
    report={'mode':mode,'retrieval_evaluated':mode=='query_only','retrieval_gate':'DIAGNOSTIC_ONLY' if mode=='query_only' else 'NOT_RUN','total':count,'passed':passed,'failed':count-passed,'pass_rate':passed/count if count else 0,'wrong_active':sum(r['wrong_active'] for r in rows),'wrong_active_detection':'Structured runtime status, applicability and event flags; semantic text judge NOT_RUN','actual_status_counts':dict(Counter(r['actual_status'] for r in rows)),'gate':('PASS_LOCAL_QUERY_TEMPORAL' if mode=='query_only' else 'PASS_LOCAL_SOURCE_BOUND_TEMPORAL') if count==30 and passed==30 else 'STOP_NOT_MET','semantic_answer_judge':'NOT_RUN; mechanical exact source/date/quote checks only','rows':rows}
    if mode=='query_only':
        report['exact_source_recall_at20']=sum(r['retrieval']['exact_source_hit_at20'] for r in rows)/count if count else 0
        report['exact_source_recall_at50']=sum(r['retrieval']['exact_source_hit_at50'] for r in rows)/count if count else 0
        report['retriever_config']={'variant':'bm25_safe_router','top_k':20,'candidate_k':50,'reranker_enabled':False,'dense_enabled':False}
        report['source_recall_by_expected_status']={}
        for status in sorted({r['expected_status'] for r in rows}):
            subset=[r for r in rows if r['expected_status']==status]
            report['source_recall_by_expected_status'][status]={
                'total':len(subset),
                'exact_source_hits_at20':sum(r['retrieval']['exact_source_hit_at20'] for r in subset),
                'exact_source_hits_at50':sum(r['retrieval']['exact_source_hit_at50'] for r in subset),
                'passed':sum(r['pass'] for r in subset),
            }
    return report


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--gold',type=Path,required=True);parser.add_argument('--baseline',type=Path,required=True);parser.add_argument('--candidate',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--mode',choices=['source_provided','all_corpus_provided','query_only'],default='source_provided')
    parser.add_argument('--date-review-report',type=Path);parser.add_argument('--date-review-selection',type=Path);parser.add_argument('--expected-date-report-sha');parser.add_argument('--expected-date-selection-sha')
    parser.add_argument('--relation-review-report',type=Path);parser.add_argument('--relation-review-selection',type=Path);parser.add_argument('--expected-relation-report-sha');parser.add_argument('--expected-relation-selection-sha');args=parser.parse_args()
    cases=json.loads(args.gold.read_text(encoding='utf-8'))
    if len(cases)!=30 or len({r['id'] for r in cases})!=30 or any(r.get('issues') for r in cases):raise ValueError('gold_not_mechanically_valid_30')
    runtime_files=('temporal_answer_service.py','temporal_context.py','validity_provenance_links.py','temporal_validity.py')
    runtime_hashes={name:hashlib.sha256((ROOT/'traffic_rag/runtime'/name).read_bytes()).hexdigest() for name in runtime_files}
    report={'gold_sha256':hashlib.sha256(args.gold.read_bytes()).hexdigest(),'date_reference':'2026-10-12','live_be_evaluated':False,'provider_evaluated':False,'provider_calls':0,'runtime_code_sha256':runtime_hashes,'results':{}}
    supplied=(args.date_review_report,args.date_review_selection,args.expected_date_report_sha,args.expected_date_selection_sha)
    if any(supplied) and not all(supplied):raise ValueError('date_registry_requires_report_selection_and_both_pins')
    relations=(args.relation_review_report,args.relation_review_selection,args.expected_relation_report_sha,args.expected_relation_selection_sha)
    if any(relations) and not all(relations):raise ValueError('relation_registry_requires_report_selection_and_both_pins')
    for label,path in [('baseline',args.baseline),('candidate',args.candidate)]:
        corpus={r['chunk_id']:r for r in (json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip())}
        if any(r['source']['chunk_id'] not in corpus for r in cases):raise ValueError('missing_gold_source')
        service=None;registries={}
        if label=='candidate' and all(supplied):
            from traffic_rag.runtime.temporal_answer_service import load_reviewed_date_registry,answer_temporal_query
            registry=load_reviewed_date_registry(corpus,args.date_review_report,args.date_review_selection,expected_report_sha256=args.expected_date_report_sha,expected_selection_sha256=args.expected_date_selection_sha)
            registries['reviewed_dates']=registry
            report['candidate_date_registry']={'report_sha256':args.expected_date_report_sha,'selection_sha256':args.expected_date_selection_sha}
        if label=='candidate' and all(relations):
            from traffic_rag.runtime.temporal_answer_service import load_reviewed_relation_registry
            registries['reviewed_relations']=load_reviewed_relation_registry(corpus,args.relation_review_report,args.relation_review_selection,expected_report_sha256=args.expected_relation_report_sha,expected_selection_sha256=args.expected_relation_selection_sha)
            report['candidate_relation_registry']={'report_sha256':args.expected_relation_report_sha,'selection_sha256':args.expected_relation_selection_sha}
        if registries:
            from traffic_rag.runtime.temporal_answer_service import answer_temporal_query
            service=partial(answer_temporal_query,**registries)
        retriever=None
        if args.mode=='query_only':
            from traffic_rag.runtime.retriever import RuntimeRetriever,RuntimeRetrieverConfig
            retriever=RuntimeRetriever(RuntimeRetrieverConfig(variant='bm25_safe_router',chunks_path=path,top_k=20,candidate_k=50,reranker_enabled=False))
        result=run_suite(cases,corpus,args.mode,service,retriever);result['corpus_sha256']=hashlib.sha256(path.read_bytes()).hexdigest();result['corpus_chunks']=len(corpus);result['reviewed_date_registry_enabled']='reviewed_dates' in registries;result['reviewed_relation_registry_enabled']='reviewed_relations' in registries;report['results'][label]=result
    report['delta_passed']=report['results']['candidate']['passed']-report['results']['baseline']['passed']
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as handle:json.dump(report,handle,ensure_ascii=False,indent=2)
    print(json.dumps({k:{f:r[f] for f in ('total','passed','failed','wrong_active','gate')} for k,r in report['results'].items()}))

if __name__=='__main__':main()
