import hashlib
import json
import pytest
from tools.eval import candidate_review_jobs as j


def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(j,'ROOT',tmp_path);monkeypatch.setattr(j,'verify',lambda:None)
    jobs=[{'id':'support::q','prompt':'support prompt'},{'id':'complete::q','prompt':'complete prompt'}]
    (tmp_path/'review-jobs.json').write_text(json.dumps(jobs),encoding='utf-8')
    j.prepare()
    for stage,job in zip(('support','complete'),jobs):
        result={'provider':'antigravity','model':'gemini-3.7-flash-medium','max_output_tokens':3072,'timeout_seconds':60,
            'results':[{'id':job['id'],'prompt_sha256':hashlib.sha256(job['prompt'].encode()).hexdigest(),
                        'ok':True,'response':{'original':'unchanged'}}]}
        (tmp_path/(stage+'-results.json')).write_text(json.dumps(result),encoding='utf-8')
    return jobs


def test_merge_keeps_raw_response_and_original_job_order(tmp_path,monkeypatch):
    jobs=setup(tmp_path,monkeypatch);r=j.merge();assert r['merged']==2 and r['new_provider_calls']==0
    rows=json.loads((tmp_path/'review-results.json').read_text())['results']
    assert [r['id'] for r in rows]==[x['id'] for x in jobs]
    assert all(r['response']=={'original':'unchanged'} for r in rows)


@pytest.mark.parametrize('mutation',[
    lambda p:p.update(results=[]),
    lambda p:p['results'][0].update(prompt_sha256='wrong'),
    lambda p:p.update(model='different'),
    lambda p:p['results'].append(p['results'][0]),
])
def test_partial_wrong_prompt_policy_or_duplicate_fail(tmp_path,monkeypatch,mutation):
    setup(tmp_path,monkeypatch);path=tmp_path/'support-results.json';p=json.loads(path.read_text());mutation(p);path.write_text(json.dumps(p))
    with pytest.raises(ValueError):j.merge()
    assert not (tmp_path/'review-results.json').exists()


def test_parent_job_drift_rejected(tmp_path,monkeypatch):
    setup(tmp_path,monkeypatch);(tmp_path/'review-jobs.json').write_text('[]')
    with pytest.raises(ValueError):j.merge()
