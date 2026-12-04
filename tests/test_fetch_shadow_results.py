import hashlib
from copy import deepcopy
import pytest
from tools.eval.fetch_shadow_results import check


def fixture():
    jobs=[{'id':'a','prompt':'p'},{'id':'b','prompt':'q'}]
    data={'provider':'antigravity','model':'gemini-3.7-flash-medium',
          'max_output_tokens':3072,'timeout_seconds':60,
          'results':[{'id':'a','prompt_sha256':hashlib.sha256(b'p').hexdigest(),'ok':False}]}
    return data,jobs


def test_completed_errors_retained_not_retried():
    d,j=fixture();assert check(d,j)['completed']==1
    d['results'].append({'id':'b','prompt_sha256':hashlib.sha256(b'q').hexdigest(),'ok':True})
    assert check(d,j)=={'completed':2,'total':2,'complete':True,'transport_ok':1,'new_provider_calls':0}


@pytest.mark.parametrize('field,value',[('provider','aistudio'),('max_output_tokens',6144),('timeout_seconds',120)])
def test_policy_drift_rejected(field,value):
    d,j=fixture();d[field]=value
    with pytest.raises(ValueError,match='provider_policy_drift'):check(d,j)


def test_duplicate_or_unknown_results_rejected():
    d,j=fixture();d['results'].append(deepcopy(d['results'][0]))
    with pytest.raises(ValueError,match='result_identity'):check(d,j)
    d,j=fixture();d['results'][0]['id']='unknown'
    with pytest.raises(ValueError,match='result_identity'):check(d,j)
