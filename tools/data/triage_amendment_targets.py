"""Conservative cosmetic triage and non-article scope presence evidence."""
from __future__ import annotations

import argparse
import copy
import json
import re
import unicodedata
from collections import Counter,defaultdict
from pathlib import Path

from bs4 import BeautifulSoup

from tools.data.verify_amendment_targets import BASE,ROOT,sha,norm,original_article_sections


def cosmetic_key(text):
    text=unicodedata.normalize('NFC',text)
    # Alternative Vietnamese tone placement, without changing letters or tone.
    for plain,last in [('o','a'),('o','e'),('u','y')]:
        for mark in ['\u0300','\u0301','\u0309','\u0303','\u0323']:
            text=text.replace(unicodedata.normalize('NFC',plain+mark)+last,
                plain+unicodedata.normalize('NFC',last+mark))
            text=text.replace(unicodedata.normalize('NFC',plain.upper()+mark)+last.upper(),
                plain.upper()+unicodedata.normalize('NFC',last.upper()+mark))
    # A digit separator cannot disappear and turn "1 2" into "12".
    text=re.sub(r'(?<=\d)\s+(?=\d)','␟',text)
    # Quotes around copied legal wording are display punctuation; numbers,
    # operators, commas, semicolons, negation and units remain byte-visible.
    text=re.sub(r'[“”‘’"\']','',text)
    return re.sub(r'\s+','',text)


def roman_number(value):
    value=str(value).upper()
    if value.isdigit():return int(value)
    if not re.fullmatch('[IVXLCDM]+',value):return None
    lookup={'I':1,'V':5,'X':10,'L':50,'C':100,'D':500,'M':1000}
    result=0;last=0
    for char in reversed(value):
        v=lookup[char];result+=-v if v<last else v;last=max(last,v)
    return result


def nonarticle_presence(target,raw):
    soup=BeautifulSoup(raw,'html.parser');ps=list(soup.select('p'))
    texts=[norm(p.get_text('',strip=False)) for p in ps]
    title=target.lower()
    appendix=re.search(r'Phụ\s*lục\s*([IVXLCDM]+|\d+)',target,re.I)
    form=re.search(r'Mẫu\s*(?:số\s*)?(\d+)',target,re.I)
    candidates=[]
    if appendix:
        desired=roman_number(appendix[1]);starts=[]
        for i,text in enumerate(texts):
            match=re.match(r'^Phụ\s*lục\s*([IVXLCDM]+|\d+)\b',text,re.I)
            if match:starts.append((i,roman_number(match[1])))
        selected=[i for i,n in starts if n==desired]
        for i in selected:
            end=next((j for j,n in starts if j>i),len(texts))
            if form:
                for j in range(i,end):
                    m=re.match(r'^Mẫu\s*(?:số\s*)?(\d+)\b',texts[j],re.I)
                    if m and int(m[1])==int(form[1]):candidates.append(j)
            else:candidates.append(i)
    elif form:
        candidates=[i for i,t in enumerate(texts) if (m:=re.match(r'^Mẫu\s*(?:số\s*)?(\d+)\b',t,re.I)) and int(m[1])==int(form[1])]
    elif 'tiêu đề chương' in title:
        chapter=re.search(r'Chương\s+([IVXLCDM]+)',target,re.I)
        if chapter:candidates=[i for i,t in enumerate(texts) if re.match(r'^Chương\s+'+chapter[1]+r'\b',t,re.I)]
    elif 'tiêu đề mục' in title:
        section=re.search(r'Mục\s+(\d+)',target,re.I);chapter=re.search(r'Chương\s+([IVXLCDM]+)',target,re.I)
        active=None
        for i,t in enumerate(texts):
            ch=re.match(r'^Chương\s+([IVXLCDM]+)\b',t,re.I)
            if ch:active=ch[1].upper()
            if section and chapter and active==chapter[1].upper() and re.match(r'^Mục\s+'+section[1]+r'\b',t,re.I):candidates.append(i)
    elif title=='tên nghị định':
        candidates=[i+1 for i,t in enumerate(texts[:-1]) if t.upper()=='NGHỊ ĐỊNH']
    elif title=='phần căn cứ':
        candidates=[i for i,t in enumerate(texts) if t.startswith('Căn cứ ')]
        if candidates:candidates=[candidates[0]]
    results=[]
    for i in candidates:
        paragraph=ps[i]
        results.append({'paragraph_index':i,'quote':texts[i],
            'quote_sha256':sha(texts[i]),'html_fragment':str(paragraph),'html_fragment_sha256':sha(str(paragraph)),
            'anchors':[a.get('name') for a in paragraph.select('a[name]')],
            'following_context':'\n'.join(texts[i+1:i+4])})
    return results


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    parent=BASE/'amendment-harness-v1/target-verification-v4/targets.json'
    targets=json.loads(parent.read_text(encoding='utf-8'));out=copy.deepcopy(targets)
    manifest=json.loads((ROOT/'reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json').read_text(encoding='utf-8'))
    originals=defaultdict(list)
    for src in manifest['sources']:
        path=Path(src['draft_path']);raw=path.read_bytes()
        if sha(raw)!=src['draft_sha256']:raise ValueError('source_hash_drift')
        doc=re.sub(r'-PART\d+$','',src['doc_id'])
        originals[doc].append({**src,'sections':original_article_sections(path.read_text(encoding='utf-8'))})
    triage=[];presence=[];safe_count=0
    for row in out:
        if row['reason']=='web_scope_not_exactly_bound_to_original_pinned_ocr':
            web=row['original_binding_context_quote'];article=row['canonical_locator'][0]
            candidates=[];safe=[]
            for source in originals[row['target_doc']]:
                sections=source['sections'].get(article,[])
                if len(sections)!=1:continue
                original=sections[0]
                candidate={'doc_id':source['doc_id'],'draft_path':source['draft_path'],
                    'draft_sha256':source['draft_sha256'],'source_pdf':source['source_pdf'],
                    'source_sha256':source['source_sha256'],'original_article_text':original,
                    'original_article_text_sha256':sha(original)}
                candidates.append(candidate)
                if cosmetic_key(web) in cosmetic_key(original):safe.append(candidate)
            verdict='cosmetic_equivalence_verified' if safe else 'content_or_structure_difference_unresolved'
            triage.append({'edge_id':row['edge_id'],'target_doc':row['target_doc'],'target_provision':row['target_provision'],
                'web_scope':web,'web_scope_sha256':sha(web),'normalization':'NFC+Vietnamese-tone-placement+whitespace-preserving-digit-separators+quote-style-v1',
                'original_candidates':candidates,'verdict':verdict,'reviewer':'Codex deterministic conservative equivalence'})
            if safe:
                row['target_canonical_verified']=True;row['status']='verified_cosmetic_equivalent_target_segment'
                row['reason']='Exact target/parent scope has conservative cosmetic equivalence to pinned original article.'
                row['original_source_bindings']=[{k:v for k,v in x.items() if k not in ['original_article_text','original_article_text_sha256']} for x in safe]
                safe_count+=1
        elif row['reason']=='non_article_target_requires_separate_title_appendix_form_scope_review':
            path=BASE/'vietnamese-bodies-v3'/row['target_doc']/'body.html'
            proofs=nonarticle_presence(row['target_provision'],path.read_text(encoding='utf-8')) if path.exists() else []
            proof={'edge_id':row['edge_id'],'target_doc':row['target_doc'],'target_provision':row['target_provision'],
                'status':'scope_presence_verified' if len(proofs)==1 else ('scope_presence_ambiguous' if proofs else 'scope_not_found_in_saved_html'),
                'body_path':str(path),'body_sha256':sha(path.read_bytes()) if path.exists() else None,
                'proofs':proofs,'payload_fidelity_verified':False,'target_canonical_verified':False,
                'note':'Heading/anchor presence proves location only; table/form payload fidelity and edition binding remain separate.'}
            presence.append(proof);row['nonarticle_scope_presence']=proof['status']
    args.output.mkdir(parents=True,exist_ok=False)
    summary={'parent_target_count':len(out),'diff_triaged':len(triage),'cosmetic_auto_resolved':safe_count,
        'target_canonical_verified':sum(x['target_canonical_verified'] for x in out),
        'nonarticle_presence_counts':dict(Counter(x['status'] for x in presence)),'admitted':False,
        'parent_targets_sha256':sha(parent.read_bytes()),'normalization_does_not_drop_numbers_units_negation_or_operators':True}
    for name,data in [('targets',out),('diff-triage',triage),('nonarticle-presence',presence),('summary',summary)]:
        (args.output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
