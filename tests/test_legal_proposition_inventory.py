import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tools.data.build_legal_proposition_inventory import build_inventory, export_inventory


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / 'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'
RELATIONS = ROOT / 'reports/reranker-source-correction-20261027/relations-v2/chunk-decisions.json'


def row(cid='LAW-P1::dieu_42::khoan_1::0001', article='Điều 42', **extra):
    base = {'chunk_id': cid, 'doc_id': 'LAW-P1', 'article_path': {'article': article},
            'text': 'Theo Điều 43, Điều 44 của Luật này, người lái xe phải tuân thủ quy định.',
            'enriched_text': 'LAW | Điều 42\nTheo Điều 43, Điều 44 của Luật này, người lái xe phải tuân thủ quy định.',
            'level': 'clause', 'heading_chain': ['Điều 42. Trách nhiệm'],
            'page_start': 4, 'page_end': 5, 'source_md': 'source.md', 'content_hash': 'source-hash'}
    return {**base, **extra}


def test_reference_in_body_does_not_create_article_and_raw_source_is_preserved():
    source = row()
    result = build_inventory([source], [])
    assert len(result.articles) == 1
    assert result.articles[0]['canonical_family'] == 'LAW::dieu_42'
    candidate = result.legal_unit_candidates[0]
    assert candidate['source_record'] == source
    assert candidate['body_sha256'] == hashlib.sha256(source['text'].encode()).hexdigest()
    assert candidate['source_locator'] == {'source_md': 'source.md', 'source_pdf': None,
                                           'page_start': 4, 'page_end': 5, 'pages': None}
    assert candidate['semantic_status'] == 'pending_proposition_review'
    assert candidate['split'] is None
    assert candidate['train_admitted'] is False


def test_fake_reference_heading_and_id_path_disagreement_fail_closed():
    bad = row(article='Điều 42, Điều 43')
    result = build_inventory([bad], [])
    assert result.row_dispositions[0]['disposition'] == 'quarantine_noncanonical_article_path'
    assert not result.articles
    with pytest.raises(ValueError, match='candidate_id_article_path_disagree'):
        build_inventory([row(article='Điều 43')], [])


def test_old_relation_eligibility_does_not_filter_inventory():
    source = row()
    relations = [{'chunk_id': source['chunk_id'], 'canonical_family': 'LAW::dieu_42',
                  'component_id': 'component-a', 'status': 'excluded_gold_component',
                  'eligible_for_rejudge_only': False, 'train_admitted': False}]
    result = build_inventory([source], relations)
    assert len(result.legal_unit_candidates) == 1
    assert result.legal_unit_candidates[0]['prior_relation_reference'] == relations[0]
    assert result.legal_unit_candidates[0]['split'] is None


def test_table_appendix_form_and_context_have_explicit_dispositions():
    rows = [row(), row('table::D::p1::row-1', None, level='table_fact', doc_id='D'),
            row('D::section::1', None, doc_id='D', level='section_or_paragraph'),
            row('D::form::1', None, doc_id='D', doc_role='blank_form'),
            row('D::appendix::1', None, doc_id='D', article_path={'appendix': 'I'})]
    result = build_inventory(rows, [])
    assert result.summary['all_candidate_rows'] == 5
    assert result.summary['disposition_rows'] == 5
    assert {x['disposition'] for x in result.row_dispositions} == {
        'canonical_article_candidate', 'table_fact_pending_review', 'context_without_canonical_article',
        'form_excluded_pending_review', 'appendix_pending_review'}
    assert len(result.legal_unit_candidates) == 3


def test_duplicate_ids_and_stale_relation_family_are_rejected():
    with pytest.raises(ValueError, match='duplicate_candidate_id'):
        build_inventory([row(), row()], [])
    with pytest.raises(ValueError, match='relation_family_disagree'):
        build_inventory([row()], [{'chunk_id': row()['chunk_id'], 'canonical_family': 'LAW::dieu_43'}])


def test_export_is_create_only_and_manifest_covers_exact_outputs(tmp_path):
    result = build_inventory([row()], [])
    out = tmp_path / 'inventory'
    export_inventory(result, out, execution_id='execution-1', inputs={})
    gate = json.loads((out / 'gate.json').read_text(encoding='utf8'))
    assert gate['execution_id'] == 'execution-1'
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf8'))
    for filename, digest in manifest['outputs'].items():
        assert hashlib.sha256((out / filename).read_bytes()).hexdigest() == digest
    before = (out / 'manifest.json').read_bytes()
    with pytest.raises(FileExistsError):
        export_inventory(result, out, execution_id='execution-2', inputs={})
    assert (out / 'manifest.json').read_bytes() == before


def test_full_candidate_v5_has_complete_structural_inventory():
    result = build_inventory(CORPUS, RELATIONS)
    assert result.summary['all_candidate_rows'] == 5616
    assert result.summary['canonical_article_rows'] == 5015
    assert result.summary['canonical_families'] == 507
    assert result.summary['disposition_rows'] == 5616
    assert result.summary['table_fact_rows'] == 582
    assert result.summary['train_admitted'] == 0
    assert result.summary['api_requests'] == 0
    assert {x['chunk_id'] for x in result.row_dispositions} == {
        json.loads(line)['chunk_id'] for line in CORPUS.read_text(encoding='utf8').splitlines()}


def _cli_inputs(tmp_path):
    source_dir, relation_dir = tmp_path / 'source', tmp_path / 'relations'
    source_dir.mkdir()
    relation_dir.mkdir()
    corpus = source_dir / 'source-corpus.candidate.jsonl'
    corpus.write_text(json.dumps(row('Việt-P1::dieu_42::0001', doc_id='Việt-P1'), ensure_ascii=False) + '\n', encoding='utf8')
    relations = relation_dir / 'chunk-decisions.json'
    relations.write_text('[]', encoding='utf8')
    for path in (corpus, relations):
        (path.parent / 'manifest.json').write_text(json.dumps({
            'outputs': {path.name: hashlib.sha256(path.read_bytes()).hexdigest()}}), encoding='utf8')
    return corpus, relations


def test_cli_exports_controlled_stop_with_ascii_json_under_windows_encoding(tmp_path):
    corpus, relations = _cli_inputs(tmp_path)
    output = tmp_path / 'inventory'
    completed = subprocess.run([
        sys.executable, str(ROOT / 'tools/data/build_legal_proposition_inventory.py'),
        '--corpus', str(corpus), '--relations', str(relations), '--output', str(output),
        '--harness-execution-id', 'fixture-attempt',
    ], env={**os.environ, 'PYTHONIOENCODING': 'cp1252'}, capture_output=True, check=False)
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout.decode('ascii'))
    assert payload['gate'] == 'STOP_NOT_MET_INVENTORY'
    assert json.loads((output / 'gate.json').read_text(encoding='utf8'))['execution_id'] == 'fixture-attempt'


def test_cli_rejects_stale_relation_output_before_export(tmp_path):
    corpus, relations = _cli_inputs(tmp_path)
    relations.write_text('[{}]', encoding='utf8')
    output = tmp_path / 'inventory'
    completed = subprocess.run([
        sys.executable, str(ROOT / 'tools/data/build_legal_proposition_inventory.py'),
        '--corpus', str(corpus), '--relations', str(relations), '--output', str(output),
        '--harness-execution-id', 'fixture-attempt',
    ], capture_output=True, check=False)
    assert completed.returncode != 0
    assert b'relation_output_hash_changed' in completed.stderr
    assert not output.exists()
