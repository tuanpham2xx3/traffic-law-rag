"""Conservative local-reranker pair repair: dedup and evidence visibility, no training."""
import ast
import hashlib
import html
import json
from collections import Counter
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from tokenizers import Tokenizer

from tools.data.improve_synthetic_pilot import normalize

ROOT=Path('reports/synthetic-500-repair-20261025')
SOURCE=Path('reports/synthetic-500-20261025/accepted.jsonl')
CORPUS=Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')
TOKENIZER=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')


def audit_pair(tokenizer,question,passage,quotes,max_length=384):
    tokenizer.no_padding();tokenizer.no_truncation()
    original=tokenizer.encode(question,passage)
    tokenizer.enable_truncation(max_length=max_length)
    encoded=tokenizer.encode(question,passage)
    spans=[offset for seq,offset in zip(encoded.sequence_ids,encoded.offsets) if seq==1 and offset[1]>offset[0]]
    end=max((b for a,b in spans),default=0)
    checks=[]
    for quote in quotes:
        occurrences=[];start=passage.find(quote)
        while start>=0:
            occurrences.append((start,start+len(quote)));start=passage.find(quote,start+1)
        visible=any(b<=end and any(x<=a<y for x,y in spans) for a,b in occurrences)
        checks.append({'quote':quote,'visible':visible,'reason':None if visible else
                       'quote_absent_from_runtime_passage' if not occurrences else 'quote_truncated_at_384'})
    return {'untruncated_pair_tokens':len(original.ids),'encoded_pair_tokens':len(encoded.ids),
            'passage_visible_char_end':end,'quote_checks':checks,
            'all_evidence_visible':bool(checks) and all(c['visible'] for c in checks)}


def duplicate_components(size,edges):
    parent=list(range(size))
    def find(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    for a,b,_ in edges:
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    groups={}
    for i in range(size):groups.setdefault(find(i),[]).append(i)
    return list(groups.values())


def runtime_text_function():
    path=Path('traffic_rag/runtime/onnx_reranker.py')
    tree=ast.parse(path.read_text(encoding='utf-8'))
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_candidate_text')
    module=ast.Module(body=[node],type_ignores=[])
    namespace={'Any':object}
    exec(compile(module,str(path),'exec'),namespace)
    return namespace['_candidate_text']


def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    rows=[json.loads(l) for l in SOURCE.read_text(encoding='utf-8').splitlines() if l.strip()]
    corpus={c['chunk_id']:c for c in (json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip())}
    candidate_text=runtime_text_function();tokenizer=Tokenizer.from_file(str(TOKENIZER))
    vec=TfidfVectorizer(analyzer='char',ngram_range=(3,5))
    matrix=vec.fit_transform(normalize(r['case']['question']) for r in rows)
    sim=(matrix@matrix.T).toarray()
    within=[];cross=[]
    for i in range(len(rows)):
        for j in range(i+1,len(rows)):
            if sim[i,j]>=.80:
                edge=(i,j,float(sim[i,j]))
                (within if rows[i]['source']['group_id']==rows[j]['source']['group_id'] else cross).append(edge)
    audited=[]
    for r in rows:
        cid=r['source']['chunk_id'];passage=candidate_text(corpus[cid])
        checks=audit_pair(tokenizer,r['case']['question'],passage,
                          [f['quote'] for f in r['case']['required_facts']])
        audited.append({'id':r['id'],'query':r['case']['question'],'query_stage':'standalone_user_query_not_captured_runtime_query',
                        'positive_chunk_id':cid,'passage':passage,'source_group':r['source']['group_id'],
                        'topic':r['source']['topic'],'style':r['source']['kind'],
                        'required_facts':r['case']['required_facts'],'token_audit':checks,
                        'source_sha256':hashlib.sha256(passage.encode()).hexdigest(),
                        'train_admitted':False,'rejection_reasons':[]})
    for cluster in duplicate_components(len(rows),within):
        cluster.sort(key=lambda i:(not audited[i]['token_audit']['all_evidence_visible'],
                                   len(audited[i]['query'].split()),audited[i]['id']))
        keep=cluster[0]
        for i in cluster:
            audited[i]['duplicate_cluster']=audited[keep]['id']
            if i!=keep:audited[i]['rejection_reasons'].append('near_duplicate_of:'+audited[keep]['id'])
    cross_ids={i for i,j,_ in cross}|{j for i,j,_ in cross}
    for i,row in enumerate(audited):
        if not row['token_audit']['all_evidence_visible']:row['rejection_reasons'].append('required_evidence_not_visible')
        if i in cross_ids:row['rejection_reasons'].append('cross_group_near_duplicate_needs_review')
    accepted=[r for r in audited if not r['rejection_reasons']]
    quarantine=[r for r in audited if r['rejection_reasons']]
    (ROOT/'positive_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in accepted),encoding='utf-8')
    for name,data in [('quarantine.json',quarantine),('all-decisions.json',audited),
                      ('replacement_backlog.json',[{'replaces':r['id'],'topic':r['topic'],'style':r['style'],
                       'reason':r['rejection_reasons']} for r in quarantine]),
                      ('cross-group-risk.json',[{'a':rows[i]['id'],'b':rows[j]['id'],'score':score} for i,j,score in cross])]:
        (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    report={'outcome':'PASS' if len(accepted)==500 else 'STOP_NOT_MET','input':len(rows),'positive_candidates':len(accepted),
            'quarantined':len(quarantine),'required_evidence_not_visible':sum(not r['token_audit']['all_evidence_visible'] for r in audited),
            'within_group_near_pairs':len(within),'cross_group_near_pairs':len(cross),
            'removed_near_duplicates':sum(any(x.startswith('near_duplicate_of:') for x in r['rejection_reasons']) for r in audited),
            'candidate_by_topic':dict(Counter(r['topic'] for r in accepted)),
            'runtime_contract':'local _candidate_text; query passed as-is; tokenizer pair truncation max_length=384',
            'tokenizer_path':str(TOKENIZER),'tokenizer_sha256':hashlib.sha256(TOKENIZER.read_bytes()).hexdigest(),
            'runtime_source_sha256':hashlib.sha256(Path('traffic_rag/runtime/onnx_reranker.py').read_bytes()).hexdigest(),
            'input_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            'train_admitted':0,'negative_labels_created':0,
            'limitations':['Local contract only; live query and model config not captured.',
                            'Near-duplicate screening is lexical, not an exhaustive semantic audit.',
                            'Missing evidence is quarantined, not silently appended from synthetic headings.']}
    (ROOT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    cards=['<details><summary>'+html.escape(r['id']+' | '+('KEEP' if not r['rejection_reasons'] else 'QUARANTINE'))+'</summary><pre>'+html.escape(json.dumps(r,ensure_ascii=False,indent=2))+'</pre></details>' for r in audited]
    (ROOT/'review.html').write_text('<!doctype html><meta charset="utf-8"><title>Reranker dataset repair</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto}pre{white-space:pre-wrap}details{padding:12px;border:1px solid #aaa;margin:8px}</style><h1>Kiểm định cặp đầu vào reranker</h1><pre>'+html.escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre>'+''.join(cards),encoding='utf-8')
    assert len(accepted)+len(quarantine)==500
    assert all(r['token_audit']['all_evidence_visible'] for r in accepted)
    assert len({r['duplicate_cluster'] for r in accepted})==len(accepted)
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
