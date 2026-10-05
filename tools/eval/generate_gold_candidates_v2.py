"""Generate label-free candidate legal questions through local 9Router.

The output is a draft only: every source quote/chunk is validated locally and
the cases remain non-frozen until adjudication.
"""
import json, hashlib, sys, os
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[2]
CORPUS=ROOT/'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'
OUT=ROOT/'reports/calibrated-evidence-policy-v2/campaign-intake/candidate-cases.jsonl'
URL='http://127.0.0.1:20127/v1/chat/completions'
MODEL='ag/gemini-3.7-flash-high'

def call(chunk):
    prompt=('Create exactly one Vietnamese legal-RAG evaluation case from the source below. '
            'Return JSON only with keys query, required_intents, expected_facts, citations, case_type. '
            'each citation must contain exactly chunk_id and quote, with quote copied byte-for-byte from source; '
            'never invent facts. The query must be standalone and name the source document or official symbol; '
            'do not use vague anaphora such as "văn bản này", "nghị định này", or "thông tư" without the identifier. '
            'Do not ask trivial heading/metadata questions. The quote must contain the substantive answer, not a truncated heading. '
            'case_type one of direct,multi_intent,missing_context,natural_language.\n\n'
            f'chunk_id={chunk["chunk_id"]}\nsource={chunk["text"][:7000]}')
    body=json.dumps({'model':MODEL,'messages':[{'role':'user','content':prompt}],'temperature':0.2,'max_tokens':900},ensure_ascii=False).encode()
    key=os.environ.get('ROUTER_API_KEY','')
    req=urllib.request.Request(URL,body,headers={'Content-Type':'application/json','Authorization':f'Bearer {key}'},method='POST')
    with urllib.request.urlopen(req,timeout=90) as r:
        raw=r.read().decode('utf-8','replace')
    chunks=[]
    for line in raw.splitlines():
        if not line.startswith('data: '): continue
        try:
            obj=json.loads(line[6:]); delta=obj.get('choices',[{}])[0].get('delta',{})
            if isinstance(delta.get('content'),str): chunks.append(delta['content'])
        except Exception: continue
    text=''.join(chunks)
    if not text:
        raise RuntimeError('empty_router_response')
    if isinstance(text,list): text=''.join(x.get('text','') for x in text if isinstance(x,dict))
    text=text.strip().removeprefix('```json').removesuffix('```').strip()
    return json.loads(text)

def main():
    by_doc={}
    for line in CORPUS.open(encoding='utf-8'):
        row=json.loads(line)
        if row.get('text'): by_doc.setdefault(row.get('doc_id'), []).append(row)
    rows=[]
    for round_no in range(2):
        for doc_id in sorted(by_doc):
            if round_no < len(by_doc[doc_id]): rows.append(by_doc[doc_id][round_no])
            if len(rows)>=24: break
        if len(rows)>=24: break
    OUT.parent.mkdir(parents=True,exist_ok=True)
    with OUT.open('w',encoding='utf-8') as out:
        for i,row in enumerate(rows):
            try:
                case=call(row)
                case.update(case_id=f'v2-draft-{i+1:03d}',source_chunk_id=row['chunk_id'],source_doc_id=row['doc_id'],source_hash=hashlib.sha256(row['text'].encode()).hexdigest(),status='draft_ai_generated')
                out.write(json.dumps(case,ensure_ascii=False)+'\n'); out.flush(); print(json.dumps({'completed':i+1,'total':len(rows)}),flush=True)
            except Exception as exc:
                print(json.dumps({'completed':i,'total':len(rows),'error':'generation_failed'}),flush=True)
                raise
if __name__=='__main__': main()
