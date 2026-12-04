import pytest
from tools.eval import unit_verification_trial as trial
from tools.eval.proposition_shadow import read
from test_bounded_response_policy_v2 import fixture


def test_contrast_reports_do_not_promote_and_preserve_failed_positive_controls(tmp_path, monkeypatch):
    monkeypatch.setattr(trial, 'ROOT', tmp_path/'run')
    trial.control_replay()
    report=read(trial.ROOT/'contrast16/report.json')
    assert report['false_accepts_before']==1 and report['false_accepts_after']==0
    assert report['positive_rejections_after']==3
    assert len(report['rows'])==16 and report['provider_calls']==0
    with pytest.raises(ValueError,match='immutable_run_exists'):
        trial.control_replay()


def test_verifier_only_adds_rejection_on_attested_conditional_inversion():
    kw=fixture()
    c=kw['chunks'][0]
    before,after=trial.verifier(kw['question'],c['text'].replace('thì không được','thì được'),[c['chunk_id']],[c])
    assert before['verdict']=='passed' and after['verdict']=='rejected'
    assert not after['conditional_contradiction_guard']['can_grant_pass']
