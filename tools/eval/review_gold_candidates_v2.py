"""Final AI review for draft candidate cases; never freezes or promotes cases."""
import json, os, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
INP=ROOT/'reports/calibrated-evidence-policy-v2/campaign-intake/candidate-cases.jsonl'
OUT=ROOT/'reports/calibrated-evidence-policy-v2/campaign-intake/candidate-review.jsonl'
URL='http://127.0.0.1:20127/v1/chat/completions'

def call(cases):
    prompt=('Review these Vietnamese legal-RAG draft cases. Return JSON array only, one item per case_id, '
            'with keys case_id, decision (pass|revise|reject), issues (array), reason. '
            'Pass only when query is answerable from its cited exact_quote, no invented fact, intent is clear, '
            'and citation quote is sufficient. Do not rewrite cases.\nCASES:\n'+json.dumps(cases,ensure_ascii=False))
    body=json.dumps({'model':'ag/gemini-3.7-flash-high','messages':[{'role':'user','content':prompt}], 'temperature':0,'max_tokens':6000},ensure_ascii=False).encode()
    key=os.environ['ROUTER_API_KEY']
    req=urllib.request.Request(URL,body,headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    with urllib.request.urlopen(req,timeout=180) as r: raw=r.read().decode('utf-8','replace')
    text=''.join(json.loads(line[6:]).get('choices',[{}])[0].get('delta',{}).get('content','') for line in raw.splitlines() if line.startswith('data: '))
    return json.loads(text.strip().removeprefix('```json').removesuffix('```').strip())

def main():
    cases=[json.loads(x) for x in INP.open(encoding='utf8')]
    results=call([{k:v for k,v in c.items() if k not in ('source_hash',)} for c in cases])
    by={r.get('case_id'):r for r in results if isinstance(r,dict)}
    with OUT.open('w',encoding='utf8') as f:
        for c in cases:
            r=by.get(c['case_id'],{'decision':'reject','issues':['missing_review'],'reason':'No adjudication row'})
            out=dict(c,review_decision=r.get('decision'),review_issues=r.get('issues',[]),review_reason=r.get('reason',''))
            f.write(json.dumps(out,ensure_ascii=False)+'\n')
    print(json.dumps({'cases':len(cases),'review_rows':len(by),'pass':sum(by.get(c['case_id'],{}).get('decision')=='pass' for c in cases)}))
if __name__=='__main__': main()
