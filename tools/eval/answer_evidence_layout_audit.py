"""Offline ordered-list ordinal sensitivity, never modifies answers or guards."""
import json
import re
from pathlib import Path
from collections import Counter
from tools.eval.proposition_shadow import read,sha,write
from tools.eval.answer_evidence_score_audit import BASE,ROOT,without_citation_notation,sha_text
from tools.eval.final_grounded_shadow import verify
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


def without_sequential_layout_ordinals(text):
    matches=list(re.finditer(r'(?m)^[ \t]*(\d{1,2})[.)][ \t]+(?=\S)',text))
    if len(matches)<2 or [int(m[1]) for m in matches]!=list(range(1,len(matches)+1)):
        return text
    for m in reversed(matches): text=text[:m.start()]+text[m.end():]
    return text


def main():
    verify(BASE)
    report=read(BASE/'report.json')
    if any(sha(BASE/n)!=h for n,h in report['provider_output_pins'].items()):raise ValueError('baseline_drift')
    cases={c['id']:c for c in read(BASE/'contracts.json')};rows=[]
    for row in report['rows']:
        if not row['generated']:continue
        d=row['draft'];c=cases[row['id']]
        text=without_sequential_layout_ordinals(without_citation_notation(d['answer'],d['citations']))
        v=verify_claim_aware_answer(query=c['question'],answer=text,citations=d['citations'],admitted_chunks=c['admitted_chunks'])
        rows.append({'id':row['id'],'layout_changed':text!=d['answer'],
            'original_verdict':row.get('hard_verifier',{}).get('verdict'),'diagnostic_verdict':v['verdict'],
            'original_issues':[i['code'] for i in row.get('hard_verifier',{}).get('issues',[])],
            'diagnostic_issues':[i['code'] for i in v['issues']],
            'original_sha256':sha_text(d['answer']),'diagnostic_sha256':sha_text(text)})
    r={'shadow_only':True,'serving_changes':0,'guard_changes':0,'original_scores_unchanged':True,
       'legal_correctness_verified':False,'cases':len(rows),'provider_calls':0,
       'original_passed':sum(x['original_verdict']=='passed' for x in rows),
       'diagnostic_passed':sum(x['diagnostic_verdict']=='passed' for x in rows),
       'changed':sum(x['layout_changed'] for x in rows),
       'diagnostic_issue_counts':dict(Counter(i for x in rows for i in x['diagnostic_issues'])),
       'rows':rows,'pins':{str(p):sha(p) for p in (BASE/'report.json',Path(__file__))}}
    write(ROOT,'ordered-layout-audit.json',r)
    print(json.dumps({k:v for k,v in r.items() if k not in ('rows','pins')}))


if __name__=='__main__':main()
