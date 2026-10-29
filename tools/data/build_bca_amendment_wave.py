"""Create source-bound BCA atomic observations; never admission or closure."""
import hashlib
import json
import re
from pathlib import Path

import fitz
from bs4 import BeautifulSoup
from tvpl_html_to_text import legal_html_to_text

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1'
OUT = BASE / 'amendment-harness-v1/bca-wave-v3'


def sha(value):
    return hashlib.sha256(value).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    parent = BASE / 'bca/relation-review-v1.json'
    reviewed = json.loads(parent.read_text(encoding='utf-8'))['relations']
    edges = []
    sources = {}
    def register(doc, path, quote=None, pages=None):
        path = Path(path)
        pdf = fitz.open(path)
        texts = [{'physical_page': i + 1, 'text': p.get_text()} for i, p in enumerate(pdf)]
        text_path = OUT / (doc + '.pages.json')
        text_path.write_text(json.dumps(texts, ensure_ascii=False, indent=2), encoding='utf-8')
        sources[doc] = {'snapshot_path': str(path), 'snapshot_sha256': sha(path.read_bytes()),
                        'page_count': len(pdf), 'page_text_path': str(text_path),
                        'page_text_sha256': sha(text_path.read_bytes())}
        return pdf
    register('ND-184-2025', reviewed[0]['official_pdf'])
    register('ND-236-2026', reviewed[1]['official_pdf'])
    pdf13 = register('TT-13-2025-BCA', BASE / 'bca/TT-13-2025-BCA/official-pdf-response-system-tls.bin')
    pdf108 = register('TT-108-2026-BCA', BASE / 'bca/TT-108-2026-BCA/official-pdf-response-system-tls.bin')

    def add(doc, provision, target_doc, target, operation, scope, quote, pages, effective, temporal, *, verified=True, reason=None):
        identity = [doc, provision, target_doc, target, operation, sha(quote.encode())]
        row = {'edge_id': 'bca_' + sha(json.dumps(identity, ensure_ascii=False).encode())[:24],
               'source_doc': doc, 'source_provision': provision, 'source_edition': 'original',
               'target_doc': target_doc, 'target_provisions': [target], 'target_edition': 'original',
               'operation': operation, 'scope_kind': scope, 'operative_quote': quote,
               'operative_quote_sha256': sha(quote.encode()), 'physical_pages': pages,
               'evidence': {**sources[doc], 'mode': 'source_image' if doc.startswith('ND-') else 'pdf_text'},
               'reviewer': 'Codex', 'review_provenance': 'previous_source_image_review_plus_atomic_scope_review' if doc.startswith('ND-') else 'official_pdf_text_review',
               'effective_from': effective, 'temporal': temporal,
               'verdict': 'verified_scope' if verified else 'blocked', 'block_reason': reason,
               'closure_complete': False, 'source_group': None, 'split': 'unassigned', 'admitted': False}
        edges.append(row)

    q184 = reviewed[0]['operative_quote']
    clauses184 = re.split(r'(?m)^(?=[1-7]\. )', q184)
    c184 = {int(s[0]): s for s in clauses184 if re.match(r'[1-7]\. ', s)}
    temporal184 = {'effective_quote': '1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2025.',
                   'effective_source_provision': 'Điều28(1)', 'physical_pages': [46],
                   'source_image_path': str(BASE / 'bca/relation-page-images/ND-184-2025-PART1-p46.png'),
                   'source_image_sha256': sha((BASE / 'bca/relation-page-images/ND-184-2025-PART1-p46.png').read_bytes()),
                   'exception_note': 'Điều28(2) expiry is limited to Điều2; not a general 2027 expiry for Điều27.'}
    for n, targets in {1:['Điều7/title'],2:['Điều7/khoản2'],3:['Điều10/khoản3/điểma','Điều10/khoản3/điểmb'],4:['Điều12/khoản2'],5:['Điều27/khoản2']}.items():
        for target in targets:
            add('ND-184-2025',f'Điều27/khoản{n}','ND-151-2024',target,'amends','provision',c184[n],[45,46], '2025-07-01',temporal184)
    for target in ['Điều11/khoản8/điểmg','Điều12/khoản1/điểmb','Điều33/khoản3/điểma','Điều33/khoản4/điểmb','Điều36/khoản1/điểmd','Điều36/khoản2/điểmb','Điều36/khoản5','Điều36/khoản6','Điều25/khoản1']:
        add('ND-184-2025','Điều27/khoản6','ND-151-2024',target,'replaces','phrase',c184[6],[46],'2025-07-01',temporal184)
    for target,scope in [('Điều6/khoản1','phrase'),('Điều6/khoản3','provision'),('Điều8','provision')]:
        add('ND-184-2025','Điều27/khoản7','ND-151-2024',target,'repeals',scope,c184[7],[46],'2025-07-01',temporal184)

    q236 = reviewed[1]['operative_quote']
    c236 = {int(s[0]): s for s in re.split(r'(?m)^(?=[1-6]\. )', q236) if re.match(r'[1-6]\. ', s)}
    temporal236 = {'effective_quote':'1. Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2026.',
                   'effective_source_provision':'Điều18(1)', 'physical_pages':[14],
                   'source_image_path':str(BASE/'bca/relation-page-images/ND-236-2026-PART1-p14.png'),
                   'source_image_sha256':sha((BASE/'bca/relation-page-images/ND-236-2026-PART1-p14.png').read_bytes()),
                   'delayed_effect_exceptions':[{'source_provision':'Điều2/khoản2 database clauses','effective_from':'2027-07-01'}, {'source_provision':'Điều12 online submission clauses','effective_from':'2027-07-01'}],
                   'transition':{'source_provision':'Điều17','physical_pages':[14], 'conditions':['Dossiers received/postmarked before commencement follow law effective when received.','Removed procedures: notify and return dossier on request.','Previously issued military priority-signal permits inconsistent with new rules must be withdrawn and reissued.']}}
    for n,targets,op,scope in [(1,['Điều1/khoản4','Điều27'],'adds','phrase'),(2,['Điều19/khoản2/điểmb'],'adds','phrase'),(3,['Điều11/khoản8/title'],'repeals','phrase'),(4,['Điều11/khoản7','Điều12/khoản3','Điều17/khoản4','Điều18','Điều25/khoản1','Điều25/khoản3','Điều25/khoản6'],'repeals','provision')]:
        for target in targets:
            add('ND-236-2026',f'Điều16/khoản{n}','ND-151-2024',target,op,scope,c236[n],[13],'2026-07-01',temporal236)
    for target in ['Điều27/khoản3','Điều27/khoản4']:
        add('ND-236-2026','Điều16/khoản5','ND-184-2025',target,'repeals','provision',c236[5],[13],'2026-07-01',temporal236)
    for appendix in ['I','II','III','IV']:
        add('ND-236-2026','Điều16/khoản6','ND-151-2024','Phụ lục '+appendix,'replaces','appendix',c236[6],[14],'2026-07-01',temporal236,verified=False,reason='Operative replacement verified; replacement appendix/table content not yet verified.')

    # Complete outgoing ND236 discovery packet. Each precise target comes from
    # the operative heading/body; verification against physical source images
    # remains explicitly pending for Articles1-15.
    body_path=BASE/'vietnamese-bodies-v3/ND-236-2026/body.html'
    soup=BeautifulSoup(body_path.read_text(encoding='utf-8'),'html.parser')
    for a in soup.select('a[name]'):
        if re.fullmatch(r'dieu_\d+|khoan_\d+_\d+',a.get('name','')):
            a.insert_before('@@'+a['name']+'@@')
    parts=re.split(r'@@(dieu_\d+|khoan_\d+_\d+)@@',legal_html_to_text(str(soup)))
    chunks=dict(zip(parts[1::2],parts[2::2]))
    simple={1:('9',['khoản1']),5:('14',['khoản1']),6:('17',['khoản2','khoản3']),8:('21',['khoản1','khoản2','khoản3']),10:('23',['khoản1','khoản2']),12:('25a',['']),13:('33',['']),14:('33a',[''])}
    compound={2:('10',{1:['khoản1','khoản2'],2:['khoản3/điểma','khoản3/điểmb','khoản3/điểmc','khoản3/điểmd']}),3:('11',{1:['khoản1'],2:['khoản6'],3:['khoản8/điểmg'],4:['khoản13'],5:['khoản14','khoản15','khoản16']}),4:('12',{1:['khoản1/điểmb','khoản1/điểmc'],2:['khoản2/điểma'],3:['khoản4/điểmc'],4:['khoản10','khoản11','khoản12']}),7:('20',{1:['khoản1'],2:['khoản3']}),9:('22',{1:['khoản1'],2:['khoản2/điểmb']}),11:('25',{1:['khoản2'],2:['khoản4'],3:['khoản5/điểmd']}),15:('35',{1:['khoản2'],2:['khoản4']})}
    def candidate(article, clause, target, op, quote):
        add('ND-236-2026',f'Điều{article}'+(f'/khoản{clause}' if clause else ''),'ND-151-2024',target,op,'provision',quote,[],'2026-07-01',temporal236,verified=False,reason='TVPL full operative clause reviewed; official source image/page and target edition binding pending.')
        edges[-1]['evidence'].update(tvpl_body_path=str(body_path),tvpl_body_sha256=sha(body_path.read_bytes()),tvpl_fragment_sha256=sha(quote.encode()))
        edges[-1]['review_provenance']='tvpl_operative_clause_candidate'
        # Article18(2) delays only named database parts of Article2(2).
        if article==2 and clause==2:
            edges[-1]['temporal']={**temporal236,'edge_schedule_status':'requires_subclause_split_for_2027_database_exception'}
        if article==12:
            edges[-1]['temporal']={**temporal236,'edge_schedule_status':'requires_online_submission_phrase_split_for_2027_exception'}
    for article,(target_article,targets) in simple.items():
        for target in targets:
            candidate(article,None,'Điều'+target_article+('/'+target if target else ''),'adds' if article in (12,14) else 'amends',chunks['dieu_'+str(article)])
    for article,(target_article,clauses) in compound.items():
        for clause,targets in clauses.items():
            quote=chunks[f'khoan_{clause}_{article}']
            op='adds' if (article==3 and clause==5) or (article==4 and clause in (3,4)) else 'amends'
            for target in targets:
                candidate(article,clause,'Điều'+target_article+'/'+target,op,quote)
    packet={'source_html_path':str(body_path),'source_html_sha256':sha(body_path.read_bytes()),'fragments':chunks,'temporal_reviewed_source_image':temporal236}
    (OUT/'ND-236-2026-operative-packet.json').write_text(json.dumps(packet,ensure_ascii=False,indent=2),encoding='utf-8')

    def pdf_clause(pdf, start_page, end_page, start, end):
        raw='\n'.join(pdf[i-1].get_text() for i in range(start_page,end_page+1))
        a=raw.index(start); b=raw.index(end,a) if end else len(raw)
        return raw[a:b]
    q13=pdf_clause(pdf13,23,26,'Điều 11.','Điều 12.')
    t13=pdf_clause(pdf13,29,29,'1. Thông tư này có hiệu lực','2. Cục trưởng')
    # Split only unquoted top-level clauses. PDF extracted text has each item
    # starting at a line boundary; quote body b/c points remain inside a clause.
    clauses13={int(s[0]):s for s in re.split(r'(?m)^(?=[1-8]\. )',q13) if re.match(r'[1-8]\. ',s)}
    targets13={1:['Điều24/khoản1/điểmb','Điều24/khoản1/điểmc'],2:['Điều29/khoản1/điểmb'],3:['Điều30/khoản1/điểma'],4:['Điều30/khoản2/điểmc'],5:['Điều24/khoản2','Điều24/khoản3','Điều24/khoản4','Điều24/khoản5','Điều25/khoản5'],6:['Điều6/khoản4','Điều7/khoản3/điểma','Điều10/khoản3','Điều10/khoản4'],7:['Điều25/khoản1/điểmc','Điều29/khoản1/điểmc'],8:['Mẫu01','Mẫu02','Mẫu03','Mẫu05']}
    for n,targets in targets13.items():
        if n == 5:
            # PDF text may place a point marker on a dedicated line; match the
            # complete literal extracted sequence instead of inventing a quote.
            for point, target_list in [('a',['Điều24/khoản2']),('b',['Điều24/khoản3','Điều24/khoản4','Điều24/khoản5','Điều25/khoản5']),('c',['Điều24/khoản2']),('d',['Điều24/khoản3','Điều24/khoản4','Điều24/khoản5'])]:
                start=clauses13[5].index(point+')')
                following=[clauses13[5].find(p+')',start+2) for p in ['a','b','c','d']]
                ends=[position for position in following if position>=0]
                quote=clauses13[5][start:min(ends) if ends else len(clauses13[5])]
                for target in target_list:
                    add('TT-13-2025-BCA',f'Điều11/khoản5/điểm{point}','TT-73-2024-BCA',target,'replaces','phrase',quote,[25],'2025-03-01',{'effective_quote':t13,'effective_source_provision':'Điều14(1)','physical_pages':[29]})
            continue
        if n not in clauses13: raise ValueError('missing TT13 clause '+str(n))
        for target in targets:
            scope='appendix' if n==8 else 'phrase' if n in (5,6) else 'provision'
            op='replaces' if n in (5,8) else 'repeals' if n in (6,7) else 'amends'
            add('TT-13-2025-BCA',f'Điều11/khoản{n}','TT-73-2024-BCA',target,op,scope,clauses13[n],[23,24,25,26],'2025-03-01',{'effective_quote':t13,'effective_source_provision':'Điều14(1)','physical_pages':[29]},verified=n!=8,reason='Replacement form layout/content not verified.' if n==8 else None)
    q108=pdf_clause(pdf108,37,37,'6. Thông tư số 12/2025/TT-BCA','Điều 42.')
    transition108=pdf_clause(pdf108,37,37,'Điều 42.','Điều 43.')
    exceptions=['Điều4/khoản1','Điều4/khoản2','Điều4/khoản3','Phụ lục II','Phụ lục III']
    exceptions += [f'Phụ lục {p}/mục {section}' for p in ['IV','V','VI'] for section in ['A','C']]
    exceptions += [f'Phụ lục {p}/mục D/mẫu số {m}' for p in ['IV','V','VI'] for m in ['01','02','03']]
    temporal108={'effective_quote':pdf_clause(pdf108,36,36,'1. Thông tư này có hiệu lực',None),'effective_source_provision':'Điều41(1)','physical_pages':[36,37], 'exceptions':exceptions,'exception_until_inclusive':'2027-02-28','transition':{'quote':transition108,'condition':'Previously passed test results retained; absent/failed contents retaken under TT12 until 2027-03-01, then TT108.'},'delayed_schedule':[{'provision':'Điều4(4) theory/in-shape/on-road','effective_from':'2027-03-01'},{'provision':'Điều4(4) test2 and appendixI','effective_from':'2028-01-01'},{'provision':'A1/A simulated-scenario system','effective_from':'2028-01-01'},{'provision':'electronic examiner card','effective_from':'2027-07-01'},{'provision':'identity recognition appendicesI-V','effective_from':'2027-01-01'}]}
    add('TT-108-2026-BCA','Điều41/khoản6','TT-12-2025-BCA','whole instrument except expressly retained provisions','repeals','whole_instrument',q108,[37],'2026-07-01',temporal108)
    payload={'schema':'bca-atomic-amendment-observations-v1','parent':{'path':str(parent),'sha256':sha(parent.read_bytes())},'sources':sources,'edges':edges,'closure_complete':False,'admitted':False,'remaining_queue':['ND236 Articles1-15 official image/page and target edition verification; temporal exception phrase split','Incoming/outgoing discovery closure across all BCA markers','Gold/source group/split impact','Appendix/form layout/content verification']}
    (OUT/'edges.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    counts={'edges':len(edges),'verified_scope':sum(e['verdict']=='verified_scope' for e in edges),'blocked':sum(e['verdict']=='blocked' for e in edges),'admitted':0,'tt108_retained_exception_units':len(exceptions)}
    (OUT/'summary.json').write_text(json.dumps(counts,indent=2),encoding='utf-8')
    print(counts)


if __name__=='__main__':main()
