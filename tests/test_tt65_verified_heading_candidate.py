import copy
import json
from pathlib import Path

import pytest

from tools.eval import tt65_verified_heading_candidate as candidate
from traffic_rag.runtime.source_reference_closure import ClosureLimits, build_source_reference_closure

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT/'reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'
AUDIT = ROOT/'reports/v83-quality-improvement/tt65-structure-audit-v1/audit.json'


def test_hash_refresh_changes_body_identity_and_preserves_validity():
    row = {'doc_id': 'example', 'official_symbol': 'symbol', 'title': 'title',
           'article_path': {'article': 'Điều 6', 'clause': '4'}, 'text': 'one',
           'validity': {'effective_date': '2025-01-01'}}
    validity = copy.deepcopy(row['validity'])
    candidate.refresh_hash_and_enrichment(row)
    first = row['content_hash']
    row['text'] = 'two'
    candidate.refresh_hash_and_enrichment(row)
    assert first != row['content_hash']
    assert first.split('|validity:')[1] == row['content_hash'].split('|validity:')[1]
    assert row['validity'] == validity
    assert 'two' in row['enriched_text'] and 'Khoản 4' in row['enriched_text']


@pytest.fixture
def sources():
    if not CORPUS.exists() or not AUDIT.exists():
        pytest.skip('pinned offline corpus/audit not available')
    return CORPUS, AUDIT


def test_derivative_split_preserves_original_and_resolves_both_bridges(sources, tmp_path):
    corpus, audit = sources
    original_raw = corpus.read_bytes()
    original = [json.loads(line) for line in original_raw.decode('utf-8').splitlines()]
    manifest = candidate.build_candidate(corpus, audit, tmp_path/'candidate')
    derived = [json.loads(line) for line in (tmp_path/'candidate/corpus_v1_chunks.candidate.jsonl').read_text(encoding='utf-8').splitlines()]
    assert corpus.read_bytes() == original_raw
    assert len(original) == 5612 and len(derived) == 5613
    assert manifest['unmodified_rows_preserved']
    old = next(r for r in original if r['chunk_id'] == candidate.PARENT_ID)
    retained = next(r for r in derived if r['chunk_id'] == candidate.PARENT_ID)
    new = next(r for r in derived if r['chunk_id'] == manifest['new_chunk_id'])
    assert retained['text'] == old['text'][:519]
    assert new['text'] == candidate.HEADING+'\n\n'+old['text'][519:1045]
    assert new['chunk_id'] == 'TT-65-2024-BCA::dieu_6::khoan_4::0060'
    assert new['page_start'] == new['page_end'] == 4
    assert new['article_path']['clause'] == '4' and new['article_path']['point'] is None
    for field in ('doc_id', 'official_symbol', 'validity', 'source_md', 'effective_date', 'effective_date_verified', 'status_hint', 'topics', 'implements_laws'):
        assert new[field] == old[field] == retained[field]
    # Eligibility/source-authority metadata must survive the source correction.
    limits = ClosureLimits(max_scan_nodes=10000, max_scan_characters=20000000)
    for point in ('a', 'e'):
        seed = next(r['chunk_id'] for r in original if r['chunk_id'].startswith(f'TT-65-2024-BCA::dieu_6::khoan_3::diem_{point}::'))
        before = build_source_reference_closure(original, [seed], include_incoming=True, limits=limits)
        after = build_source_reference_closure(derived, [seed], include_incoming=True, limits=limits)
        if point == 'e':
            assert any(e['source_id'] == 'TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0029'
                       and e['status'] == 'missing' and 'khoản 4' in e['source_span']
                       for e in before['incoming_scan_refusals'])
            assert any(e['source_id'] == 'TT-65-2024-BCA::dieu_6::khoan_5::diem_b::0029'
                       and e['status'] == 'resolved_collection'
                       and manifest['new_chunk_id'] in e['target_ids'] for e in after['edges'])
            assert not any(e['status'] == 'missing' and 'khoản 4' in e['source_span'] for e in after['edges'])
        else:
            # Motorbike/A1 bridge targets points a,b; it must resolve and must
            # not gain automobile simulation evidence from this correction.
            assert any(e['discovery'] == 'incoming_bridge' and e['status'] == 'resolved_collection'
                       and seed in e['target_ids'] for e in after['edges'])
            assert not any(manifest['new_chunk_id'] in e['target_ids'] for e in after['edges'])


def test_existing_output_and_wrong_hash_refused(sources, tmp_path):
    corpus, audit = sources
    with pytest.raises(ValueError, match='output_directory_already_exists'):
        candidate.build_candidate(corpus, audit, tmp_path)
    bad = tmp_path/'bad.jsonl'
    bad.write_bytes(b'{}\n')
    with pytest.raises(ValueError, match='wrong_pinned_corpus_hash'):
        candidate.build_candidate(bad, audit, tmp_path/'out')
    assert not (tmp_path/'out').exists()


@pytest.mark.parametrize('mutation,reason', [
    ('span', 'wrong_parent_hash_or_verified_span'),
    ('heading', 'missing_heading_pdf_attestation'),
    ('missing_pdf', 'missing_or_wrong_original_pdf'),
])
def test_attestation_and_pdf_guards(sources, tmp_path, mutation, reason):
    corpus, audit = sources
    data = json.loads(audit.read_text(encoding='utf-8'))
    if mutation == 'span':
        data['pinned_chunk']['simulation_body_span']['unicode_codepoint_start'] = 518
    elif mutation == 'heading':
        data['pdf']['clause4_heading_visual_transcription'] = 'invented'
    else:
        data['pdf']['path'] = str(tmp_path/'absent.pdf')
    changed = tmp_path/'audit.json'
    changed.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(ValueError, match=reason):
        candidate.build_candidate(corpus, changed, tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_duplicate_ids_rejected_after_hash_validation(sources, tmp_path, monkeypatch):
    corpus, audit = sources
    rows = [json.loads(l) for l in corpus.read_text(encoding='utf-8').splitlines()]
    rows[1]['chunk_id'] = rows[0]['chunk_id']
    bad = tmp_path/'duplicate.jsonl'
    bad.write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf-8')
    replacement_hash = candidate.sha256(bad.read_bytes())
    monkeypatch.setattr(candidate, 'PINNED_CORPUS_SHA256', replacement_hash)
    data = json.loads(audit.read_text(encoding='utf-8'))
    data['corpus']['sha256'] = replacement_hash
    changed = tmp_path/'audit.json'
    changed.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(ValueError, match='duplicate_chunk_ids'):
        candidate.build_candidate(bad, changed, tmp_path/'out')
    assert not (tmp_path/'out').exists()
