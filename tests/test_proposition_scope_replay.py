import json
import pytest
from tools.eval.prepare_deterministic_support import prepare as base_prepare
from tools.eval.proposition_scope_replay import prepare,verify,POLICY


def parents(tmp_path):
    f=tmp_path/'fixture.json'
    f.write_text(json.dumps({'cases':[{'id':'x','question':'What?','draft':'A.',
        'cited_ids':['s'],'admitted_chunks':[{'chunk_id':'s','text':'A.'}],
        'expected_supported':True}]}),encoding='utf-8')
    parent=tmp_path/'parent'
    base_prepare(parent,f)
    return parent,f


def test_scope_same_inputs_explicit_policy(tmp_path):
    parent,f=parents(tmp_path)
    root=tmp_path/'scope'
    assert prepare(parent,root,f)['new_extraction_calls']==0
    verify(root)
    assert (root/'contracts.json').read_bytes()==(parent/'contracts.json').read_bytes()
    jobs=json.loads((root/'review-jobs.json').read_text(encoding='utf-8'))
    assert jobs[0]['prompt'].startswith(POLICY)
    assert 'expected_supported' not in jobs[0]['prompt']
    assert 'User questions are not legal evidence' in POLICY
    assert 'explicit wrong subject' in POLICY
    with pytest.raises(ValueError,match='immutable_run_exists'):
        prepare(parent,root,f)
    (root/'review-jobs.json').write_text('[]',encoding='utf-8')
    with pytest.raises(ValueError,match='scope_policy_drift'):
        verify(root)


def test_reject_parent_drift_before_create(tmp_path):
    parent,f=parents(tmp_path)
    (parent/'partitions.json').write_text('[]',encoding='utf-8')
    root=tmp_path/'scope'
    with pytest.raises(ValueError,match='parent_review_drift'):
        prepare(parent,root,f)
    assert not root.exists()
