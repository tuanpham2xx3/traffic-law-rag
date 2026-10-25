"""Conservative audit dispositions and counts; does not change source labels."""
import hashlib
import html
import json
from collections import Counter
from tools.data.refill_reranker_500 import ROOT


def main():
    read=lambda name: json.loads((ROOT/name).read_text(encoding='utf-8'))
    positives=[json.loads(l) for l in (ROOT/'positive_candidates.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    state=read('negative-state.json'); rows=list(state['rows'].values())
    negatives=[r for r in rows if r['verified_negative']]
    vague=['s500_0105','s500_0133','s500_0134','s500_0303','s500_0316','s500_0318','s500_0319']
    duplicates={'s500_0093':'s500_0022','s500_0490':'s500_0466'}
    dispositions=[{'id':qid,'reason':'Required fact describes the topic but omits the concrete answer; repair and rejudge related labels before admission.'} for qid in vague]
    dispositions += [{'id':qid,'reason':'Known semantic duplicate of '+keep,'keep':keep} for qid,keep in duplicates.items()]
    excluded={d['id'] for d in dispositions}
    counts=Counter(r['query_id'] for r in negatives)
    hard=Counter(r['query_id'] for r in negatives if r['mining_kind'].startswith('hard'))
    full=[r for r in rows if r.get('verdict',{}).get('support')=='full']
    partial=[r for r in rows if r.get('verdict',{}).get('support')=='partial']
    uncertain=[r for r in rows if r.get('verdict',{}).get('support')=='uncertain']
    missing=[r for r in rows if not r.get('verdict')]
    for name,data in [('semantic-quarantine.json',dispositions),('additional-positive-candidates.json',full),
                      ('partial-support.json',partial),('uncertain-candidates.json',uncertain),('missing-verdicts.json',missing)]:
        (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    draft=[json.loads(l) for l in (ROOT/'train-draft.jsonl').read_text(encoding='utf-8').splitlines()]
    eligible=[r for r in draft if r['id'] not in excluded]
    (ROOT/'audited-draft.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in eligible),encoding='utf-8')
    report=dict(scope='Steps 1-2 only; no new questions, training or deployment',
                gate='STOP_NOT_MET_500_SEMANTIC_ACCEPTANCE',input_queries=len(positives),
                mechanical_positive_gate=read('positive-integrity.json')['positive_set_gate'],
                mechanical_negative_gate=read('negative-integrity.json')['integrity_gate'],
                queries_min2=sum(counts[p['id']]>=2 for p in positives),negative_pairs=len(negatives),
                negative_kinds=dict(Counter(r['mining_kind'] for r in negatives)),
                negative_count_distribution=dict(Counter(counts[p['id']] for p in positives)),
                queries_without_hard_negative=[p['id'] for p in positives if not hard[p['id']]],
                full_candidates=len(full),partial_candidates=len(partial),uncertain_candidates=len(uncertain),
                missing_verdicts=len(missing),unlabeled=len(rows)-len(negatives),
                semantic_quarantine=len(excluded),provisional_draft_rows=len(eligible),
                coverage=read('positive-integrity.json'),api_usage=read('negative-summary.json')['usage'],
                manual_pairs=len(read('codex-negative-adjudication.json')['packets']),
                train_ready=False,train_admitted=0,
                limitations=['Semantic review is targeted, not an exhaustive expert review of all 500 answers.',
                             'Lexical dedup below 0.80 does not prove independent intents.',
                             'Full/partial are judge suggestions, not newly admitted positive labels.',
                             'Candidate pool is diagnostic TF-IDF, not production retrieval.',
                             'Validation/test deferred; no model training permitted.'])
    (ROOT/'step12-summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cards=[]
    byid={d['id']:d for d in dispositions}
    for p in positives:
        label='QUARANTINE' if p['id'] in excluded else 'PROVISIONAL'
        body=json.dumps({'disposition':byid.get(p['id']), 'positive':p,
                         'candidates':[r for r in rows if r['query_id']==p['id']]},ensure_ascii=False,indent=2)
        cards.append('<details><summary>'+html.escape(f"{label} | {p['id']} | {counts[p['id']]} negatives | {p['query']}")+'</summary><pre>'+html.escape(body)+'</pre></details>')
    (ROOT/'step12-review.html').write_text('<!doctype html><meta charset="utf-8"><title>Audit 500 câu</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}pre{white-space:pre-wrap;line-height:1.5}details{padding:12px;border:1px solid #aaa;margin:10px}input{padding:12px;width:90%}</style><h1>500 câu — audit nhãn, chưa train</h1><p>491 provisional không đồng nghĩa 491 câu được chuyên gia duyệt. 9 câu quarantine; không admission train.</p><p><a href="review.html">Positive và PDF nguồn</a> · <a href="negative-review.html">Negative audit</a></p><input id="s" placeholder="Tìm ID, QUARANTINE, câu hỏi"><pre>'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre>'+''.join(cards)+'<script>document.getElementById("s").oninput=e=>document.querySelectorAll("details").forEach(d=>d.hidden=!d.textContent.toLowerCase().includes(e.target.value.toLowerCase()))</script>',encoding='utf-8')
    manifest={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in ['positive_candidates.jsonl','verified-negatives.jsonl','audited-draft.jsonl','semantic-quarantine.json','step12-summary.json']}
    (ROOT/'step12-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('coverage','limitations')},ensure_ascii=False))


if __name__=='__main__': main()
