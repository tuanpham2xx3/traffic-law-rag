"""Bounded public-page CloakBrowser smoke test; no corpus promotion."""
from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from cloakbrowser import launch

ROOT = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/cloak-test-v1')
URLS = {
    'ND-184-2025': 'https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Nghi-dinh-184-2025-ND-CP-phan-dinh-tham-quyen-khi-to-chuc-chinh-quyen-dia-phuong-02-cap-664032.aspx',
    'TT-14-2025-BXD': 'https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-14-2025-TT-BXD-dao-tao-lai-xe-boi-duong-kiem-tra-kien-thuc-phap-luat-giao-thong-duong-bo-664151.aspx',
    'TT-12-2025-BCA': 'https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-12-2025-TT-BCA-sat-hach-cap-giay-phep-lai-xe-su-dung-giay-phep-lai-xe-quoc-te-645271.aspx',
}

def main():
    ROOT.mkdir(parents=True, exist_ok=False)
    records=[]
    try:
        browser=launch(headless=True)
        try:
            page=browser.new_page()
            for doc_id,url in URLS.items():
                start=perf_counter()
                record={'doc_id':doc_id,'url':url,'accessed_at':datetime.now(timezone.utc).isoformat()}
                try:
                    response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
                    body=page.locator('#divContentDoc')
                    try: body.wait_for(state='attached',timeout=10000)
                    except Exception: pass
                    html=page.content()
                    text=body.inner_text() if body.count() else None
                    markers=page.locator('a[data-type]').evaluate_all('els=>els.map(a=>({anchor:a.name,data_type:a.dataset.type,text:a.innerText,outer_html:a.outerHTML}))')
                    folder=ROOT/doc_id
                    folder.mkdir()
                    (folder/'page.html').write_text(html,encoding='utf-8')
                    if text is not None: (folder/'legal-body.txt').write_text(text,encoding='utf-8')
                    (folder/'markers.json').write_text(json.dumps(markers,ensure_ascii=False,indent=2),encoding='utf-8')
                    record.update(status=response.status if response else None,title=page.title(),body_characters=len(text or ''),amend_guidance_count=sum(m['data_type']=='amend-guidance' for m in markers),html_sha256=hashlib.sha256(html.encode()).hexdigest(),body_sha256=hashlib.sha256(text.encode()).hexdigest() if text else None,pass_body=bool(text))
                except Exception as exc:
                    record.update(error=str(exc),pass_body=False)
                record['elapsed_seconds']=round(perf_counter()-start,2)
                records.append(record)
                print(json.dumps(record,ensure_ascii=True),flush=True)
        finally: browser.close()
    except Exception as exc:
        records.append({'stage':'browser_launch','error':str(exc),'pass_body':False})
        print(json.dumps(records[-1],ensure_ascii=True),flush=True)
    (ROOT/'result.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__': main()
