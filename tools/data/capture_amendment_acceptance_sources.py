"""Capture official dependencies for final acceptance, without source promotion."""
import io
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin

import fitz
import truststore
from bs4 import BeautifulSoup
from tools.data.capture_amendment_gap_sources import fetch, sha, BASE


def main():
    truststore.inject_into_ssl()
    out = BASE / 'acceptance-official-sources-v1'
    out.mkdir(exist_ok=True)
    rows = []
    for doc, url, identity in [
        ('ND-135-2021', 'https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-135-2021-nd-cp-36493.htm', '135/2021'),
        ('ND-38-2024', 'https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-38-2024-nd-cp-41687.htm', '38/2024'),
        ('NQ-66.22-2026', 'https://congbao.chinhphu.vn/van-ban/nghi-quyet-so-6622-2026-nq-cp-470085/67058.htm', '66.22/2026')]:
        folder = out / doc
        folder.mkdir(exist_ok=True)
        metadata = folder / 'binding.json'
        if metadata.exists():
            rows.append(json.loads(metadata.read_text(encoding='utf8'))); continue
        try:
            page = fetch(url)
            (folder / 'page.html').write_bytes(page)
            soup = BeautifulSoup(page, 'html.parser')
            links = [(urljoin(url, a['href']), a.get_text().lower()) for a in soup.select('a[href]')]
            options = [(u, '.docx') for u, t in links if '.docx' in t]
            options += [(u, '.pdf') for u, t in links if '.pdf' in t]
            if not options:
                raise ValueError('no_attachment')
            attachment, extension = options[0]
            raw = fetch(attachment)
            path = folder / ('official' + extension)
            path.write_bytes(raw)
            pages = None
            if extension == '.docx':
                with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                    root = ET.fromstring(archive.read('word/document.xml'))
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                text = '\n'.join(''.join(t.text or '' for t in p.findall('.//w:t', ns)) for p in root.findall('.//w:p', ns))
            else:
                pdf = fitz.open(stream=raw, filetype='pdf')
                pages = [{'physical_page': i + 1, 'text': p.get_text()} for i, p in enumerate(pdf)]
                text = '\n'.join(p['text'] for p in pages)
                (folder / 'pages.json').write_text(json.dumps(pages, ensure_ascii=False), encoding='utf8')
            if identity not in text or 'Điều 1.' not in text or 'Điều 2.' not in text:
                raise ValueError('legal_identity_or_article_chain_not_verified')
            (folder / 'text.txt').write_text(text, encoding='utf8')
            row = {'doc_id': doc, 'url': url, 'download_url': attachment, 'snapshot': str(path),
                'snapshot_sha256': sha(raw), 'text_utf8_sha256': sha(text.encode()),
                'physical_pages': len(pages) if pages else None, 'captured_identity_checked': True,
                'admitted': False}
        except Exception as error:
            row = {'doc_id': doc, 'url': url, 'captured_identity_checked': False,
                'error': type(error).__name__, 'detail': str(error)[:180], 'admitted': False}
        metadata.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding='utf8')
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    (out / 'manifest.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
