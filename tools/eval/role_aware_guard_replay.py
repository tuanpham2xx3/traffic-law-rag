"""Immutable offline before/after; frozen90 answers, zero API/Gold tuning."""
import json
from collections import Counter
from pathlib import Path
from tools.eval.proposition_shadow import read,write,sha
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
from traffic_rag.runtime import role_aware_numeric_guard as guard

ROOT=Path('reports/role-aware-guard-v1/replay90')
CONTRACTS=Path('reports/answer-evidence-v1/candidate/contracts.json')
REPORT=Path('reports/answer-evidence-v1/recovery-v1/report.json')


def main():
    if ROOT.exists():raise ValueError('immutable_run_exists')
    rows=read(REPORT)['rows'];cases={c['id']:c for c in read(CONTRACTS)}
    if len(rows)!=90 or len(cases)!=90:raise ValueError('scope')
    paths=[CONTRACTS,REPORT,Path(__file__),Path(guard.__file__),
           Path('traffic_rag/runtime/legal_candidate_gate.py'),
           Path('traffic_rag/runtime/legal_candidate_verifier.py'),
           ROOT.parent/'PLAN.md']
    ROOT.mkdir(parents=True)
    write(ROOT,'manifest.json',{'promoted':False,'provider_calls':0,
        'pins':{str(p):sha(p) for p in paths}})
    results=[]
    for row in rows:
        cid=row['id'];c=cases[cid];d=row['draft']
        before=verify_claim_aware_answer(query=c['question'],answer=d['answer'],citations=d['citations'],admitted_chunks=c['admitted_chunks'])
        if before!=row['hard_verifier']:raise ValueError('original_guard_parity_failed:'+cid)
        after=guard.apply_numeric_roles(before,answer=d['answer'],citations=d['citations'],admitted_chunks=c['admitted_chunks'])
        results.append({'id':cid,'before':before,'after':after,
                        'answer_sha256':guard_digest(d['answer']),'citation_ids':d['citations']})
    result={'promoted':False,'provider_calls':0,'total':90,'original_guard_parity':True,
        'before_passed':sum(r['before']['verdict']=='passed' for r in results),
        'after_passed':sum(r['after']['verdict']=='passed' for r in results),
        'numeric_issues_before':sum(any(i['code']==guard.NUMBER_CODE for i in r['before']['issues']) for r in results),
        'numeric_issues_after':sum(any(i['code']==guard.NUMBER_CODE for i in r['after']['issues']) for r in results),
        'new_rejections':sum(r['before']['verdict']=='passed' and r['after']['verdict']!='passed' for r in results),
        'remaining_codes':dict(Counter(i['code'] for r in results for i in r['after']['issues'])),
        'answers_and_citations_unchanged':True,'rows':results}
    write(ROOT,'report.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False))


def guard_digest(answer):
    import hashlib
    return hashlib.sha256(answer.encode('utf-8')).hexdigest()


if __name__=='__main__':main()
