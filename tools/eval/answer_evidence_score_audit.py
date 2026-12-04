"""Offline citation-notation sensitivity audit, NOT a serving verifier change."""
import json
import re
from pathlib import Path
from collections import Counter
from tools.eval.proposition_shadow import read, sha, write
from tools.eval.final_grounded_shadow import verify
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer

BASE=Path('reports/source-aware-grounded90-v1')
ROOT=Path('reports/answer-evidence-v1')


def without_citation_notation(answer,cited_ids):
    # Strip only exact bracketed IDs that are already actual citations. Never
    # strip arbitrary numbers, years, symbols, locations or unadmitted IDs.
    for cid in sorted(set(cited_ids),key=len,reverse=True):
        answer=re.sub(r'\['+re.escape(cid)+r'\]', '',answer)
    return answer


def main():
    verify(BASE)
    report=read(BASE/'report.json')
    if any(sha(BASE/n)!=h for n,h in report['provider_output_pins'].items()):raise ValueError('baseline_drift')
    cases={c['id']:c for c in read(BASE/'contracts.json')}
    rows=[]
    for row in report['rows']:
        if not row['generated']:continue
        d=row['draft']; c=cases[row['id']]
        cleaned=without_citation_notation(d['answer'],d['citations'])
        result=verify_claim_aware_answer(query=c['question'],answer=cleaned,citations=d['citations'],admitted_chunks=c['admitted_chunks'])
        rows.append({'id':row['id'],'notation_removed':cleaned!=d['answer'],
            'original_verdict':row.get('hard_verifier',{}).get('verdict'),'diagnostic_verdict':result['verdict'],
            'original_issue_codes':[i['code'] for i in row.get('hard_verifier',{}).get('issues',[])],
            'diagnostic_issue_codes':[i['code'] for i in result['issues']],
            'original_answer_sha256':sha_text(d['answer']),'diagnostic_answer_sha256':sha_text(cleaned)})
    result={'shadow_only':True,'serving_changes':0,'guard_changes':0,'original_scores_unchanged':True,
        'no_gold_or_provider_calls':True,'legal_correctness_verified':False,'cases':len(rows),
        'original_passed':sum(r['original_verdict']=='passed' for r in rows),
        'diagnostic_passed':sum(r['diagnostic_verdict']=='passed' for r in rows),
        'original_issues':dict(Counter(i for r in rows for i in r['original_issue_codes'])),
        'diagnostic_issues':dict(Counter(i for r in rows for i in r['diagnostic_issue_codes'])),
        'pins':{str(p):sha(p) for p in (BASE/'report.json',BASE/'contracts.json',Path(__file__),Path('traffic_rag/runtime/legal_candidate_verifier.py'))},
        'rows':rows}
    write(ROOT,'citation-notation-audit.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('rows','pins')}))


def sha_text(text):
    import hashlib
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


if __name__=='__main__':main()
