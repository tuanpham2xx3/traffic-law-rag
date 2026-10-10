import json

import pytest

from tools.eval.assemble_production_gold100 import load_author_results


def write_results(path, results):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'results': results}), encoding='utf-8')


def originals(root, error='TimeoutError'):
    rows=[{'id':f'job_{i}', 'ok':i!=0, 'response':{'cases':[]}} for i in range(20)]
    rows[0]['error_class']=error
    write_results(root/'author-local-38-high-results.json', rows)
    return rows


def recovery(job='job_0', ok=True):
    return {'id':job, 'ok':ok, 'response':{'cases':[]}}


def test_fallback_preserves_initial_failure_and_provenance(tmp_path):
    originals(tmp_path, 'ProviderError')
    source=tmp_path/'author-local-38-high-results.json'
    before=source.read_bytes()
    write_results(tmp_path/'author-fallback-results.json', [recovery()])
    rows=load_author_results(tmp_path)
    assert len(rows)==21 and rows[0]['ok'] is False
    assert rows[0]['error_class']=='ProviderError'
    assert rows[-1]['assembly_provenance']['attempt']=='fallback'
    assert source.read_bytes()==before


def test_timeout_recovery_accepts_arbitrary_directory_suffix(tmp_path):
    originals(tmp_path)
    write_results(tmp_path/'timeout-recovery-new/author-local-38-high-results.json', [recovery()])
    assert load_author_results(tmp_path)[-1]['assembly_provenance']['attempt']=='timeout_recovery'


@pytest.mark.parametrize('job', ['job_1', 'unknown'])
def test_recovery_rejects_successful_or_unknown_jobs(tmp_path, job):
    originals(tmp_path)
    write_results(tmp_path/'author-fallback-results.json', [recovery(job)])
    with pytest.raises(ValueError, match='invalid_recovery_scope'):
        load_author_results(tmp_path)


def test_timeout_scope_does_not_allow_other_failure(tmp_path):
    originals(tmp_path, 'ProviderError')
    write_results(tmp_path/'timeout-recovery-v2/author-local-38-high-results.json', [recovery()])
    with pytest.raises(ValueError, match='invalid_timeout_recovery_scope'):
        load_author_results(tmp_path)


def test_failed_transport_retry_can_have_one_explicit_fallback(tmp_path):
    originals(tmp_path)
    write_results(tmp_path/'timeout-recovery-v1/author-local-38-high-results.json', [recovery(ok=False)])
    write_results(tmp_path/'author-fallback-results.json', [recovery()])
    rows=load_author_results(tmp_path)
    assert len(rows)==22
    assert [r['ok'] for r in rows if r['id']=='job_0']==[False, False, True]


def test_successful_transport_retry_blocks_fallback(tmp_path):
    originals(tmp_path)
    write_results(tmp_path/'timeout-recovery-v1/author-local-38-high-results.json', [recovery()])
    write_results(tmp_path/'author-fallback-results.json', [recovery()])
    with pytest.raises(ValueError, match='duplicate_recovery_job'):
        load_author_results(tmp_path)


def test_second_transport_retry_blocked_even_after_failure(tmp_path):
    originals(tmp_path)
    write_results(tmp_path/'timeout-recovery-v1/author-local-38-high-results.json', [recovery(ok=False)])
    write_results(tmp_path/'timeout-recovery-v2/author-local-38-high-results.json', [recovery()])
    with pytest.raises(ValueError, match='duplicate_recovery_job'):
        load_author_results(tmp_path)


def test_duplicate_fallback_jobs_blocked(tmp_path):
    originals(tmp_path)
    write_results(tmp_path/'author-fallback-results.json', [recovery(ok=False), recovery()])
    with pytest.raises(ValueError, match='duplicate_recovery_job'):
        load_author_results(tmp_path)


def test_incomplete_original_jobs_fail_before_recovery(tmp_path):
    rows=originals(tmp_path)
    write_results(tmp_path/'author-local-38-high-results.json', rows[:-1])
    with pytest.raises(ValueError, match='author_jobs_incomplete'):
        load_author_results(tmp_path)


def test_duplicate_original_ids_fail(tmp_path):
    rows=originals(tmp_path)
    rows[1]['id']=rows[0]['id']
    write_results(tmp_path/'author-local-38-high-results.json', rows)
    with pytest.raises(ValueError, match='duplicate_original_job_id'):
        load_author_results(tmp_path)
