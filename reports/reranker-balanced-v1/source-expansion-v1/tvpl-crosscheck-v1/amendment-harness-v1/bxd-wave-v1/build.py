"""Create source-bound BXD/BTC amendment observations; preserve parent artifacts."""
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / 'tools/data'))
from bs4 import BeautifulSoup
from tvpl_html_to_text import legal_html_to_text

BASE = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1'
OUT = Path(__file__).resolve().parent

def sha(s):
    return hashlib.sha256(s.encode('utf-8') if isinstance(s, str) else s).hexdigest()

def binding(path):
    return {'path':str(path), 'sha256':sha(path.read_bytes())}

def article_texts(doc):
    path=BASE/'vietnamese-bodies-v3'/doc/'body.html'
    soup=BeautifulSoup(path.read_text(encoding='utf-8'),'html.parser')
    for a in soup.select('a[name]'):
        if re.fullmatch(r'dieu_\d+',a.get('name','')):
            a.insert_before('\n@@ARTICLE:'+a['name']+'@@\n')
    parts=re.split(r'@@ARTICLE:dieu_(\d+)@@',legal_html_to_text(str(soup)))
    result={int(parts[i]):parts[i+1].strip() for i in range(1,len(parts),2)}
    result[max(result)]=re.split(r'Nơi\s+nhận\s*:',result[max(result)],maxsplit=1)[0].strip()
    return path,result

def source_clauses(article):
    matches=list(re.finditer(r'(?m)^\d+\.\s*Sửa đổi, bổ sung',article))
    return [article[m.start():matches[i+1].start() if i+1<len(matches) else len(article)].strip() for i,m in enumerate(matches)]

def evidence(doc,pages,pdf):
    images=[]
    prefix='TT-17-2026-BXD-PART2' if doc=='TT-17-2026-BXD' else 'TT-19-2026-BXD-PART1'
    for p in pages:
        path=BASE/'bxd/source-image-verification-v1'/f'{prefix}-p{p:04d}.png'
        if not path.exists(): path=OUT/f'{doc}-p{p:04d}.png'
        images.append(binding(path))
    return {'mode':'source_image','snapshot_path':str(pdf),'snapshot_sha256':sha(pdf.read_bytes()),'reviewed_images':images}

def target_exists(targetdoc,target):
    path=BASE/'vietnamese-bodies-v3'/targetdoc/'body.html'
    soup=BeautifulSoup(path.read_text(encoding='utf-8'),'html.parser')
    nums=re.search(r'Điều (\d+)',target)
    return bool(nums and soup.select_one('a[name="dieu_'+nums[1]+'"]'))

def main():
    out=OUT/'relations.json'
    if out.exists(): raise FileExistsError(out)
    _,a17=article_texts('TT-17-2026-BXD')
    _,a19=article_texts('TT-19-2026-BXD')
    pdf17=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-17-2026-bxd/17-bxd.pdf'
    pdf19=ROOT/'reports/reranker-balanced-v1/source-expansion-v1/S1-discovery-v4/raw/tt-19-2026-bxd/19-bxd.signed.pdf'
    edges=[]
    def add(doc,article,clause,target,operation,pages,scope='provision',quote=None,appendix_source=None):
        articles,pdf,targetdoc,commencement,transition=(a17,pdf17,'TT-14-2025-BXD',16,15) if doc=='TT-17-2026-BXD' else (a19,pdf19,'TT-12-2025-BXD',10,9)
        body=articles[article]
        if quote is None:
            quote=source_clauses(body)[clause-1] if clause else body
        assert quote in body
        identity=[doc,article,clause,target,operation,sha(quote)]
        blockers=['incoming_outgoing_closure_pending','gold_split_impact_pending']
        if scope=='appendix': blockers.append('replacement_appendix_content_table_verification_pending')
        row={'edge_id':'rel_'+sha(json.dumps(identity,ensure_ascii=False))[:24], 'source_doc':doc,'source_provision':f'Điều {article}'+(f' khoản {clause}' if clause else ''),
            'source_edition':'original','target_doc':targetdoc,'target_edition':'original','target_provisions':[target],
            'operation':operation,'scope_kind':scope,'operative_quote':quote,'operative_quote_sha256':sha(quote),
            'evidence':evidence(doc,pages,pdf),'physical_pages':pages,'reviewer':'Codex','review_provenance':'source_image',
            'effective_from':'2026-07-01','effective_quote':articles[commencement],'effective_quote_sha256':sha(articles[commencement]),
            'temporal_source_provision':f'Điều {commencement}','temporal_physical_pages':[10] if doc=='TT-17-2026-BXD' else [6],
            'transition':{'source_provision':f'Điều {transition}','quote':articles[transition],
                'condition':'Old training courses and previously issued completion confirmations/certificates retain source-specific treatment.' if doc=='TT-17-2026-BXD' else 'Previously issued permits retain printed term; received dossiers follow law at filing; old survey/reinforcement reports remain usable under this circular.',
                'transition_until':None,'reason_no_fixed_end':'Expiry depends on the existing course/dossier/permit, not an invented universal calendar end.'},
            'target_article_anchor_exists':target_exists(targetdoc,target) if scope!='appendix' else None,
            'table_verified':scope!='appendix','appendix_source':appendix_source,
            'verdict':'verified_scope','closure_complete':False,'admitted':False,'source_group':None,'split':'unassigned','blockers':blockers,
            'block_reason':'; '.join(blockers)}
        if doc=='TT-19-2026-BXD' and article==7 and clause==1:
            row['temporal_exceptions']=[{'scope':'Việc cấp và gắn mã QR trên giấy phép lưu hành xe','effective_from':'2027-01-01',
                'source_provision':'Điều 10 khoản 2','quote':a19[10],'reason':'The rest of khoản 1 Điều 25 starts at general commencement; QR duty has its own delayed date.'}]
        edges.append(row)

    specifications17={
        1:[('khoản 1 Điều 5',[1,2]),('điểm a khoản 4 Điều 5',[2])],
        2:[('khoản 1 Điều 6',[2,3]),('khoản 4 Điều 6',[3])],
        3:[('điểm c khoản 1 Điều 7',[3,4]),('khoản 4 Điều 7',[4,5])],
        8:[('điểm a khoản 3 Điều 23',[6]),('điểm c khoản 3 Điều 23',[6]),('điểm d khoản 3 Điều 23',[6])],
        9:[('điểm b khoản 2 Điều 27',[6]),('khoản 3 Điều 27',[6])],
        11:[('điểm b khoản 3 Điều 29',[7]),('điểm d khoản 3 Điều 29',[7])],
        12:[('điểm e khoản 1 Điều 30',[7]),('điểm k khoản 1 Điều 30',[7]),('điểm o khoản 1 Điều 30',[7,8]),('khoản 2 Điều 30',[8])],
    }
    for art,specs in specifications17.items():
        for idx,(target,pages) in enumerate(specs,1): add('TT-17-2026-BXD',art,idx,target,'amends',pages)
    for art,target,pages,op in [(4,'khoản 3 Điều 9',[5],'amends'),(5,'khoản 2 Điều 13',[5],'amends'),(6,'điểm b khoản 2 Điều 14',[5],'amends'),(7,'Điều 22',[5,6],'amends'),(10,'điểm d khoản 1 Điều 28',[7],'adds'),(13,'khoản 2 Điều 31',[8,9],'amends')]:
        add('TT-17-2026-BXD',art,None,target,op,pages)
    # Explicitly preserve appendix identity rather than flattening the appendix payload.
    points=list(re.finditer(r'(?m)^[a-zđ]\)\s*(?:Bổ sung|Thay thế)',a17[14]))
    specs=[('Phụ lục XXVIII','adds','Phụ lục I'),('Phụ lục XXIX','adds','Phụ lục II'),('Phụ lục I','replaces','Phụ lục III'),('Phụ lục II','replaces','Phụ lục IV'),('Phụ lục XV','replaces','Phụ lục V'),('Phụ lục XVI','replaces','Phụ lục VI'),('Phụ lục XIX','replaces','Phụ lục VII'),('Mẫu số 2 Phụ lục XXII','replaces','Phụ lục VIII'),('Phụ lục XXVII','replaces','Phụ lục IX')]
    assert len(points)==len(specs)
    for i,(target,op,new) in enumerate(specs):
        q=a17[14][points[i].start():points[i+1].start() if i+1<len(points) else len(a17[14])].strip()
        # Last point in the additions group includes the replacement group heading.
        if i==1:q=q.split('\n\n2. Thay thế')[0].strip()
        add('TT-17-2026-BXD',14,None,target,op,[9],scope='appendix',quote=q,appendix_source=new)

    for art,target,pages,op in [(1,'khoản 5 Điều 13',[1],'amends'),(2,'khoản 6 Điều 16',[2],'adds'),(3,'khoản 2 Điều 17',[2],'amends'),(4,'khoản 1 Điều 18',[2],'amends'),(5,'điểm d khoản 4 Điều 22',[2],'amends'),(6,'Điều 23',[2,3,4],'amends')]:
        add('TT-19-2026-BXD',art,None,target,op,pages)
    for i,(target,pages) in enumerate([('khoản 1 Điều 25',[4]),('khoản 7 Điều 25',[5]),('điểm b khoản 8 Điều 25',[5])],1):
        add('TT-19-2026-BXD',7,i,target,'amends',pages)
    points=list(re.finditer(r'(?m)^\d+\.\s*Thay thế',a19[8]))
    assert len(points)==6
    for i,target in enumerate(['Phụ lục I','Phụ lục II','Phụ lục III','Phụ lục IV','Phụ lục XII','Phụ lục XVI']):
        q=a19[8][points[i].start():points[i+1].start() if i+1<len(points) else len(a19[8])].strip()
        add('TT-19-2026-BXD',8,None,target,'replaces',[5],scope='appendix',quote=q,appendix_source=f'Phụ lục số {i+1:02d}')

    # Official scan was reviewed directly on pages 1, 3 and 4. This is a
    # conditional temporary fee exemption, not permanent repeal of the schedule.
    pdf117=BASE/'bxd/relation-ledger-v1/TT-117-2026-BTC.0.pdf'
    q='7. Miễn lệ phí đăng ký, cấp biển phương tiện giao thông đối với các trường hợp đổi chứng nhận đăng ký xe và biển số xe cơ giới, cấp chứng nhận đăng ký xe tạm thời và biển số xe tạm thời quy định tại Số TT II và Số TT III Biểu mức thu lệ phí đăng ký, cấp biển phương tiện giao thông ban hành kèm theo Thông tư số 155/2025/TT-BTC quy định mức thu, chế độ thu, nộp, miễn lệ phí đăng ký, cấp biển phương tiện giao thông.'
    effective='1. Thông tư này có hiệu lực thi hành từ ngày 15 tháng 8 năm 2026 đến hết ngày 28 tháng 02 năm 2027. Từ ngày 01 tháng 3 năm 2027, mức thu các khoản phí, lệ phí quy định tại Điều 1 Thông tư này thực hiện theo quy định tại các Thông tư gốc và các văn bản sửa đổi, bổ sung hoặc thay thế (nếu có).'
    condition='Từ ngày 15 tháng 8 năm 2026 đến hết ngày 28 tháng 02 năm 2027, công dân Việt Nam có tài khoản định danh điện tử mức độ 2, đáp ứng các điều kiện quy định tại khoản 1 Điều 5 Nghị quyết số 66.22/2026/NQ-CP được miễn, giảm một số khoản phí, lệ phí theo quy định của Nghị quyết số 66.22/2026/NQ-CP, bao gồm:'
    for target in ['Số TT II Biểu mức thu','Số TT III Biểu mức thu']:
        blockers=['NQ-66.22-2026 Article5(1) eligibility dependency pending','incoming_outgoing_closure_pending','gold_split_impact_pending']
        edges.append({'edge_id':'rel_'+sha(target+q)[:24],'source_doc':'TT-117-2026-BTC','source_provision':'Điều 1 khoản 7','source_edition':'original','target_doc':'TT-155-2025-BTC','target_edition':'original','target_provisions':[target],
            'operation':'amends','scope_kind':'effective_status','legal_effect':'conditional_temporary_fee_exemption','operative_quote':q,'operative_quote_sha256':sha(q),
            'quote_transcription':'Codex transcription from official source image, with whitespace normalized; no fake DOM/source-text claim.',
            'evidence':{'mode':'source_image','snapshot_path':str(pdf117),'snapshot_sha256':sha(pdf117.read_bytes()),'reviewed_images':[binding(BASE/'bxd/source-image-verification-v1'/f'TT-117-2026-BTC-p{p:04d}.png') for p in [1,3,4]]},
            'physical_pages':[3],'reviewer':'Codex','review_provenance':'source_image','effective_from':'2026-08-15','effective_until':'2027-02-28','end_inclusive':True,'effective_quote':effective,'temporal_source_provision':'Điều 2 khoản 1','temporal_physical_pages':[4],
            'conditions':[{'quote':condition,'source_provision':'Điều 1 phần mở đầu','physical_pages':[1]},{'quote':'2. Trường hợp công dân vừa được hưởng miễn, giảm phí, lệ phí theo quy định tại Thông tư này, vừa được hưởng các chính sách khuyến khích theo quy định của văn bản quy phạm pháp luật khác thì được áp dụng mức ưu đãi cao nhất.','source_provision':'Điều 2 khoản 2','physical_pages':[4]}],
            'transition':{'quote':effective,'condition':'Original schedule and subsequent amendments resume from 2027-03-01.','transition_until':'2027-02-28'},
            'verdict':'verified_scope','closure_complete':False,'admitted':False,'source_group':None,'split':'unassigned','blockers':blockers,'block_reason':'; '.join(blockers)})

    inputs=[binding(BASE/'vietnamese-bodies-v3'/doc/'body.html') for doc in ['TT-17-2026-BXD','TT-19-2026-BXD','TT-14-2025-BXD','TT-12-2025-BXD']]
    result={'schema':'legal-amendment-atomic-wave-v1','reviewer':'Codex','inputs':inputs,'edges':edges,
        'source_documents_reviewed':['TT-17-2026-BXD normative pages1-10','TT-19-2026-BXD normative pages1-6','TT-117-2026-BTC pages1,3,4'],
        'temporal_records':[{'doc_id':'TT-17-2026-BXD','effective_from':'2026-07-01','commencement_quote':a17[16],'transition_quote':a17[15]},
            {'doc_id':'TT-19-2026-BXD','effective_from':'2026-07-01','commencement_quote':a19[10],'transition_quote':a19[9],'split_schedule':{'QR_requirement':'2027-01-01'}},
            {'doc_id':'TT-117-2026-BTC','effective_from':'2026-08-15','effective_until':'2027-02-28','end_inclusive':True,'commencement_quote':effective}],
        'remaining_queue':['Verify replacement appendix/table payloads (TT17 nine appendix operations; TT19 six appendix operations).','Resolve eligibility from NQ66.22 Article5(1) for TT117.','Incoming reverse closure incl CV3942/CV3017 and all 50 target markers.','Gold/source component/split impact.'],
        'coverage_complete':False,'admitted':False}
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    summary={'edges_total':len(edges),'by_source':{doc:sum(e['source_doc']==doc for e in edges) for doc in ['TT-17-2026-BXD','TT-19-2026-BXD','TT-117-2026-BTC']},'source_scope_verified':len(edges),'appendix_payloads_pending':sum(e['scope_kind']=='appendix' for e in edges),'full_closure_pass':0,'admitted':0}
    (OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))

if __name__=='__main__':main()
