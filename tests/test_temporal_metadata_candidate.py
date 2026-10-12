import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.eval.build_temporal_metadata_candidate import (
    PINNED_SHA256, enrich_rows, load_approvals, load_pinned_rows, write_candidate,
)


CORPUS = Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')


@pytest.fixture(scope='module')
def rows():
    return load_pinned_rows(CORPUS)


def test_wrong_corpus_pin_rejected(tmp_path):
    path = tmp_path / 'corpus.jsonl'
    path.write_text('{}\n', encoding='utf-8')
    with pytest.raises(ValueError, match='corpus_sha256'):
        load_pinned_rows(path)


def test_existing_metadata_and_input_preserved(rows):
    snapshot = copy.deepcopy(rows)
    candidate, report = enrich_rows(rows)
    assert rows == snapshot
    assert len(candidate) == len(rows) == 5612
    for old, new in zip(rows, candidate):
        if old.get('validity'):
            assert old == new
    assert report['changed_chunk_count'] == 762
    assert report['previously_verified_chunks'] == 4850


def test_no_approval_never_promotes_new_dates(rows):
    candidate, report = enrich_rows(rows)
    new = [r for r in candidate if r.get('temporal_overlay')]
    assert len(new) == 762
    assert all(r.get('effective_date_verified') is False for r in new)
    assert report['newly_verified_chunks'] == 0
    assert all(r['temporal_overlay']['current_validity_certified'] is False for r in new)


def test_specific_exceptions_aliases_and_forms(rows):
    candidate, _ = enrich_rows(rows)
    lookup = {r['chunk_id']: r for r in candidate}
    assert lookup['ND-166-2024::dieu_16::khoan_1::diem_dd::0135']['effective_date'] == '2026-01-01'
    p1_exception = [r for r in candidate if r['doc_id'] == 'LAW-TTATGTDB-2024-P1'
                    and r['chunk_id'].startswith('LAW-TTATGTDB-2024-P1::dieu_10::khoan_3::')]
    assert p1_exception and all(r['effective_date'] == '2026-01-01' for r in p1_exception)
    assert all(r['temporal_overlay']['operative_legal_content'] is False
               for r in candidate if r['doc_id'] == 'TT-13-2025-BCA-P2')
    assert all(r['effective_date'] is None and not r['effective_date_verified']
               for r in candidate if r['doc_id'] == '08-VBHN-BTC-2023')


def test_only_pdf_approved_exact_source_can_promote(rows):
    cid = 'TT-238-2016-TT-BTC::dieu_4::khoan_1::0011'
    candidate, report = enrich_rows(rows, approved_sources={cid}, review_report_sha256='a' * 64)
    promoted = [r for r in candidate if r.get('temporal_overlay') and r['effective_date_verified']]
    assert len(promoted) == 91
    assert all(r['doc_id'] == 'TT-238-2016-TT-BTC' for r in promoted)
    assert report['newly_verified_chunks'] == 91
    for row in promoted:
        assert row['temporal_overlay']['review_report_sha256'] == 'a' * 64
        assert row['validity']['source_chunk_ids'] == [cid]


def test_tampered_date_text_rejected(rows):
    mutated = copy.deepcopy(rows)
    next(r for r in mutated if r['chunk_id'] == 'TT-11-2024-BGTVT::dieu_5::khoan_1::0017')['text'] = 'Ngày ký 15 tháng 6 năm 2024.'
    with pytest.raises(ValueError, match='source_date_statement'):
        enrich_rows(mutated)


def test_approvals_require_report_hash_and_pin(tmp_path):
    report = tmp_path / 'review.json'
    cid = 'TT-238-2016-TT-BTC::dieu_4::khoan_1::0011'
    source = next(r for r in load_pinned_rows(CORPUS) if r['chunk_id'] == cid)
    report.write_text(json.dumps({'corpus_sha256': PINNED_SHA256, 'gate': 'PASS_SOURCE_DATES',
        'approved_source_ids': [cid], 'rows': [{'source_chunk_id': cid, 'approved': True,
        'issues': [], 'source_text_sha256': hashlib.sha256(source['text'].encode()).hexdigest()}]}), encoding='utf-8')
    approval = tmp_path / 'approval.json'
    payload = {'corpus_sha256': PINNED_SHA256, 'approved_source_ids': [cid],
               'review_report_sha256': hashlib.sha256(report.read_bytes()).hexdigest()}
    approval.write_text(json.dumps(payload), encoding='utf-8')
    assert load_approvals(approval, report) == ({cid}, payload['review_report_sha256'])
    report.write_text('changed', encoding='utf-8')
    with pytest.raises(ValueError, match='review_report_sha256'):
        load_approvals(approval, report)


def test_approval_cannot_add_source_outside_review_or_change_reviewed_hash(tmp_path):
    cid = 'TT-238-2016-TT-BTC::dieu_4::khoan_1::0011'
    report = tmp_path / 'report.json'
    approvals = tmp_path / 'approvals.json'
    data = {'corpus_sha256': PINNED_SHA256, 'gate': 'PASS_SOURCE_DATES',
            'approved_source_ids': [], 'rows': []}
    report.write_text(json.dumps(data), encoding='utf-8')
    payload = {'corpus_sha256': PINNED_SHA256, 'approved_source_ids': [cid],
               'review_report_sha256': hashlib.sha256(report.read_bytes()).hexdigest()}
    approvals.write_text(json.dumps(payload), encoding='utf-8')
    with pytest.raises(ValueError, match='source_not_approved_in_review'):
        load_approvals(approvals, report)
    data.update(approved_source_ids=[cid], rows=[{'source_chunk_id': cid, 'approved': True,
                'issues': [], 'source_text_sha256': '0' * 64}])
    report.write_text(json.dumps(data), encoding='utf-8')
    payload['review_report_sha256'] = hashlib.sha256(report.read_bytes()).hexdigest()
    approvals.write_text(json.dumps(payload), encoding='utf-8')
    with pytest.raises(ValueError, match='review_source_text_hash_mismatch'):
        load_approvals(approvals, report)


def test_unknown_approval_rejected(rows):
    with pytest.raises(ValueError, match='approved_source_id'):
        enrich_rows(rows, approved_sources={'nonexistent'}, review_report_sha256='a' * 64)


def test_output_create_only(tmp_path, rows):
    candidate, report = enrich_rows(rows)
    write_candidate(candidate, report, tmp_path / 'output')
    assert (tmp_path / 'output/candidate-corpus.jsonl').exists()
    with pytest.raises(ValueError, match='immutable_output_exists'):
        write_candidate(candidate, report, tmp_path / 'output')
