"""Source-image checked ND184 Article21 -> ND135 amendment observations."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

from tools.data.tvpl_html_to_text import legal_html_to_text

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1'


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode('utf-8')).hexdigest()


def canonical_articles(path):
    soup=BeautifulSoup(path.read_text(encoding='utf-8'),'html.parser')
    for anchor in soup.select('a[name]'):
        if re.fullmatch(r'dieu_\d+',anchor['name']):anchor.insert_before('@@ARTICLE:'+anchor['name']+'@@')
    parts=re.split(r'@@ARTICLE:(dieu_\d+)@@',legal_html_to_text(str(soup)))
    return {parts[i]:parts[i+1] for i in range(1,len(parts),2)}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    body_path=BASE/'vietnamese-bodies-v3/ND-184-2025/body.html'
    parts=canonical_articles(body_path);article=parts['dieu_21']
    pdf=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/nd-184-2025/184-nd.signed.pdf'
    markers=list(re.finditer(r'(?m)^([1-5])\.\s*(?:Sửa đổi|Bãi bỏ)',article))
    assert [match[1] for match in markers]==['1','2','3','4','5']
    clauses={int(match[1]):article[match.start():markers[index+1].start() if index+1<len(markers) else len(article)] for index,match in enumerate(markers)}
    rows=[]
    effective_quote='1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025.'
    temporal_image=BASE/'bca/relation-page-images/ND-184-2025-PART1-p46.png'
    def add(source,quote,target,operation,scope,pages,removed_phrase=None):
        assert quote in article
        images=[BASE/f'bca/numeric-source-review-v1/ND-184-2025-p{page}.png' for page in pages]
        row={'source_doc':'ND-184-2025','source_provision':source,'source_edition':'original',
            'target_doc':'ND-135-2021','target_edition':'as_amended_by_ND-38-2024',
            'target_edition_note':'Article21 heading explicitly identifies ND135 as amended by ND38/2024; target canonical edition/source remains to be independently bound.',
            'target_provisions':[target],'operation':operation,'scope_kind':scope,
            'operative_quote':quote,'operative_quote_sha256':sha(quote),'physical_pages':pages,
            'evidence':{'mode':'source_image','snapshot_path':str(pdf),'snapshot_sha256':sha(pdf.read_bytes()),
                'reviewed_images':[{'physical_page':page,'path':str(path),'sha256':sha(path.read_bytes())} for page,path in zip(pages,images)],
                'quote_origin':'Pinned TVPL body fragment; checked visually against official signed PDF physical pages34-36.'},
            'reviewer':'Codex','review_provenance':'official_source_image_plus_tvpl_quote',
            'effective_from':'2025-07-01','effective_quote':effective_quote,
            'temporal':{'source_provision':'Điều28(1)','physical_pages':[46],
                'reviewed_image':{'path':str(temporal_image),'sha256':sha(temporal_image.read_bytes())},
                'date_scope_note':'Điều28(2) sunset concerns only Điều2; no 2027 sunset is inferred for Điều21.',
                'authority_conflict_rule':'Điều28(3) gives this decree priority for conflicting authority provisions while those provisions remain effective.'},
            'verdict':'verified_scope','block_reason':None,'target_canonical_verified':False,
            'source_group':None,'split':'unassigned','closure_complete':False,'admitted':False,
            'marker_candidate':'ND-184-2025:34'}
        if removed_phrase:row['removed_phrase']=removed_phrase
        row['edge_id']='nd184a21_'+sha(json.dumps([source,target,operation,scope,sha(quote)],ensure_ascii=False))[:24]
        rows.append(row)
    add('Điều21/khoản1',clauses[1],'điểm b khoản 2 Điều 9','amends','provision',[34])
    add('Điều21/khoản2',clauses[2],'khoản 2 Điều 12','amends','provision',[34,35,36])
    add('Điều21/khoản3',clauses[3],'khoản 2 Điều 15','amends','provision',[36])
    four=clauses[4]
    submatches=list(re.finditer(r'(?m)^([abcd])\)\s*Sửa đổi',four))
    assert [match[1] for match in submatches]==list('abcd')
    targets=['điểm a khoản 3 Điều 18','điểm a khoản 4 Điều 18','điểm c khoản 5 Điều 18','điểm c khoản 6 Điều 18']
    for index,(match,target) in enumerate(zip(submatches,targets)):
        quote=four[match.start():submatches[index+1].start() if index+1<len(submatches) else len(four)]
        add(f'Điều21/khoản4/điểm{match[1]}',quote,target,'amends','provision',[36])
    five=clauses[5];a=re.search(r'(?m)^a\)\s*Bỏ cụm từ',five);b=re.search(r'(?m)^b\)\s*Bãi bỏ',five)
    assert a and b
    phrasequote=five[a.start():b.start()]
    for target in ['điểm đ khoản 2 Điều 9','điểm g khoản 5 Điều 18','điểm b khoản 9 Điều 18']:
        add('Điều21/khoản5/điểma',phrasequote,target,'repeals','phrase',[36],', Thanh tra Nông nghiệp và Phát triển nông thôn')
    repealquote=five[b.start():]
    repeals=[f'điểm {point} khoản 2 Điều 9' for point in ['c','h','i','k','l','m']]
    repeals += [f'điểm {point} khoản {clause} Điều 18' for point,clause in [('b',1),('b',2),('b',5),('b',6),('d',7),('b',8),('d',8),('g',8),('h',8),('a',9)]]
    for target in repeals:add('Điều21/khoản5/điểmb',repealquote,target,'repeals','provision',[36])
    assert len(rows)==26 and len({row['edge_id'] for row in rows})==26
    queue=[{'source_doc':'ND-135-2021','task':'target_edition_canonical_source_binding','reason':'Need original/as-amended ND38 source context to verify exact targets independently.'},
        {'source_doc':'ND-135-2021','task':'incoming_outgoing_relation_closure','reason':'ND38 prior amendment and any subsequent effects must be included before current-law closure.'},
        {'source_doc':'ND-184-2025','task':'gold_split_component_rebuild','reason':'26 new observations require integration against current Gold/split registry.'}]
    summary={'schema':'nd184-article21-source-wave-v1','edges':len(rows),'source_scope_verified':len(rows),
        'operations':dict(Counter(row['operation'] for row in rows)),'source_pages':[34,35,36],
        'effective_from':'2025-07-01','target_edition':'as_amended_by_ND-38-2024',
        'all_quotes_exact_in_pinned_article':True,'target_canonical_verified':False,'full_closure':False,'admitted':False}
    args.output.mkdir(parents=True,exist_ok=False)
    for name,data in [('edges',rows),('queue',queue),('summary',summary),('source-packet',{'article21':article,'article21_sha256':sha(article),
        'article28':re.split(r'\bNơi nhận\s*:',parts['dieu_28'],maxsplit=1)[0],
        'body_html_path':str(body_path),'body_html_sha256':sha(body_path.read_bytes()),
        'official_pdf_path':str(pdf),'official_pdf_sha256':sha(pdf.read_bytes()),'reviewer':'Codex'})]:
        (args.output/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
