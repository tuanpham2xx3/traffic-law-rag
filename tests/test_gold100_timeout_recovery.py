import json
import sys
import pytest
from tools.eval import prepare_gold100_timeout_recovery as recovery


@pytest.fixture
def draft(tmp_path):
    (tmp_path/'author-jobs.json').write_text(json.dumps([
        {'id':'one','prompt':'first'},{'id':'two','prompt':'second'}]),encoding='utf-8')
    (tmp_path/'author-local-38-high-results.json').write_text(json.dumps({'results':[
        {'id':'one','ok':False,'error_class':'TimeoutError'},
        {'id':'two','ok':True}]}),encoding='utf-8')
    return tmp_path


def invoke(monkeypatch,draft,*args):
    monkeypatch.setattr(sys,'argv',['recovery','--draft-dir',str(draft),*args])
    recovery.main()


def test_selection_unknown_and_non_timeout_are_rejected(draft,monkeypatch):
    with pytest.raises(ValueError,match='unknown_requested_job'):
        invoke(monkeypatch,draft,'--job-id','missing')
    with pytest.raises(ValueError,match='requested_job_not_timeout'):
        invoke(monkeypatch,draft,'--job-id','two')
    invoke(monkeypatch,draft,'--job-id','one','--output-name','timeout-recovery-selected')
    rows=json.loads((draft/'timeout-recovery-selected/author-jobs.json').read_text())
    assert [row['id'] for row in rows]==['one']


def test_existing_retry_reservation_blocks_second_retry(draft,monkeypatch):
    prior=draft/'timeout-recovery-old';prior.mkdir()
    (prior/'author-jobs.json').write_text(json.dumps([{'id':'one'}]),encoding='utf-8')
    with pytest.raises(ValueError,match='transport_retry_already_reserved'):
        invoke(monkeypatch,draft,'--output-name','timeout-recovery-new')
    assert not (draft/'timeout-recovery-new').exists()


def test_createonly_and_invalid_paths(draft,monkeypatch):
    output=draft/'timeout-recovery-v1';output.mkdir()
    with pytest.raises(FileExistsError,match='immutable_recovery_output'):
        invoke(monkeypatch,draft)
    for name in ('../timeout-recovery-out','timeout-recovery-a/b','other'):
        with pytest.raises(ValueError,match='invalid_output_name'):
            invoke(monkeypatch,draft,'--output-name',name)


def test_failed_fallback_not_treated_as_success(draft,monkeypatch):
    (draft/'author-fallback-results.json').write_text(json.dumps({'results':[
        {'id':'one','ok':False}]}),encoding='utf-8')
    invoke(monkeypatch,draft)
    assert (draft/'timeout-recovery-v1/author-jobs.json').exists()
