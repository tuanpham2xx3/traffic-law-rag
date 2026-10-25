"""Independent artifact/invariant audit; no API calls and no admission to training."""
import hashlib
import html
import json
from collections import Counter
from pathlib import Path

from tools.data.improve_synthetic_pilot import CHECKS, family, gold_inventory, normalize
from tools.data.synthetic_500 import ROOT, fingerprint, schema_errors, tt13_roots
from tools.data.pilot_synthetic_questions import CORPUS


def main():
    state=json.loads((ROOT/'state.json').read_text(encoding='utf-8'))
    summary=json.loads((ROOT/'summary.json').read_text(encoding='utf-8'))
    manifest=json.loads((ROOT/'split-manifest.json').read_text(encoding='utf-8'))
    accepted=[json.loads(l) for l in (ROOT/'accepted.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    corpus=[json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip()]
    by_id={c['chunk_id']:c for c in corpus}
    roots=tt13_roots(corpus)
    gold,heldout,inputs=gold_inventory()
    exact_gold={normalize(g['question']) for g in gold}
    group_by_id={g['id']:g for g in manifest['groups']}
    errors=[]
    if manifest['corpus_sha256']!=hashlib.sha256(CORPUS.read_bytes()).hexdigest():errors.append('corpus_changed')
    if manifest['gold_inputs']!=inputs:errors.append('gold_inputs_changed')
    if len(accepted)!=summary['accepted']:errors.append('summary_count_mismatch')
    if len({r['id'] for r in accepted})!=len(accepted):errors.append('duplicate_ids')
    if len({normalize(r['case']['question']) for r in accepted})!=len(accepted):errors.append('duplicate_questions')
    for row in accepted:
        s=row['source'];cid=s['chunk_id'];raw=by_id[cid]
        failures=schema_errors(row['case'],s)
        if failures:errors.append({'id':row['id'],'schema':failures})
        if s['body_sha256']!=hashlib.sha256(raw['text'].encode()).hexdigest():errors.append({'id':row['id'],'error':'body_hash_mismatch'})
        if s['text'][s['body_start']:]!=raw['text']:errors.append({'id':row['id'],'error':'body_not_original'})
        if family(cid) in heldout:errors.append({'id':row['id'],'error':'gold_family_overlap'})
        if normalize(row['case']['question']) in exact_gold:errors.append({'id':row['id'],'error':'exact_gold_overlap'})
        if group_by_id[s['group_id']]['split']!='train':errors.append({'id':row['id'],'error':'heldout_source_used'})
        if s['doc_id']=='TT-13-2025-BCA-P1' and roots[cid] not in {6,7,9,10,11,12}:errors.append({'id':row['id'],'error':'tt13_not_road_scope'})
        if row.get('train_admitted') is not False:errors.append({'id':row['id'],'error':'unexpected_training_admission'})
        if not all(row['review'].get(k) is True for k in CHECKS+('distinct_from_gold',)):errors.append({'id':row['id'],'error':'judge_not_passed'})
        if any(state['rows'][row['id']].get(k)!=row.get(k) for k in ('source','case','review','accepted')):
            errors.append({'id':row['id'],'error':'state_export_mismatch'})
    source_counts=Counter(r['source']['chunk_id'] for r in accepted)
    family_counts=Counter(r['source']['family'] for r in accepted)
    if max(source_counts.values(),default=0)>3:errors.append('source_reuse_cap_exceeded')
    if max(family_counts.values(),default=0)>8:errors.append('family_reuse_cap_exceeded')
    family_splits={}
    for g in manifest['groups']:
        for f in g['families']:
            if f in family_splits and family_splits[f]!=g['split']:errors.append('family_crosses_splits')
            family_splits[f]=g['split']
    if summary['outcome']=='PASS' and Counter(r['source']['topic'] for r in accepted)!=manifest['quotas']:
        errors.append('quota_mismatch')
    if summary['outcome']=='PASS' and len(accepted)!=500:errors.append('false_completion')
    # Keep both active pipeline accounting and every on-disk response, including
    # artifacts from the interrupted canary. Neither proves canceled upstream cost.
    response_files=sorted(list(ROOT.glob('author-*.json'))+list(ROOT.glob('judge-*.json')))
    usage=Counter()
    for p in response_files:
        d=json.loads(p.read_text(encoding='utf-8'))
        usage.update({k:v for k,v in d.get('usage',{}).items() if isinstance(v,(int,float))})
    report={'artifact_gate':'PASS' if not errors else 'FAIL',
            'audit_stage':'in_progress_observation' if summary['outcome']=='RUNNING' else 'final',
            'errors':errors,'accepted':len(accepted),
            'source_chunks':len(source_counts),'article_families':len(family_counts),
            'source_groups':len({r['source']['group_id'] for r in accepted}),
            'max_questions_per_chunk':max(source_counts.values(),default=0),
            'max_questions_per_article':max(family_counts.values(),default=0),
            'response_artifacts':len(response_files),'reported_usage_all_response_artifacts':dict(usage),
            'cost_accounting_limit':'Canceled upstream requests with no saved response are not included; totals are a lower bound.',
            'known_semantic_limit':'Invariant audit does not certify every legal interpretation or every possible semantic duplicate.',
            'accepted_sha256':hashlib.sha256((ROOT/'accepted.jsonl').read_bytes()).hexdigest()}
    # The locked corpus stores source_md, not source_pdf. Resolve document URLs
    # through the existing same-corpus PDF audit instead of inventing file paths.
    pdf_root=Path('reports/current-law-v1/bounded-demo-pdf-audit-final')
    links=[]
    if (pdf_root/'manifest.json').exists() and (pdf_root/'citation-pdf-audit.json').exists():
        prior=json.loads((pdf_root/'manifest.json').read_text(encoding='utf-8'))
        if prior['corpus_sha256']==manifest['corpus_sha256']:
            pdfs=json.loads((pdf_root/'citation-pdf-audit.json').read_text(encoding='utf-8'))
            urls={r['doc_id']:r['pdf_url'] for r in pdfs['citations'] if r.get('pdf_url')}
            for row in accepted:
                s=row['source'];url=urls.get(s['doc_id'])
                links.append({'id':row['id'],'doc_id':s['doc_id'],'chunk_id':s['chunk_id'],
                              'source_md':by_id[s['chunk_id']].get('source_md'),
                              'page_start':s['page_start'],'page_end':s.get('page_end'),
                              'url':url+'#page='+str(s['page_start']) if url else None})
    (ROOT/'citation-links.json').write_text(json.dumps({'provenance':str(pdf_root),
         'network_rechecked_in_this_campaign':False,'links':links},ensure_ascii=False,indent=2),encoding='utf-8')
    report['citation_links_resolved']=sum(bool(r['url']) for r in links)
    if summary['outcome']!='RUNNING':
        refs={r['id']:r for r in links};cards=[]
        for row in accepted:
            label=row['id']+' | '+row['source']['topic']+' | '+row['source']['kind']
            url=refs.get(row['id'],{}).get('url')
            link='<a target="_blank" rel="noopener noreferrer" href="'+html.escape(url,quote=True)+'">Mở PDF đúng trang</a>' if url else 'Chưa ánh xạ PDF'
            cards.append('<details><summary>'+html.escape(label)+'</summary>'+link+'<pre>'+html.escape(json.dumps(row,ensure_ascii=False,indent=2))+'</pre></details>')
        (ROOT/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>Silver 500 review</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto;padding:16px}pre{white-space:pre-wrap;line-height:1.6}details{border:1px solid #aaa;padding:15px;margin:8px 0}summary{cursor:pointer}input{padding:12px;width:95%;margin:12px 0}</style><h1>Silver 500 — chưa đưa vào train</h1><pre>'+html.escape(json.dumps(summary,ensure_ascii=False,indent=2))+'</pre><p>Link PDF từ audit cùng snapshot; chưa kiểm tra lại mạng ở lượt này. Quarantine xem quarantine.json.</p><input id="search" placeholder="Tìm câu hỏi, chủ đề hoặc mã văn bản"><section id="cards">'+''.join(cards)+'</section><script>document.getElementById("search").addEventListener("input",e=>{const q=e.target.value.toLocaleLowerCase();document.querySelectorAll("details").forEach(d=>{d.hidden=!d.textContent.toLocaleLowerCase().includes(q)})})</script>',encoding='utf-8')
    (ROOT/'integrity-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))
    if errors:raise SystemExit(1)


if __name__=='__main__':main()
