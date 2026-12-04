"""Read-only byte/page/header verification of seven fixed citation source PDFs."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import httpx
from pypdf import PdfReader

ORIGIN = 'https://pl.tuanpq.com'
BASE = 'https://pdf.tuanpq.com/laws/pdfs/'
SOURCE_ROOT = Path('C:/PROJECT/GP-corpus-clean-v2/data/laws/raw')
OBJECTS = [
    ('TT-13-2025-BCA-P1', 'amendments/TT-13-2025-BCA__phan1.pdf', '4282ba2b733106f409535529557cfe1d2e6f81ee4248b08e05b63d3b91bf019c', 95),
    ('TT-13-2025-BCA-P2', 'amendments/TT-13-2025-BCA__phan2.pdf', '496683f3bc6aaa562d93cd879f85e2557de0435dda95dfd8181227f3fdd2d8b5', 12),
    ('08-VBHN-BTC-2023', 'fees/08-VBHN-BTC-2023.pdf', '24284b4b3080e62c6c805c033568a56b2437d95e135cfd6be07903f433216744', 10),
    ('TT-11-2024-BGTVT', 'fees/TT-11-2024-BGTVT.pdf', 'c1a4e03922df7fb76fb3f4341ee765d27ea62cf6550754c700bace59363a5642', 4),
    ('TT-238-2016-TT-BTC', 'fees/TT-238-2016-TT-BTC.pdf', '5a4887a8233b6545a5b38988c8f889e6d416258f52d60a8c91ba0ee93e6d69b5', 7),
    ('TT-40-2025-BXD', 'fees/TT-40-2025-BXD.pdf', '3eebbc4f817e66f7c0e79fa1ed3979246d90d748fb8c0cb297067ca299785588', 3),
    ('TT-55-2022-TT-BTC', 'fees/TT-55-2022-TT-BTC.pdf', '53e2fcf5c466ab98d4507ef4d3e5f300516d61a0ecddc5726cf98a74ab9ed11c', 8),
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def probe(item, source_root, client):
    doc, key, expected_sha, expected_pages = item
    path = Path(source_root) / key
    row = {'doc_id': doc, 'key': f'laws/pdfs/{key}', 'url': BASE + key,
           'local_source': str(path), 'expected_sha256': expected_sha, 'expected_pages': expected_pages,
           'failures': []}
    failures = row['failures']
    try:
        source = path.read_bytes()
        row.update(local_sha256=digest(source), local_bytes=len(source))
        if row['local_sha256'] != expected_sha:
            failures.append('local_source_hash_drift')
            return row
        row['local_pages'] = len(PdfReader(io.BytesIO(source)).pages)
        if row['local_pages'] != expected_pages:
            failures.append('local_page_drift')
            return row
        response = client.get(row['url'], headers={'Origin': ORIGIN})
        content = response.content
        row.update(status=response.status_code, final_url=str(response.url), public_bytes=len(content),
                   public_sha256=digest(content), byte_identical=content == source,
                   content_type=response.headers.get('content-type', ''),
                   content_disposition=response.headers.get('content-disposition', ''),
                   cors_origin=response.headers.get('access-control-allow-origin', ''),
                   accept_ranges=response.headers.get('accept-ranges', ''))
        if response.status_code != 200:
            failures.append('full_get_status')
        if row['public_sha256'] != expected_sha or not row['byte_identical']:
            failures.append('public_source_hash_mismatch')
        if not content.startswith(b'%PDF-'):
            failures.append('pdf_magic')
        if 'application/pdf' not in row['content_type'].lower():
            failures.append('content_type')
        if 'attachment' in row['content_disposition'].lower():
            failures.append('forced_download')
        if row['cors_origin'] not in (ORIGIN, '*'):
            failures.append('cors_origin')
        if content.startswith(b'%PDF-'):
            row['public_pages'] = len(PdfReader(io.BytesIO(content)).pages)
            if row['public_pages'] != expected_pages:
                failures.append('public_page_count')
        ranged = client.get(row['url'], headers={'Origin': ORIGIN, 'Range': 'bytes=0-127'})
        row.update(range_status=ranged.status_code, range_bytes=len(ranged.content),
                   content_range=ranged.headers.get('content-range', ''),
                   range_matches_source_prefix=ranged.content == source[:128],
                   range_cors_origin=ranged.headers.get('access-control-allow-origin', ''))
        if ranged.status_code != 206 or row['content_range'] != f'bytes 0-127/{len(source)}' or not row['range_matches_source_prefix']:
            failures.append('range_behavior')
        if row['range_cors_origin'] not in (ORIGIN, '*'):
            failures.append('range_cors_origin')
        preflight = client.options(row['url'], headers={'Origin': ORIGIN, 'Access-Control-Request-Method': 'GET', 'Access-Control-Request-Headers': 'range'})
        row.update(preflight_status=preflight.status_code,
                   preflight_cors_origin=preflight.headers.get('access-control-allow-origin', ''),
                   preflight_allow_methods=preflight.headers.get('access-control-allow-methods', ''),
                   preflight_allow_headers=preflight.headers.get('access-control-allow-headers', ''))
        methods = {m.strip().upper() for m in row['preflight_allow_methods'].split(',')}
        headers = {h.strip().lower() for h in row['preflight_allow_headers'].split(',')}
        if not 200 <= preflight.status_code < 300 or row['preflight_cors_origin'] not in (ORIGIN, '*') or 'GET' not in methods or not ({'range', '*'} & headers):
            failures.append('cors_preflight')
    except Exception as exc:
        # No HTTP/SDK exception text, credential or response HTML is exposed.
        row['error_type'] = type(exc).__name__
        failures.append('probe_error')
    return row


def verify(output, *, source_root=SOURCE_ROOT, objects=OBJECTS, client=None):
    output = Path(output)
    if output.exists():
        raise ValueError('immutable_output_exists')
    if client is None:
        with httpx.Client(timeout=30, follow_redirects=True) as owned:
            return verify(output, source_root=source_root, objects=objects, client=owned)
    with ThreadPoolExecutor(max_workers=4) as workers:
        rows = list(workers.map(lambda item: probe(item, source_root, client), objects))
    report = {
        'version': 'pdf-object-verification-v1', 'checked_at': datetime.now(timezone.utc).isoformat(),
        'read_only': True, 'uploads': 0, 'model_calls': 0, 'origin': ORIGIN,
        'scope': 'Exact public bytes/SHA/pages plus inline, CORS and range behavior. Not visual law/OCR correctness or viewer UI acceptance.',
        'script_sha256': digest(Path(__file__).read_bytes()), 'total': len(rows),
        'passed': sum(not r['failures'] for r in rows),
        'decision': 'PASS' if rows and all(not r['failures'] for r in rows) else 'FAIL', 'rows': rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8', newline='') as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return {'total': report['total'], 'passed': report['passed'], 'decision': report['decision']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('reports/final-acceptance/E4/pdf-object-verification-v1.json'))
    parser.add_argument('--source-root', type=Path, default=SOURCE_ROOT)
    args = parser.parse_args()
    print(json.dumps(verify(args.output, source_root=args.source_root)))
