"""Inventory amendment scopes with exact source boundaries; never grant quota.

Root articles are distinguished from article numbers inside quoted replacement
text. Target article references are intentionally over-inclusive review hints,
not semantic effect certification or permission to remove quarantine.
"""
from __future__ import annotations
import json
import re
from pathlib import Path
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage,sha_bytes,normalized,extract_source

OUT=ROOT/'reports/missing12-relation-scopes-v1'
SOURCE=ROOT/'data/laws/unified37/v1'
ARTICLE=re.compile(r'^(?P<md>#{1,6}\s+)?Điều\s+(?P<number>\d+[a-zđ]?)\s*[.:][^\r\n]*',re.M|re.I)
FILES={
 'ND-241-2026':('ND-241-2026.md','ND-165-2024'),
 'ND-238-2026':('ND-238-2026.md','ND-168-2024'),
 'TT-105-2026-BCA':('TT-105-2026-BCA.md','TT-65-2024-BCA'),
 'TT-51-2025-BCA':('TT-51-2025-BCA.md','TT-79-2024-BCA'),
 'TT-13-2025-BCA':('TT-13-2025-BCA-P1.md',None),
 'TT-47-2024-BGTVT':('TT-47-2024-BGTVT.md',None),
}


def root_headings(text, *, markdown_only=False):
    matches=[m for m in ARTICLE.finditer(text) if not markdown_only or m.group('md')]
    numbers=[int(re.match(r'\d+',m.group('number')).group()) for m in matches]
    if not matches or any(b<=a for a,b in zip(numbers,numbers[1:])):
        raise ValueError('ambiguous_root_article_sequence')
    return matches


def extract_root_bound_units(source,text,headings):
    """Use a length-preserving parser view; persist only exact original text."""
    sentinel='\ue000'
    if sentinel in text:raise ValueError('parser_sentinel_in_source')
    approved={m.start() for m in headings}
    chars=list(text)
    for match in ARTICLE.finditer(text):
        if match.start() not in approved:
            start=match.start()+len(match.group('md') or '')
            chars[start]=sentinel
    rows=extract_source(source,''.join(chars))
    for row in rows:
        raw=text[row['char_start']:row['char_end']]
        row['raw_quote']=raw;row['quote']=normalized(raw);row['quote_sha256']=sha_bytes(raw.encode('utf-8'))
        row['unit_id']='au::'+sha_bytes(f"{source['source_id']}:{row['char_start']}:{row['char_end']}:{row['quote_sha256']}".encode())[:24]
        for key in ('heading_context','inherited_clause_context'):
            row[key]=row[key].replace(sentinel,'Đ')
        row['root_boundary_method']='source_pinned_outer_article_heading_allowlist'
    return rows


def main():
    registry=load_jsonl(ROOT/'reports/all33-coverage-v2/01-registry/source-files.jsonl')
    bypath={Path(r['markdown_path']).name:r for r in registry}
    scopes=[];units=[];checks=[];pins=[]
    for instrument,(filename,default_target) in FILES.items():
        source=bypath[filename];path=SOURCE/source['markdown_path'];raw=path.read_bytes();text=raw.decode('utf-8-sig')
        if sha_bytes(raw)!=source['markdown_sha256']:raise ValueError('source_hash_changed:'+filename)
        headings=root_headings(text,markdown_only=instrument=='TT-13-2025-BCA')
        extracted=extract_root_bound_units(source,text,headings)
        if any(text[u['char_start']:u['char_end']]!=u['raw_quote'] for u in extracted):raise ValueError('source_span_mismatch')
        units.extend(extracted);pins.append(path)
        for index,heading in enumerate(headings):
            end=headings[index+1].start() if index+1<len(headings) else len(text)
            quote=text[heading.start():end];title=heading.group()
            target=default_target
            if instrument=='TT-13-2025-BCA':
                doc=re.search(r'Thông tư số\s+(\d+)/(\d+)/TT-([A-Z]+)',title)
                if doc:target=f'TT-{int(doc.group(1))}-{doc.group(2)}-{doc.group(3)}'
            effect=bool(re.search(r'sửa đổi|bổ sung|thay thế|bãi bỏ',title,re.I))
            refs=sorted(set(re.findall(r'Điều\s+(\d+[a-zđ]?)',quote,re.I)),key=lambda v:(int(re.match(r'\d+',v).group()),v))
            scopes.append({'scope_id':instrument+'::outer_article_'+heading.group('number'),
                           'source_id':source['source_id'],'instrument_id':instrument,'source_md':source['markdown_path'],
                           'source_sha256':source['markdown_sha256'],'source_char_start':heading.start(),'source_char_end':end,
                           'source_quote_sha256':sha_bytes(quote.encode()),'exact_source_scope':quote,
                           'outer_article':heading.group('number'),'outer_heading':title,
                           'default_target_hint':target,'article_reference_hints_not_verified_targets':refs,
                           'effect_heading':effect,'localization_complete':False,'semantic_reviewed':False,
                           'status':'NEEDS_EFFECT_LOCALIZATION' if effect else 'SOURCE_CONTEXT_REVIEW_REQUIRED',
                           'authoring_authorized':False,'train_admitted':False})
        checks.append({'instrument_id':instrument,'root_articles':len(headings),'first':headings[0].group('number'),
                       'last':headings[-1].group('number'),'units':len(extracted),'source_span_errors':0,
                       'masked_nested_headings':len(list(ARTICLE.finditer(text)))-len(headings)})
    summary={'gate':'SOURCE_SCOPES_PINNED_EFFECT_REVIEW_PENDING','instruments':len(FILES),'source_scopes':len(scopes),
             'effect_heading_scopes':sum(r['effect_heading'] for r in scopes),'source_bound_units':len(units),
             'masked_nested_headings':sum(c['masked_nested_headings'] for c in checks),'authoring_authorized':0,
             'train_admissions':0,'scope_checks':checks}
    write_stage(OUT,{'source-scopes.jsonl':scopes,'root-bound-answer-units.jsonl':units,'scope-checks.jsonl':checks,'summary.json':summary},
                schema='missing12-pinned-relation-scopes-v1',inputs=[Path(__file__),ROOT/'reports/all33-coverage-v2/01-registry/manifest.json',*pins],passed=False)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
