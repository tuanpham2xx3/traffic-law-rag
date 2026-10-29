"""Create-only ND218/ND220 operative packets and conservative atomic edges."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1'
OUT = BASE / 'amendment-harness-v1/nd-wave-v3'


def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def articles(text):
    # Only the source's top-level headings; quoted replacement headings use “.
    matches = list(re.finditer(r'(?m)^Điều (\d+)\.[^\n]*', text))
    return {int(m[1]): text[m.start():matches[i+1].start() if i+1 < len(matches) else text.index('TM. CHÍNH PHỦ', m.start())] for i,m in enumerate(matches)}


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    packets=[]; edges=[]; unresolved=[]; temporal=[]; inputs=[]
    for doc, target, last in [('ND-218-2026','ND-158-2024',39),('ND-220-2026','ND-67-2023',10)]:
        folder=BASE/'nd'/('official-'+doc)
        txtpath=folder/'official-text.txt'; pdfpath=folder/'official.docx'
        text=txtpath.read_text(encoding='utf-8'); parts=articles(text)
        assert set(parts)==set(range(1,last+1))
        inputs.append({'doc_id':doc,'snapshot_path':str(pdfpath),'snapshot_sha256':sha(pdfpath.read_bytes()),'text_path':str(txtpath),'text_bytes_sha256':sha(txtpath.read_bytes()),'text_utf8_sha256':sha(text),'edition':'original','reviewer':'Codex'})
        effective=re.search(r'(?m)^1\. Nghị định này có hiệu lực thi hành[^\n]*',parts[last])[0]
        date='2026-08-10' if doc=='ND-218-2026' else '2026-07-01'
        transition=parts[last][parts[last].index('5. Điều khoản chuyển tiếp'):] if last==39 else '\n'.join(parts[last].splitlines()[2:])
        temporal.append({'doc_id':doc,'effective_from':date,'effective_quote':effective,'effective_quote_sha256':sha(effective),'effective_source_provision':f'Điều {last} khoản 1','transition_quote':transition,'transition_quote_sha256':sha(transition),'source_text_sha256':sha(text),'reviewer':'Codex','physical_pages':None,'page_note':'DOCX paragraph binding; physical PDF pages not established.'})

        def edge(article, provision, quote, operation, scope, dest, exact=True, destination=target, extra=None):
            assert quote in text
            start=text.index(quote)
            row={'source_doc':doc,'source_provision':f'Điều {article}'+(' '+provision if provision else ''),'source_edition':'original','operation':operation,'scope_kind':scope,'operative_quote':quote,'operative_quote_sha256':sha(quote),'source_text_start':start,'source_text_end':start+len(quote),'target_doc':destination,'target_edition':'original','target_provisions':[dest] if exact else [],'target_description':dest,'target_canonical_verified':False,'effective_from':date,'effective_quote':effective,'transition':{'quote':transition,'condition':'Apply source transition clause to previously issued documents/dossiers/contracts and its stated exceptions.'},'evidence':{'mode':'text_snapshot','snapshot_path':str(pdfpath),'snapshot_sha256':sha(pdfpath.read_bytes()),'text_path':str(txtpath),'text_sha256':sha(text),'text_hash_mode':'utf8_text'},'reviewer':'Codex','review_provenance':'official_source_text','verdict':'verified_scope' if exact else 'blocked','block_reason':None if exact else 'Exact target expansion requires review; candidate kept with full operative quote.','physical_pages':[],'physical_page_note':'DOCX text; PDF physical pages unbound.','closure_complete':False,'admitted':False,'source_group':None,'split':'unassigned','table_verified':False}
            if extra: row.update(extra)
            if scope=='phrase' and operation=='replaces':
                terms=re.findall(r'[“"]([^”"]+)[”"]',quote)
                if len(terms)>=2:
                    # ND218 Article38(2) has target text between from/to terms;
                    # this list still contains only the two quoted terms.
                    row['replacement_term_from']=terms[0]
                    row['replacement_term_to']=terms[-1]
            if operation=='adds':
                position=re.search(r'(?:vào sau|vào)\s+([^\n:]+?)\s+như sau',quote)
                row['insert_position_source_text']=position[0] if position else None
                row['insert_position_note']='Use exact source locator; no artificial renumbering.'
            row['edge_id']='ndrel_'+sha(json.dumps([doc,row['source_provision'],operation,destination,dest,sha(quote)],ensure_ascii=False))[:24]
            edges.append(row)

        for n,piece in parts.items():
            packets.append({'doc_id':doc,'article':n,'quote':piece,'quote_sha256':sha(piece),'source_text_sha256':sha(text),'kind':'temporal' if n==last else 'operative'})

        if doc=='ND-220-2026':
            # Exact target expansion reviewed against every operative clause.
            for n,dest in [(1,'Điều 32'),(2,'Điều 33'),(5,'Điều 38')]:
                edge(n,'',parts[n],'amends','provision',dest)
            for dest in ['điểm m khoản 2 Điều 34','điểm n khoản 2 Điều 34']:
                edge(3,'',parts[3],'amends','provision',dest)
            directives=list(re.finditer(r'(?m)^([1-4])\. (?:Sửa đổi|Bổ sung)[^\n]*',parts[4]))
            targets={1:['điểm a khoản 1 Điều 37','điểm b khoản 1 Điều 37'],2:['khoản 2 Điều 37'],3:['khoản 2a Điều 37'],4:['điểm d khoản 1 Điều 37']}
            for i,m in enumerate(directives):
                q=parts[4][m.start():directives[i+1].start() if i+1<len(directives) else len(parts[4])]
                for dest in targets[int(m[1])]:edge(4,'khoản '+m[1],q,'adds' if int(m[1])==3 else 'amends','provision',dest)
            for dest in ['khoản 3 Điều 45','khoản 4 Điều 45']:edge(6,'',parts[6],'adds','provision',dest)
            edge(7,'',parts[7],'adds','provision','khoản 3 Điều 58')
            for clause,dest in [(1,'Phụ lục III'),(2,'Mẫu số 3 Phụ lục X')]:
                q=re.search(rf'(?m)^\s*{clause}\. Thay thế[^\n]*',parts[8])[0]
                edge(8,'khoản '+str(clause),q,'replaces','appendix',dest,extra={'verdict':'blocked','block_reason':'Replacement relation verified; appendix/table structure needs source-layout verification.'})
            targetlists={
                1:['khoản 5 Điều 3','Điều 5','điểm a khoản 1 Điều 7','điểm đ khoản 2 Điều 10','khoản 2 Điều 12','điểm a khoản 6 Điều 12','khoản 5 Điều 13','Điều 41','khoản 1 Điều 43','điểm đ khoản 2 Điều 43','khoản 1 Điều 46','khoản 3 Điều 46','khoản 4 Điều 46','khoản 3 Điều 47','Điều 54','Điều 55','khoản 1 Điều 56','điểm d khoản 2 Điều 56','Điều 57','khoản 1 Điều 58','Điều 59','Điều 60','tiêu đề Mục 4 Chương IV'],
                2:['tên Nghị định','khoản 1 Điều 1','khoản 3 Điều 1','khoản 3 Điều 2','khoản 5 Điều 2','điểm b khoản 5 Điều 3','điểm c khoản 5 Điều 4','điểm b khoản 6 Điều 4','Điều 63','điểm a khoản 2 Điều 75','Phụ lục VIII','Phụ lục IX','Phụ lục X','tiêu đề Chương IV'],
                3:['tiêu đề Mục 2 Chương IV','Điều 41','Điều 44','khoản 1 Điều 45','Điều 47','Phụ lục IV'],
                4:['điểm a khoản 3 Điều 40','điểm a khoản 5 Điều 47','điểm a khoản 5 Điều 60']}
            for c,targets in targetlists.items():
                q=re.search(rf'(?m)^{c}\. Thay thế[^\n]*',parts[9])[0]
                for dest in targets:
                    edge(9,'khoản '+str(c),q,'replaces','phrase',dest)
        else:
            # Per-article/operative-clause extraction. Ambiguous target lists are
            # explicitly blocked instead of silently collapsed into one target.
            for n in range(1,38):
                piece=parts[n]; heading=piece.splitlines()[0]
                article_nums=re.findall(r'Điều (\d+)',heading)
                targetarticle=article_nums[-1] if len(article_nums)>1 else None
                ds=list(re.finditer(r'(?m)^(\d+)\. (Sửa đổi|Bổ sung)[^\n]*',piece))
                if not ds:
                    targetphrase=re.sub(r'^Điều \d+\.\s*(?:Sửa đổi, bổ sung|Sửa đổi|Bổ sung)\s*','',heading).split(' như sau')[0]
                    exact=not any(x in targetphrase for x in ['một số',' và '])
                    edge(n,'',piece,'adds' if 'Bổ sung' in heading else 'amends','appendix' if 'Phụ lục' in heading else 'provision',targetphrase,exact)
                    continue
                for i,m in enumerate(ds):
                    q=piece[m.start():ds[i+1].start() if i+1<len(ds) else len(piece)]
                    directive=m[0]
                    phrase=re.sub(r'^\d+\.\s*(?:Sửa đổi, bổ sung|Sửa đổi|Bổ sung)\s*','',directive).split(' như sau')[0]
                    phrase=phrase.replace(' vào sau ', ' after ').replace(' vào ', ' ')
                    dest=phrase if 'Điều ' in phrase else phrase+' Điều '+str(targetarticle)
                    exact=not any(x in phrase for x in [' và ','một số','after'])
                    nested={
                        (8,5): [('amends','điểm b khoản 7 Điều 21'),('amends','điểm d khoản 7 Điều 21')],
                        (8,6): [('amends','điểm a khoản 8 Điều 21'),('adds','điểm c khoản 8 Điều 21')],
                        (9,5): [('amends','điểm a khoản 6 Điều 22'),('amends','điểm b khoản 6 Điều 22')],
                    }.get((n,int(m[1])))
                    if nested:
                        for op,dest in nested: edge(n,'khoản '+m[1],q,op,'provision',dest)
                        continue
                    edge(n,'khoản '+m[1],q,'adds' if m[2]=='Bổ sung' else 'amends','provision',dest,exact)
            # Complex term replacement inventories remain exact quoted packets
            # until target parsing/canonical source checks are completed.
            phrase_targets={
                1:['phần căn cứ','điểm b khoản 3 Điều 4','khoản 1 Điều 22','điểm b khoản 2 Điều 22','điểm c khoản 2 Điều 22','điểm a khoản 4 Điều 22','điểm c khoản 4 Điều 22','khoản 5 Điều 22','điểm c khoản 8 Điều 22','tên Điều 64','khoản 2 Điều 65','khoản 2 Điều 67','khoản 1 Điều 69','khoản 2 Điều 69','khoản 2 Điều 70','khoản 3 Điều 70','điểm k khoản 1 Điều 73','khoản 2 Điều 73','Phụ lục III','Phụ lục V','Mẫu số 02 Phụ lục VII','Mẫu số 04 Phụ lục VII','Mẫu số 03 Phụ lục IX','Mẫu số 04 Phụ lục IX','Mẫu số 06 Phụ lục XI','Mẫu số 10 Phụ lục XI','Mẫu số 12 Phụ lục XI','Mẫu số 13 Phụ lục XI','Mẫu số 03 Phụ lục XII','Mẫu số 06 Phụ lục XII','Mẫu số 07 Phụ lục XII','Mẫu số 14 Phụ lục XII'],
                2:['Mẫu số 08 Phụ lục XI','Mẫu số 14 Phụ lục XI','Mẫu số 13 Phụ lục XII'],
                3:['khoản 3 Điều 4','khoản 6 Điều 4','khoản 3 Điều 5','khoản 7 Điều 6','khoản 10 Điều 7','điểm c khoản 5 Điều 12','điểm b khoản 6 Điều 12','khoản 8 Điều 12','khoản 2 Điều 19','điểm a khoản 1 Điều 21','điểm a khoản 3 Điều 21','điểm b khoản 7 Điều 21','điểm d khoản 7 Điều 21','khoản 8 Điều 21','khoản 2 Điều 22','khoản 4 Điều 22','khoản 5 Điều 22','khoản 6 Điều 22','khoản 8 Điều 22','điểm b khoản 2 Điều 23','khoản 6 Điều 23','khoản 9 Điều 23','khoản 11 Điều 23','khoản 12 Điều 23','khoản 2 Điều 34','khoản 2 Điều 39','khoản 5 Điều 40','khoản 6 Điều 40','khoản 2 Điều 42','khoản 3 Điều 43','điểm b khoản 4 Điều 45','điểm c khoản 5 Điều 45','khoản 6 Điều 45','khoản 3 Điều 46','điểm b khoản 4 Điều 46','khoản 3 Điều 47','khoản 2 Điều 49','điểm b khoản 3 Điều 50','khoản 3 Điều 51','khoản 4 Điều 53','khoản 2 Điều 55','khoản 5 Điều 59','khoản 6 Điều 59','khoản 2 Điều 61','khoản 2 Điều 65','khoản 8 Điều 76','Phụ lục I','Phụ lục III','Phụ lục IV','Phụ lục V','Mẫu số 05 Phụ lục VIII','Mẫu số 08 Phụ lục IX','Mẫu số 11 Phụ lục IX','Mẫu số 03 Phụ lục XI','Mẫu số 07 Phụ lục XI','Mẫu số 08 Phụ lục XII','Mẫu số 04 Phụ lục XIII'],
                8:['khoản 8 Điều 12','khoản 2 Điều 13','khoản 2 Điều 14','khoản 2 Điều 16','cụm từ Thanh tra đường bộ tại khoản 3 Điều 17','khoản 3 Điều 20','khoản 3 Điều 21','khoản 4 Điều 40','khoản 7 Điều 43','khoản 7 Điều 56','khoản 4 Điều 59','khoản 7 Điều 62','khoản 1 Điều 63','cụm từ Bộ Thông tin và Truyền thông tại khoản 2 Điều 67','Điều 68','Điều 72','điểm d khoản 1 Điều 73','Mẫu số 9 Phụ lục IX','Mẫu số 11 Phụ lục XI','Mẫu số 12 Phụ lục XII','cụm từ Ghi chú tại Mẫu số 04 Phụ lục XIII','cụm từ vận tải hàng hóa bằng công-ten-nơ tại Mẫu số 02 Phụ lục XI','cụm từ vận tải hàng hóa bằng công-ten-nơ tại Mẫu số 02 Phụ lục XII'],
            }
            for c in [1,2,3,5,6,7,8]:
                q=re.search(rf'(?m)^{c}\. (?:Thay thế|Bãi bỏ)[^\n]*',parts[38])[0]
                if c in [5,6,7]:
                    dest={5:'khoản 2 Điều 65',6:'tên Điều 69',7:'khoản 5 Điều 64'}[c]
                    edge(38,'khoản '+str(c),q,'replaces','phrase',dest)
                else:
                    for dest in phrase_targets[c]:
                        scope='phrase' if c!=8 or dest.startswith('cụm từ') else ('appendix' if 'Mẫu' in dest else 'provision')
                        edge(38,'khoản '+str(c),q,'repeals' if c==8 else 'replaces',scope,dest)
            appendix_targets={
                'a':('I',[], 'I'),
                'b':('VII',['01','02','03','05'],'II'),
                'c':('VIII',['01','02','03','06'],'III'),
                'd':('IX',['01','02','05','06','10','12','13'],'IV'),
                'đ':('X',['01','02','10','11','12','13','14','15','16'],'V'),
                'e':('XI',['01','04','05','07','08','09','10','12','13','14','15'],'VI'),
                'g':('XII',['01','03','04','05','08','09','10','11','13','14','15','16'],'VII'),
            }
            for m in re.finditer(r'(?m)^([a-zđ])\) Thay thế[^\n]*',parts[38]):
                old,forms,new=appendix_targets[m[1]]
                for form in forms or [None]:
                    dest=(f'Mẫu số {form} ' if form else '')+'Phụ lục '+old
                    replacement=(f'Mẫu số {form} ' if form else '')+'Phụ lục '+new
                    edge(38,'khoản 4 điểm '+m[1],m[0],'replaces','appendix',dest,extra={'replacement_provision':replacement,'verdict':'blocked','block_reason':'Replacement relation verified; appendix/form layout needs source-layout verification.'})
            q=re.search(r'(?m)^2\. Bãi bỏ[^\n]*',parts[39])[0]
            for dest in ['Điều 31','điểm c khoản 1 Điều 46','Mẫu số 15 Phụ lục IV']:
                edge(39,'khoản 2',q,'repeals','appendix' if 'Mẫu' in dest else 'provision',dest,destination='ND-144-2025')
        unresolved.extend([{'doc_id':doc,'task':'incoming_reverse_search','reason':'Full reverse relation discovery not completed.'},{'doc_id':doc,'task':'target_canonical_and_gold_split','reason':'Target edition/source-group/Gold registry requires integration.'}])
    assert len({e['edge_id'] for e in edges})==len(edges)
    assert all(len(e['target_provisions'])==1 for e in edges)
    assert not any('None' in e['target_provisions'][0] or 'after' in e['target_provisions'][0] or 'multi-target' in e['target_provisions'][0] for e in edges)
    summary={'documents':2,'article_packets':len(packets),'edges':len(edges),'verified_scope':sum(e['verdict']=='verified_scope' for e in edges),'blocked':sum(e['verdict']=='blocked' for e in edges),'all_quotes_exact':True,'all_targets_atomic':True,'full_closure':False,'admitted':False,'operations':dict(Counter(e['operation'] for e in edges)),'limitations':['Target provisions not yet canonical-source verified.','50 appendix/form replacement payloads require layout verification; relation targets are expanded.','No physical PDF page asserted for DOCX snapshots.','Incoming closure and Gold/split impact pending.']}
    for name,data in [('inputs',inputs),('article-packets',packets),('edges',edges),('temporal',temporal),('queue',unresolved),('summary',summary)]:
        (OUT/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
