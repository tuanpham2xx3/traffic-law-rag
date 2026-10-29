"""Atomize source-bound clauses discovered through remaining TVPL markers."""
import copy
import hashlib
import json
import re
from pathlib import Path

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
def sha(value):return hashlib.sha256(value if isinstance(value,bytes) else value.encode()).hexdigest()

def main():
    out=BASE/'gap-operative-wave-v1';out.mkdir(exist_ok=False)
    edges=[];packets=[]
    for doc,target,article,clause,end,date in [
        ('ND-105-2025','ND-67-2023',44,1,'2. Bổ sung điểm d','2025-07-01'),
        ('ND-319-2026','ND-151-2024',12,5,'Điều 13.','2027-07-01')]:
        folder=BASE/'gap-official-sources-v3'/doc
        path=folder/'text.txt';text=path.read_text(encoding='utf-8')
        suffix='pdf' if doc=='ND-105-2025' else 'docx';snapshot=folder/('official.'+suffix)
        whole=text[text.index('Điều '+str(article)+'.'):]
        start=whole.index(str(clause)+'. '+('Sửa đổi, bổ sung, bãi bỏ' if doc=='ND-105-2025' else 'Bãi bỏ, thay thế'))
        packet=whole[start:whole.index(end,start)]
        packets.append({'source_doc':doc,'source_provision':f'Điều{article}/khoản{clause}',
            'quote':packet,'quote_sha256':sha(packet),'source_text_sha256':sha(text)})
        effective=re.search(r'1\. Nghị định này có hiệu lực thi hành[^\n]+',text)[0]
        matches=list(re.finditer(r'(?m)^([a-zđ])\) ',packet))
        mappings=({'a':['điểm b khoản 5 Điều 4'],'b':['điểm a khoản 1 Điều 23'],
            'c':['khoản 1 Điều 24'],'d':['khoản 1 Điều 26'],'đ':['khoản 2 Điều 26'],
            'e':['khoản 3 Điều 28','khoản 3 Điều 29'],'g':['khoản 1 Điều 30','khoản 2 Điều 31'],
            'h':['Phụ lục II']} if doc=='ND-105-2025' else {
            'a':['khoản 4 Điều 1'],'b':['tên Chương V'],'c':['Điều 27','Điều 28','Điều 29'],
            'd':['điểm a khoản 3 Điều 10'],'đ':['khoản 10 Điều 11','điểm b khoản 5 Điều 12']})
        for i,m in enumerate(matches):
            quote=packet[m.start():matches[i+1].start() if i+1<len(matches) else len(packet)]
            operation='repeals' if 'Bãi bỏ' in quote[:25] else ('replaces' if re.match(r'.\) Thay',quote) else 'amends')
            for dest in mappings[m[1]]:
                scope='appendix' if 'Phụ lục' in dest else ('phrase' if operation in {'replaces','repeals'} and 'cụm từ' in quote else 'provision')
                evidence={'mode':'text_snapshot','snapshot_path':str(snapshot.resolve()),'snapshot_sha256':sha(snapshot.read_bytes()),
                    'text_path':str(path.resolve()),'text_sha256':sha(text),'text_hash_mode':'utf8_text'}
                row={'edge_id':'gap_'+sha(doc+str(article)+m[1]+dest+sha(quote))[:24],
                    'source_doc':doc,'source_provision':f'Điều{article}/khoản{clause}/điểm{m[1]}',
                    'source_edition':'original','target_doc':target,'target_edition':'original',
                    'target_provisions':[dest],'target_canonical_verified':False,'operation':operation,'scope_kind':scope,
                    'operative_quote':quote,'operative_quote_sha256':sha(quote),'evidence':evidence,
                    'effective_from':date,'effective_quote':effective,'reviewer':'Codex',
                    'review_provenance':'official_source_text','verdict':'verified_scope','closure_complete':False,
                    'table_verified':False,'physical_pages':[],'admitted':False,'split':'unassigned','source_group':None,
                    'block_reason':None}
                if scope=='appendix':row.update(verdict='blocked',block_reason='Appendix replacement relation sourced; payload review pending.')
                assert quote in text
                edges.append(row)
    (out/'edges.json').write_text(json.dumps(edges,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'packets.json').write_text(json.dumps(packets,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'edges':len(edges),'documents':2,'all_quotes_exact':True}))

if __name__=='__main__':main()
