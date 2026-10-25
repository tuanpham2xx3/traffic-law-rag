"""Freeze only fully reviewed existing questions; quarantine unresolved cases."""
import hashlib
import html
import json
from collections import Counter
from tools.data.full_semantic_audit import ROOT,PARENT,adjudicate,review_matches,prepare,valid_duplicate_decision,request_cache_paths,duplicate_components
from tools.data.repair_reranker_dataset import CORPUS
from tools.data.improve_synthetic_pilot import family


def main():
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    lines=lambda p:[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines()]
    base=PARENT/'corrected-v1';manifest=read(ROOT/'input-manifest.json')
    for name,digest in manifest['files'].items():
        if hashlib.sha256((base/name).read_bytes()).hexdigest()!=digest:raise ValueError('Input changed: '+name)
    summary=read(ROOT/'summary.json');state=read(ROOT/'state.json')
    if summary['audit_coverage_gate']!='PASS':raise ValueError('Audit coverage incomplete; cannot freeze')
    questions=lines(base/'draft.jsonl');negative_map={n['id']:n for n in lines(base/'negatives.jsonl')}
    jobs,groups=prepare();jobmap={j['id']:j for j in jobs}
    if set(state['reviews'])!=set(jobmap) or set(state['duplicates'])!={g['id'] for g in groups}:raise ValueError('Expected audit ID sets do not match')
    def valid_group_raw(entry,raw):
        is_manual=raw.get('reviewer')=='Codex' and raw.get('review_type')=='manual_source_relative_duplicate_adjudication'
        matches=[g for g in raw.get('response',{}).get('groups',[]) if isinstance(g,dict) and g.get('id')==entry['packet']['id']]
        return (is_manual or (raw.get('ok') and raw.get('model')==manifest['model'])) and len(matches)==1 and matches[0]==entry['verdict']
    for job in groups:
        entry=state['duplicates'][job['id']]
        if entry['packet']!=job or not valid_group_raw(entry,read(ROOT/entry['raw'])):raise ValueError('Invalid duplicate group provenance')
    for qid,entry in state['reviews'].items():
        if not review_matches(jobmap[qid],entry,read(ROOT/entry['raw']),manifest['model']):raise ValueError('Stale or invalid review: '+qid)
    repairs_path=ROOT/'approved-fact-repairs.json';repair_state_path=ROOT/'repair-state.json'
    applied_repairs=[]
    if repairs_path.exists():
        patches={r['id']:r for r in read(repairs_path)}
        repair_reviews=read(repair_state_path)['reviews'] if repair_state_path.exists() else {}
        byid={p['id']:p for p in questions}
        for qid,entry in repair_reviews.items():
            if qid not in patches or qid not in byid:raise ValueError('Unknown repaired query')
            revised=dict(jobmap[qid]);revised['facts']=patches[qid]['required_facts']
            if any(f['quote'] not in revised['positive_visible'] for f in revised['facts']):raise ValueError('Repair quote not visible')
            if not review_matches(revised,entry,read(ROOT/entry['raw']),manifest['model']):raise ValueError('Invalid repaired review: '+qid)
            byid[qid]['required_facts']=patches[qid]['required_facts']
            state['reviews'][qid]=entry;applied_repairs.append(qid)
    duplicate_path=ROOT/'duplicate-decisions.json'
    if not duplicate_path.exists():raise ValueError('Explicit duplicate dispositions required, even if empty')
    duplicate_decisions=read(duplicate_path)
    if not isinstance(duplicate_decisions,list) or any(not valid_duplicate_decision(d,set(jobmap)) for d in duplicate_decisions):raise ValueError('Invalid duplicate disposition schema')
    removed={}
    for component in duplicate_components(duplicate_decisions):
        def quality(qid):
            decision=adjudicate(state['reviews'][qid]['packet'],state['reviews'][qid]['verdict'])
            return (not decision['positive_pass'],len(decision['negative_ids'])<2,-len(decision['negative_ids']),qid)
        keep=min(component,key=quality)
        for qid in component:
            if qid!=keep:removed[qid]={'keep':keep,'component':component,'reason':'Confirmed duplicate component; prefer semantically valid representative with more negatives, then stable ID.'}
    suggestions=read(ROOT/'duplicate-suggestions.json')
    cross_path=ROOT/'cross-state.json'
    if (ROOT/'cross-family-neighbors.json').exists():
        cross=read(cross_path);pairs=read(ROOT/'cross-family-neighbors.json')
        if set(cross['groups'])!={f'cross-{i:03}' for i in range(len(pairs))}:raise ValueError('Cross-neighbor audit incomplete')
        for groupid,entry in cross['groups'].items():
            pair=pairs[int(groupid.split('-')[1])]
            expected=[{'id':pair['a'],'query':pair['question_a'],'facts':[f['fact'] for f in pair['facts_a']]},
                      {'id':pair['b'],'query':pair['question_b'],'facts':[f['fact'] for f in pair['facts_b']]}]
            if entry['packet']!={'id':groupid,'questions':expected}:raise ValueError('Stale cross-neighbor packet')
            raw=read(ROOT/entry['raw'])
            if not valid_group_raw(entry,raw):raise ValueError('Invalid cross-neighbor provenance')
        suggestions+=read(ROOT/'cross-duplicate-suggestions.json')
    adjudicated={tuple(sorted((d['a'],d['b']))) for d in duplicate_decisions}
    if any(tuple(sorted((d['a'],d['b']))) not in adjudicated for d in suggestions):raise ValueError('Unreviewed duplicate suggestion')
    if any(d['keep'] in removed for d in removed.values()):raise ValueError('Duplicate representative cannot itself be removed')
    output=[];quarantine=[];dispositions=[];accepted_negatives=[]
    chunks={c['chunk_id']:c for c in lines(CORPUS)}
    links=read(PARENT.parent/'synthetic-500-20261025/citation-links.json')['links']
    urls={r['doc_id']:r['url'].split('#')[0] for r in links if r.get('url')}
    for p in questions:
        entry=state['reviews'][p['id']];decision=adjudicate(entry['packet'],entry['verdict'])
        reasons=[]
        if not decision['schema_valid']:reasons.append('invalid_review_schema')
        if not decision['positive_pass']:reasons.append('positive_semantic_review_failed')
        if len(decision['negative_ids'])<2:reasons.append('fewer_than_two_semantically_verified_negatives')
        if p['id'] in removed:reasons.append('semantic_duplicate_of:'+removed[p['id']]['keep'])
        d={'id':p['id'],'status':'quarantine' if reasons else 'accepted_silver',
           'reasons':reasons,'review_raw':entry['raw'],'review_prompt_sha256':entry['prompt_sha256'],
           'semantic_verdict':entry['verdict']}
        dispositions.append(d)
        if reasons:quarantine.append({'question':p,'disposition':d});continue
        row=dict(p)
        row['negative_passages']=[];row['negative_ids']=[]
        for nid in decision['negative_ids']:
            n=dict(negative_map[nid]);v=next(v for v in entry['verdict']['negatives'] if v['id']==nid)
            n['historical_judge_response']=n['judge_response'];n['verdict']=v
            n['judge_response']=entry['raw'];n['prompt_sha256']=entry['prompt_sha256'];n['reviewer']=manifest['model']
            n['required_facts']=[f['fact'] for f in row['required_facts']]
            n['fact_revision_sha256']=hashlib.sha256(json.dumps(row['required_facts'],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
            accepted_negatives.append(n);row['negative_passages'].append(n['candidate_passage']);row['negative_ids'].append(n['candidate_chunk_id'])
        row['negative_count']=len(row['negative_ids']);row['semantic_review']=d;row['edition']='semantic-audit-v1'
        row['train_admitted']=False
        c=chunks[row['positive_chunk_id']];page=c.get('page_start');url=urls.get(c['doc_id'])
        row['source_locator']={'doc_id':c['doc_id'],'page_start':page,'page_end':c.get('page_end'),
                               'pdf_url':url+'#page='+str(page) if url and page else None,
                               'verified_scope':'Copied corpus metadata; HTTP endpoint not revalidated in this audit.'}
        output.append(row)
    for name,data in [('dispositions.json',dispositions),('quarantine.json',quarantine),('effective-reviews.json',state['reviews'])]:
        (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    for name,data in [('frozen-draft.jsonl',output),('frozen-negatives.jsonl',accepted_negatives)]:
        (ROOT/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8')
    usage=Counter();failed_calls=0
    for path in request_cache_paths():
        raw=read(path);failed_calls+=not raw['ok'];usage.update({k:v for k,v in raw.get('usage',{}).items() if isinstance(v,(int,float))})
    result={'gate':'PASS_AUDIT_COMPLETE','input':len(questions),'accepted_silver':len(output),'quarantined':len(quarantine),
            'negative_pairs':len(accepted_negatives),'negative_count_distribution':dict(Counter(r['negative_count'] for r in output)),
            'accepted_topics':dict(Counter(r['topic'] for r in output)),'accepted_styles':dict(Counter(r['style'] for r in output)),
            'source_chunks':len({r['positive_chunk_id'] for r in output}),
            'source_families':len({family(r['positive_chunk_id']) for r in output}),
            'queries_without_hard_negative':[r['id'] for r in output if not any(n['query_id']==r['id'] and n['mining_kind'].startswith('hard') for n in accepted_negatives)],
            'quarantine_reasons':dict(Counter(reason for r in quarantine for reason in r['disposition']['reasons'])),
            'quarantine_primary':dict(Counter('positive_context_or_quality' if 'positive_semantic_review_failed' in r['disposition']['reasons'] else 'insufficient_negatives' if 'fewer_than_two_semantically_verified_negatives' in r['disposition']['reasons'] else 'duplicate_only' for r in quarantine)),
            'model_audit':summary,'train_ready':False,'train_admitted':0,'new_questions_generated':0,
            'fact_repair_reviews_applied':applied_repairs,
            'all_api_requests':len(request_cache_paths()),'all_failed_api_requests':failed_calls,'all_reported_usage':dict(usage),
            'limitations':['All inputs audited by LLM, not expert certification.',
                          'Within-family semantic dedup is not exhaustive global intent dedup.',
                          'Uncertain and failed cases quarantined, not forced to pass.',
                          'Validation/test and new-question generation deliberately deferred.']}
    (ROOT/'frozen-summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    cards=[];byid={p['id']:p for p in questions}
    for d in dispositions:
        p=byid[d['id']]
        c=chunks[p['positive_chunk_id']];url=urls.get(c['doc_id']);page=c.get('page_start')
        anchor='<a target="_blank" rel="noopener" href="'+html.escape(url+'#page='+str(page),quote=True)+'">PDF nguồn, trang '+str(page)+'</a>' if url and page else ''
        cards.append('<details><summary>'+html.escape(d['status']+' | '+d['id']+' | '+p['query'])+'</summary>'+anchor+'<pre>'+html.escape(json.dumps({'disposition':d,'facts':p['required_facts'],'positive':p['passage'],'judged_packet':state['reviews'][p['id']]['packet']},ensure_ascii=False,indent=2))+'</pre></details>')
    compact={k:result[k] for k in ('gate','input','accepted_silver','quarantined','negative_pairs','quarantine_primary','train_ready','new_questions_generated')}
    (ROOT/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>498 câu audit toàn bộ</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}pre{white-space:pre-wrap;line-height:1.5}details{border:1px solid #aaa;padding:12px;margin:10px}input{padding:12px;width:90%}</style><h1>Audit toàn bộ — dừng trước sinh thêm</h1><p>Nhãn Silver, chưa train. Tìm quarantine để xem lỗi.</p><p><a href="frozen-summary.json">Thông số đầy đủ</a></p><input id="s" placeholder="ID, câu hỏi, quarantine"><pre>'+html.escape(json.dumps(compact,ensure_ascii=False,indent=2))+'</pre>'+''.join(cards)+'<script>document.getElementById("s").oninput=e=>document.querySelectorAll("details").forEach(d=>d.hidden=!d.textContent.toLowerCase().includes(e.target.value.toLowerCase()))</script>',encoding='utf-8')
    files=['input-manifest.json','state.json','effective-reviews.json','duplicate-decisions.json','dispositions.json','quarantine.json','frozen-draft.jsonl','frozen-negatives.jsonl','frozen-summary.json']
    if repairs_path.exists():files.append('approved-fact-repairs.json')
    if repair_state_path.exists():files.append('repair-state.json')
    if cross_path.exists():
        files+=['cross-state.json','cross-family-neighbors.json','cross-duplicate-suggestions.json']
        files+=sorted({e['raw'] for e in cross['groups'].values()})
    files+=sorted({e['raw'] for e in state['reviews'].values()}|{e['raw'] for e in state['duplicates'].values()})
    files+= [p.name for p in request_cache_paths()]
    (ROOT/'frozen-manifest.json').write_text(json.dumps({name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files},indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
