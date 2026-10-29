"""Capture public official gap sources into a new immutable evidence revision."""
import hashlib
import io
import json
from pathlib import Path
import urllib.request
from urllib.parse import urljoin
import zipfile
import xml.etree.ElementTree as ET

import fitz
from bs4 import BeautifulSoup
import truststore

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')

def sha(raw):return hashlib.sha256(raw).hexdigest()

def fetch(url):
    failure=None
    for _ in range(3):
        try:return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=35).read()
        except OSError as exc:failure=exc
    raise failure

def main():
    truststore.inject_into_ssl()
    out=BASE/'gap-official-sources-v3';out.mkdir(exist_ok=False)
    rows=[]
    for doc,url in [
        ('ND-105-2025','https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-105-2025-nd-cp-44912.htm'),
        ('ND-319-2026','https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-319-2026-nd-cp-470294.htm')]:
        folder=out/doc;folder.mkdir()
        raw=fetch(url)
        if doc=='ND-319-2026':
            (folder/'page.html').write_bytes(raw)
            soup=BeautifulSoup(raw,'html.parser')
            links=[urljoin(url,a['href']) for a in soup.select('a[href]') if '.docx' in a.get_text().lower()]
            if len(links)!=1:raise ValueError('ambiguous_official_docx')
            download=links[0]
            try:raw=fetch(download)
            except OSError:
                download='https://congbao.chinhphu.vn/tai-ve-van-ban-so-319-2026-nd-cp-470294-67910?format=docx'
                raw=fetch(download)
            (folder/'official.docx').write_bytes(raw)
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                root=ET.fromstring(z.read('word/document.xml'))
                ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                text='\n'.join(''.join(p.itertext()) for p in [])
                text='\n'.join(''.join(t.text or '' for t in p.findall('.//w:t',ns)) for p in root.findall('.//w:p',ns))
            pages=None
        else:
            (folder/'page.html').write_bytes(raw)
            soup=BeautifulSoup(raw,'html.parser')
            links=[urljoin(url,a['href']) for a in soup.select('a[href]') if '.pdf' in a.get_text().lower() and '717' in a.get_text()]
            if len(links)!=1:raise ValueError('ambiguous_official_pdf')
            download=links[0];raw=fetch(download)
            (folder/'official.pdf').write_bytes(raw)
            pdf=fitz.open(stream=raw,filetype='pdf')
            pages=[{'physical_page':i+1,'text':p.get_text()} for i,p in enumerate(pdf)]
            text='\n'.join(p['text'] for p in pages)
            if len(pages)<15 or 'Điều 1.' not in text or 'Điều 2.' not in text:
                raise ValueError('not_full_legal_document')
            (folder/'pages.json').write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8')
        (folder/'text.txt').write_text(text,encoding='utf-8')
        rows.append({'doc_id':doc,'source_url':url,'download_url':download,'snapshot_sha256':sha(raw),
            'text_sha256':sha(text.encode()),'page_count':len(pages) if pages else None,
            'status':'captured_pending_operative_review'})
    (out/'manifest.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(rows,ensure_ascii=False))

if __name__=='__main__':main()
