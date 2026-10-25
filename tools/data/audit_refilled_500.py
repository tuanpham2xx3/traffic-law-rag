"""Verify and render the refilled positive set; does not create negative labels."""
import hashlib
import html
import json
from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer

from tools.data.refill_reranker_500 import ROOT
from tools.data.repair_reranker_dataset import CORPUS,TOKENIZER,audit_pair,runtime_text_function
from tools.data.improve_synthetic_pilot import family,gold_inventory,normalize


def main():
    rows=[json.loads(l) for l in (ROOT/'positive_candidates.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    chunks={r['chunk_id']:r for r in (json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip())}
    token=Tokenizer.from_file(str(TOKENIZER));text=runtime_text_function();errors=[]
    gold,heldout,_=gold_inventory();goldq={normalize(g['question']) for g in gold}
    for r in rows:
        passage=text(chunks[r['positive_chunk_id']])
        if r['passage']!=passage:errors.append({'id':r['id'],'error':'passage_not_runtime_text'})
        check=audit_pair(token,r['query'],passage,[f['quote'] for f in r['required_facts']])
        if not check['all_evidence_visible']:errors.append({'id':r['id'],'error':'evidence_not_visible'})
        if family(r['positive_chunk_id']) in heldout or normalize(r['query']) in goldq:
            errors.append({'id':r['id'],'error':'gold_overlap'})
        if r['train_admitted'] is not False:errors.append({'id':r['id'],'error':'unexpected_train_admission'})
    if len(rows)!=500:errors.append({'error':'not_500','count':len(rows)})
    if len({r['id'] for r in rows})!=len(rows):errors.append({'error':'duplicate_id'})
    mat=TfidfVectorizer(analyzer='char',ngram_range=(3,5)).fit_transform(normalize(r['query']) for r in rows)
    sims=(mat@mat.T).toarray()
    neighbors=[{'a':rows[i]['id'],'b':rows[j]['id'],'score':round(float(sims[i,j]),4)}
               for i in range(len(rows)) for j in range(i+1,len(rows)) if sims[i,j]>=.80]
    if neighbors:errors.append({'error':'near_duplicate_pairs','count':len(neighbors)})
    counts=Counter(r['positive_chunk_id'] for r in rows)
    fam=Counter(family(r['positive_chunk_id']) for r in rows)
    if max(counts.values(),default=0)>3 or max(fam.values(),default=0)>8:errors.append({'error':'source_cap_exceeded'})
    report={'positive_set_gate':'PASS' if not errors else 'FAIL','count':len(rows),'errors':errors,
            'near_pairs_ge_080':neighbors,'source_chunks':len(counts),'source_families':len(fam),
            'max_per_source':max(counts.values(),default=0),'max_per_family':max(fam.values(),default=0),
            'topics':dict(Counter(r['topic'] for r in rows)),'styles':dict(Counter(r['style'] for r in rows)),
            'sha256':hashlib.sha256((ROOT/'positive_candidates.jsonl').read_bytes()).hexdigest(),
            'tokenizer_sha256':hashlib.sha256(TOKENIZER.read_bytes()).hexdigest(),
            'train_ready':False,'live_verified':False,
            'scope':'Mechanical positive audit only; semantic dispositions in step12-summary.json override admission.',
            'limitations':'Source-relative Silver; no exhaustive semantic certification. Live normalized query and independent validation/test pending. See negative-integrity.json for negative labels.'}
    (ROOT/'positive-integrity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    links_path=ROOT.parent/'synthetic-500-20261025/citation-links.json'
    links=json.loads(links_path.read_text(encoding='utf-8'))['links']
    urls={r['doc_id']:r['url'].split('#')[0] for r in links if r.get('url')}
    cards=[]
    for r in rows:
        c=chunks[r['positive_chunk_id']];url=urls.get(c['doc_id'],'')+'#page='+str(c.get('page_start',1))
        cards.append('<details><summary>'+html.escape(r['id']+' | '+r['topic']+' | '+r['style'])+'</summary><a target="_blank" rel="noopener" href="'+html.escape(url,quote=True)+'">PDF nguồn</a><pre>'+html.escape(json.dumps(r,ensure_ascii=False,indent=2))+'</pre></details>')
    (ROOT/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>500 positives đã sửa</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}pre{white-space:pre-wrap;line-height:1.5}details{border:1px solid #aaa;padding:14px;margin:8px}input{padding:12px;width:90%}</style><h1>500 positive candidates — chưa train</h1><pre>'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre><input id="search" placeholder="Tìm câu hỏi, mã, chủ đề">'+''.join(cards)+'<script>document.getElementById("search").oninput=e=>document.querySelectorAll("details").forEach(d=>d.hidden=!d.textContent.toLocaleLowerCase().includes(e.target.value.toLocaleLowerCase()))</script>',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
