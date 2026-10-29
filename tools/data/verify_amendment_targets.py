"""Create-only exact target locator audit; no corpus or verdict is rewritten."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1'


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode('utf-8')).hexdigest()


def norm(text):
    text=re.sub(r'<!--.*?-->',' ',text,flags=re.S)
    text=re.sub(r'[#*`\\]','',text)
    return ' '.join(text.split())


def locator(value):
    article=re.search(r'Điều\s*(\d+[a-z]?)',value,re.I)
    clause=re.search(r'khoản\s*(\d+[a-z]?)',value,re.I)
    point=re.search(r'điểm\s*([a-zđ])',value,re.I)
    return (article[1].lower() if article else None,clause[1].lower() if clause else None,point[1].lower() if point else None)


def original_article_sections(text):
    headings=list(re.finditer(r'(?m)^\s*(?:#{1,6}\s*|\*\*)?Điều\s+(\d+[a-z]?)\s*[.:]',text,re.I))
    sections=defaultdict(list)
    for i,heading in enumerate(headings):
        end=headings[i+1].start() if i+1<len(headings) else len(text)
        sections[heading[1].lower()].append(norm(text[heading.start():end]))
    return dict(sections)


def index_html(raw):
    soup=BeautifulSoup(raw,'html.parser')
    paragraphs=list(soup.select('p'))
    starts=[]
    for i,p in enumerate(paragraphs):
        for anchor in p.select('a[name]'):
            match=re.fullmatch(r'dieu_(\d+[a-z]?)',anchor.get('name',''),re.I)
            if match: starts.append((i,match[1].lower(),anchor.get_text('',strip=False)))
    result=defaultdict(list)
    for j,(start,article,heading) in enumerate(starts):
        end=starts[j+1][0] if j+1<len(starts) else len(paragraphs)
        texts=[norm(p.get_text('',strip=False)) for p in paragraphs[start:end]]
        # The final article must not inherit the appendix's numbered fields.
        cut=next((i for i,t in enumerate(texts[1:],1) if re.match(r'^PHỤ\s+LỤC\b',t,re.I)),len(texts))
        texts=texts[:cut]
        result[(article,None,None)].append({'quote':'\n'.join(texts),'heading':norm(heading),'start_paragraph':start,'end_paragraph':start+len(texts),'anchor':'dieu_'+article})
        clause=None;blocks=[]
        for offset,text in enumerate(texts[1:],1):
            c=re.match(r'^(\d+[a-z]?)\.\s',text,re.I)
            if c:
                clause=c[1].lower();blocks.append((offset,clause,None))
            else:
                p=re.match(r'^([a-zđ])\)\s',text,re.I)
                if p and clause:blocks.append((offset,clause,p[1].lower()))
        for k,(offset,c,p) in enumerate(blocks):
            if p:
                stop=blocks[k+1][0] if k+1<len(blocks) else len(texts)
            else:
                stop=next((x[0] for x in blocks[k+1:] if x[2] is None),len(texts))
            result[(article,c,p)].append({'quote':'\n'.join(texts[offset:stop]),'heading':norm(heading),
                'start_paragraph':start+offset,'end_paragraph':start+stop,
                'anchor':('diem_'+p+'_'+c+'_'+article) if p else ('khoan_'+c+'_'+article)})
    return dict(result)


def verify_target(edge,index,originals):
    target=edge['target_provisions'][0] if len(edge.get('target_provisions') or [])==1 else ''
    key=locator(target)
    answer={'edge_id':edge['edge_id'],'target_doc':edge['target_doc'],'target_provision':target,
        'locator':{'article':key[0],'clause':key[1],'point':key[2]},'operation':edge['operation'],
        'target_canonical_verified':False,'status':'blocked','reason':None,'reviewer':'Codex deterministic locator audit'}
    if not key[0] or any(x in target.lower() for x in ['phụ lục','mẫu','chương','mục ','whole instrument']):
        answer['reason']='non_article_target_requires_separate_title_appendix_form_scope_review';return answer
    if not index:
        answer['reason']='target_document_snapshot_missing';return answer
    matches=index.get(key,[])
    addition=edge['operation']=='adds' and edge.get('scope_kind')!='phrase'
    lookup=key
    if addition:
        if matches:
            answer['reason']='added_target_already_present_in_snapshot_requires_edition_review';return answer
        lookup=(key[0],key[1],None) if key[2] else (key[0],None,None)
        if not key[1] and not key[2]:
            after=re.search(r'vào\s+sau\s+Điều\s+(\d+[a-z]?)',norm(edge.get('operative_quote','')),re.I)
            if not after:
                answer['reason']='new_article_requires_explicit_insertion_neighbour_review';return answer
            lookup=(after[1].lower(),None,None)
        matches=index.get(lookup,[])
    if len(matches)!=1:
        answer['reason']='ambiguous_target_scope' if matches else 'exact_clause_or_point_not_found'
        answer['match_count']=len(matches);return answer
    passage=matches[0]
    answer.update(target_quote=passage['quote'],target_quote_sha256=sha(passage['quote']),
        heading=passage['heading'],canonical_locator=lookup,dom_binding=passage)
    context=passage
    if lookup[2]:
        parents=index.get((lookup[0],lookup[1],None),[])
        if len(parents)!=1:
            answer['reason']='point_parent_clause_ambiguous';return answer
        context=parents[0]
    normalized=norm(context['quote'])
    answer['original_binding_context_quote']=context['quote']
    answer['original_binding_context_sha256']=sha(context['quote'])
    bindings=[]
    for source in originals:
        sections=source.get('article_sections',{}).get(lookup[0],[])
        if normalized and len(sections)==1 and normalized in sections[0]:
            bindings.append({k:source[k] for k in ['doc_id','draft_path','draft_sha256','source_pdf','source_sha256']})
    answer['original_source_bindings']=bindings
    if not bindings:
        answer['reason']='web_scope_not_exactly_bound_to_original_pinned_ocr';return answer
    answer['target_canonical_verified']=True
    answer['status']='verified_addition_parent_and_absence' if addition else 'verified_exact_target_segment'
    answer['reason']='Exact locator and inherited heading resolve uniquely; selected segment matches pinned original OCR.'
    answer['edition_note']='Only the selected segment is edition-bound; this is not complete current-law or legal-effect verification.'
    return answer


def run(output):
    registry_path=BASE/'amendment-harness-v1/integrated-v5/audit/normalized-registry.json'
    manifest_path=ROOT/'reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json'
    registry=json.loads(registry_path.read_text(encoding='utf-8'))
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    originals=defaultdict(list);inputs=[]
    for source in manifest['sources']:
        path=Path(source['draft_path'])
        if sha(path.read_bytes())!=source['draft_sha256']:raise ValueError('original_draft_hash_drift')
        doc=re.sub(r'-PART\d+$','',source['doc_id'])
        original_text=path.read_text(encoding='utf-8')
        originals[doc].append({**source,'normalized':norm(original_text),
            'article_sections':original_article_sections(original_text)})
    indexes={}
    for doc in sorted({e['target_doc'] for e in registry['edges']}):
        path=BASE/'vietnamese-bodies-v3'/doc/'body.html'
        if not path.exists():continue
        raw=path.read_bytes();indexes[doc]=index_html(raw.decode('utf-8'))
        inputs.append({'doc_id':doc,'path':str(path),'sha256':sha(raw)})
    rows=[verify_target(e,indexes.get(e['target_doc']),originals[e['target_doc']]) for e in registry['edges']]
    assert len(rows)==len(registry['edges']) and len({r['edge_id'] for r in rows})==len(rows)
    summary={'schema':'amendment-target-audit-v1','edges':len(rows),
        'status_counts':dict(Counter(r['status'] for r in rows)),
        'reason_counts':dict(Counter(r['reason'] for r in rows if r['status']=='blocked')),
        'target_canonical_verified':sum(r['target_canonical_verified'] for r in rows),'admitted':False,
        'parent_registry_sha256':sha(registry_path.read_bytes()),'source_manifest_sha256':sha(manifest_path.read_bytes())}
    output.mkdir(parents=True,exist_ok=False)
    for name,data in [('targets',rows),('inputs',inputs),('summary',summary)]:
        (output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    print(json.dumps(run(args.output),ensure_ascii=False))
