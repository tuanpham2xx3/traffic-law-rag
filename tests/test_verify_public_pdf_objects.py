import io
import json

import httpx
import pytest
from pypdf import PdfWriter

from tools.eval import verify_public_pdf_objects as subject


@pytest.fixture
def source(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    stream = io.BytesIO()
    writer.write(stream)
    data = stream.getvalue()
    (tmp_path / 'fixture.pdf').write_bytes(data)
    return tmp_path, data, ('fixture', 'fixture.pdf', subject.digest(data), 1)


def client_for(data, faults=()):
    def handler(request):
        headers = {'Content-Type': 'application/pdf', 'Access-Control-Allow-Origin': subject.ORIGIN,
                   'Content-Disposition': 'inline', 'Accept-Ranges': 'bytes'}
        if 'no_cors' in faults:
            headers.pop('Access-Control-Allow-Origin')
        if 'attachment' in faults:
            headers['Content-Disposition'] = 'attachment'
        if request.method == 'OPTIONS':
            headers.update({'Access-Control-Allow-Methods': 'GET, HEAD', 'Access-Control-Allow-Headers': 'Range'})
            if 'preflight' in faults:
                headers['Access-Control-Allow-Headers'] = 'other'
            return httpx.Response(204, headers=headers)
        if 'timeout' in faults:
            raise httpx.ReadTimeout('not exposed')
        if request.headers.get('range'):
            headers['Content-Range'] = f'bytes 0-127/{len(data)}'
            if 'range' in faults:
                return httpx.Response(200, content=data, headers=headers)
            return httpx.Response(206, content=data[:128], headers=headers)
        if 'status' in faults:
            return httpx.Response(404, content=b'html', headers=headers)
        if 'corrupt' in faults:
            return httpx.Response(200, content=b'not the source', headers=headers)
        if 'type' in faults:
            headers['Content-Type'] = 'text/html'
        return httpx.Response(200, content=data, headers=headers)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_public_bytes_hash_pages_cors_inline_and_range_pass(source):
    root, data, item = source
    with client_for(data) as client:
        row = subject.probe(item, root, client)
    assert not row['failures']
    assert row['public_sha256'] == item[2]
    assert row['byte_identical'] and row['range_matches_source_prefix']
    assert row['public_pages'] == row['local_pages'] == 1
    assert row['range_status'] == 206 and row['preflight_status'] == 204


@pytest.mark.parametrize('fault,reason', [
    ('no_cors', 'cors_origin'), ('attachment', 'forced_download'),
    ('preflight', 'cors_preflight'), ('range', 'range_behavior'),
    ('status', 'full_get_status'), ('corrupt', 'public_source_hash_mismatch'),
    ('type', 'content_type'), ('timeout', 'probe_error'),
])
def test_public_problems_not_hidden(source, fault, reason):
    root, data, item = source
    with client_for(data, [fault]) as client:
        row = subject.probe(item, root, client)
    assert reason in row['failures']
    assert 'not exposed' not in json.dumps(row)


def test_local_hash_drift_blocks_network(source):
    root, data, item = source
    (root / 'fixture.pdf').write_bytes(data + b'drift')
    with client_for(data) as client:
        row = subject.probe(item, root, client)
    assert row['failures'] == ['local_source_hash_drift']
    assert 'status' not in row


def test_local_page_drift_blocks_network(source):
    root, data, item = source
    with client_for(data) as client:
        row = subject.probe((*item[:3], 2), root, client)
    assert row['failures'] == ['local_page_drift']
    assert 'status' not in row


def test_write_is_create_only_and_retains_full_evidence(source, tmp_path):
    root, data, item = source
    output = tmp_path / 'report.json'
    with client_for(data) as client:
        assert subject.verify(output, source_root=root, objects=[item], client=client) == {'total': 1, 'passed': 1, 'decision': 'PASS'}
        before = output.read_bytes()
        with pytest.raises(ValueError, match='immutable_output_exists'):
            subject.verify(output, source_root=root, objects=[item], client=client)
    assert output.read_bytes() == before
    report = json.loads(before)
    assert report['read_only'] and report['uploads'] == report['model_calls'] == 0
    assert report['rows'][0]['public_sha256'] == item[2]


def test_failed_probe_remains_in_denominator(source, tmp_path):
    root, data, item = source
    with client_for(data, ['range']) as client:
        result = subject.verify(tmp_path / 'failed.json', source_root=root, objects=[item], client=client)
    assert result == {'total': 1, 'passed': 0, 'decision': 'FAIL'}


def test_empty_inventory_not_pass(source, tmp_path):
    root, data, _ = source
    with client_for(data) as client:
        result = subject.verify(tmp_path / 'empty.json', source_root=root, objects=[], client=client)
    assert result == {'total': 0, 'passed': 0, 'decision': 'FAIL'}


def test_fixed_inventory_has_seven_sources_and_sha_page_pins():
    assert len(subject.OBJECTS) == 7
    assert len({item[0] for item in subject.OBJECTS}) == 7
    assert all(len(item[2]) == 64 and item[3] > 0 for item in subject.OBJECTS)
    assert {item[0] for item in subject.OBJECTS} == {'TT-13-2025-BCA-P1', 'TT-13-2025-BCA-P2', '08-VBHN-BTC-2023', 'TT-11-2024-BGTVT', 'TT-238-2016-TT-BTC', 'TT-40-2025-BXD', 'TT-55-2022-TT-BTC'}
