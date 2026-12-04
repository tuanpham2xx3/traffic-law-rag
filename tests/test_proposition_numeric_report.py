import hashlib
import json

import pytest

from tools.eval.proposition_numeric_report import report
from tools.eval.proposition_shadow import main


def make_run(tmp_path, result='supported'):
    source = tmp_path / 'fixture.json'
    source.write_text(json.dumps({'cases': [{'id': 'a', 'question': 'How many points?', 'draft': '21 điểm', 'cited_ids': ['c'], 'admitted_chunks': [{'chunk_id': 'c', 'text': '21 điểm'}], 'expected_supported': True}]}), encoding='utf-8')
    root = tmp_path / 'run'
    main('prepare', root, source)
    job = json.loads((root / 'extract-jobs.json').read_text(encoding='utf-8'))[0]
    payload = {'segments': [{'quote': '21 điểm', 'kind': 'factual', 'subject': 'driver', 'action': 'pass', 'conditions': '', 'quantities': []}]}
    extraction = {'id': 'a', 'ok': True, 'prompt_sha256': hashlib.sha256(job['prompt'].encode()).hexdigest(), 'response': payload}
    (root / 'extract-results.json').write_text(json.dumps({'results': [extraction]}), encoding='utf-8')
    main('review-prepare', root, source)
    job = json.loads((root / 'review-jobs.json').read_text(encoding='utf-8'))[0]
    review = {'checks': [{'id': 'p1', 'status': result, 'bindings': [{'chunk_id': 'c', 'source_quote': '21 điểm'}] if result == 'supported' else [], 'reason': 'fixture'}]}
    output = {'id': 'a', 'ok': True, 'prompt_sha256': hashlib.sha256(job['prompt'].encode()).hexdigest(), 'response': review}
    (root / 'review-results.json').write_text(json.dumps({'results': [output]}), encoding='utf-8')
    return root


def test_numeric_report_is_advisory_only_and_provenance_checked(tmp_path):
    root = make_run(tmp_path)
    assert report(root) == {'rows': 1, 'supported_propositions_audited': 1, 'propositions_requiring_review': 0}
    saved = json.loads((root / 'numeric-diagnostics.json').read_text(encoding='utf-8'))
    assert saved['may_override_guard'] is False and saved['semantic_role_unverified']
    assert saved['rows'][0]['diagnostics'][0]['audit']['diagnostics'][0]['status'] == 'lexical_match_not_entailment'
    with pytest.raises(ValueError, match='immutable_output_exists'):
        report(root)


def test_unsupported_claim_is_not_counted_as_numeric_pass(tmp_path):
    root = make_run(tmp_path, 'unsupported')
    assert report(root)['supported_propositions_audited'] == 0


def test_provider_failure_stays_visible(tmp_path):
    root = make_run(tmp_path)
    (root / 'review-results.json').write_text('{"results":[]}', encoding='utf-8')
    assert report(root)['supported_propositions_audited'] == 0
    row = json.loads((root / 'numeric-diagnostics.json').read_text(encoding='utf-8'))['rows'][0]
    assert not row['review_evaluated'] and row['error_class']


@pytest.mark.parametrize('path', ['contracts.json', 'partitions.json'])
def test_numeric_report_rejects_drift(tmp_path, path):
    root = make_run(tmp_path)
    (root / path).write_text('[]')
    with pytest.raises(ValueError, match='drift'):
        report(root)
