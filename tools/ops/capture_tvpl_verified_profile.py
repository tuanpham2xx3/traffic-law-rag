"""Keep the user-verified project browser profile outside the repository."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from cloakbrowser import launch_persistent_context

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source-profile',type=Path,required=True)
    args=ap.parse_args()
    profile=Path(os.environ['LOCALAPPDATA'])/'GP'/'tvpl-browser-profile-v1'
    if not profile.exists():
        shutil.copytree(args.source_profile,profile,ignore=shutil.ignore_patterns('Cache','Code Cache','GPUCache','ShaderCache','Singleton*','lockfile'))
    root=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1')
    output=root/'verified-browser-v1'
    output.mkdir(exist_ok=True)
    queue={}
    for track in ('bca','bxd','nd'):
        for source in (root/track).glob('*/capture.json'):
            row=json.loads(source.read_text(encoding='utf-8'))
            url=row.get('url','')
            if url.startswith('https://thuvienphapluat.vn/'):
                queue[source.parent.name]=url
    rows=[]
    context=launch_persistent_context(profile,headless=False)
    try:
        page=context.pages[0] if context.pages else context.new_page()
        for doc_id,url in queue.items():
            folder=output/doc_id
            folder.mkdir(exist_ok=True)
            record={'doc_id':doc_id,'url':url,'accessed_at':datetime.now(timezone.utc).isoformat(),'admitted':False,'coverage_complete':False}
            try:
                response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
                body=page.locator('#divContentDoc')
                try: body.wait_for(state='attached',timeout=15000)
                except Exception: pass
                snapshot=page.evaluate('''()=>{const b=document.querySelector('#divContentDoc');return {html:document.documentElement.outerHTML,body_text:b?.innerText??null,body_html:b?.outerHTML??null,markers:[...document.querySelectorAll('a[data-type]')].map(a=>({anchor:a.name,data_type:a.dataset.type,data_action:a.dataset.action,text:a.innerText,outer_html:a.outerHTML}))};}''')
                html=snapshot['html']
                text=snapshot['body_text']
                markers=snapshot['markers']
                (folder/'page.html').write_text(html,encoding='utf-8')
                if text:
                    (folder/'legal-body.txt').write_text(text,encoding='utf-8')
                    (folder/'legal-body.html').write_text(snapshot['body_html'],encoding='utf-8')
                (folder/'markers.json').write_text(json.dumps(markers,ensure_ascii=False,indent=2),encoding='utf-8')
                record.update(initial_status=response.status if response else None,title=page.title(),body_characters=len(text or ''),html_sha256=hashlib.sha256(html.encode()).hexdigest(),body_sha256=hashlib.sha256(text.encode()).hexdigest() if text else None,amend_guidance_count=sum(x['data_type']=='amend-guidance' for x in markers),body_accessible=bool(text))
            except Exception as exc: record.update(error=str(exc),body_accessible=False)
            (folder/'capture.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
            rows.append(record)
            (output/'summary.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps({k:v for k,v in record.items() if k in ('doc_id','body_accessible','body_characters','amend_guidance_count','error')},ensure_ascii=True),flush=True)
    finally: context.close()

if __name__=='__main__': main()
