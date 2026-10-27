import json
import pytest
from tools.data.revision_review_client import RevisionClient


def setup_client(tmp_path, limit=2):
    (tmp_path/'budget.json').write_text(json.dumps({'request_limit':limit,'reported_token_limit':100000,'model':'test','timeout_seconds':600}), encoding='utf-8')
    (tmp_path/'admission-gate.json').write_text(json.dumps({'gate':'PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE','inputs':{}}), encoding='utf-8')
    def send(prompt,name):
        result={'ok':True,'model':'test','response':{},'usage':{'total_tokens':10}}
        (tmp_path/'raw'/(name+'.json')).write_text(json.dumps(result),encoding='utf-8')
        return result
    return RevisionClient(tmp_path,send=send)


def test_cache_does_not_spend_again(tmp_path):
    c=setup_client(tmp_path)
    assert c.request('hello','s')[0]['ok']
    c.request('hello','s')
    assert c.usage()['reserved_or_sent_requests']==1


def test_hold_blocks_before_reservation(tmp_path):
    c=setup_client(tmp_path)
    (tmp_path/'admission-gate.json').write_text('{"gate":"STOP"}',encoding='utf-8')
    with pytest.raises(RuntimeError,match='SOURCE_GATE'):
        c.request('hello','s')
    assert c.usage()['reserved_or_sent_requests']==0


def test_limit_and_restart_fail_closed(tmp_path):
    c=setup_client(tmp_path,1)
    c.request('hello','s')
    with pytest.raises(RuntimeError,match='BUDGET'):
        setup_client(tmp_path,1).request('other','s')


def test_changed_input_hash_blocks(tmp_path):
    import hashlib
    c=setup_client(tmp_path)
    src=tmp_path/'source';src.write_text('old',encoding='utf-8')
    (tmp_path/'admission-gate.json').write_text(json.dumps({'gate':'PASS_CONSERVATIVE_RELATIONS_FOR_REJUDGE','inputs':{str(src):hashlib.sha256(src.read_bytes()).hexdigest()}}),encoding='utf-8')
    src.write_text('new',encoding='utf-8')
    with pytest.raises(ValueError,match='input_changed'):
        c.request('hello','s')


def test_budget_cannot_change_on_restart(tmp_path):
    setup_client(tmp_path,2)
    with pytest.raises(ValueError,match='Immutable input changed'):
        setup_client(tmp_path,3)


def test_failures_persist_across_restart(tmp_path):
    c=setup_client(tmp_path,9)
    def fail(prompt,name):
        result={'ok':False,'model':'test','error':'HTTPError'}
        (tmp_path/'raw'/(name+'.json')).write_text(json.dumps(result),encoding='utf-8')
        return result
    c.send=fail
    for i in range(3):c.request(str(i),'s')
    with pytest.raises(RuntimeError,match='PROVIDER'):
        RevisionClient(tmp_path,send=fail).request('four','s')
    assert c.usage()['reserved_or_sent_requests']==3


def test_inflight_partial_response_keeps_reservation(tmp_path):
    c=setup_client(tmp_path)
    (tmp_path/'raw'/'api-test.request.json').write_text('{"token_reservation_proxy":100}',encoding='utf-8')
    (tmp_path/'raw'/'api-test.json').write_text('{',encoding='utf-8')
    assert c.usage()['pending_or_interrupted_requests']==1
    assert c.usage()['pending_token_reservation_proxy']==100


def test_child_revision_shares_parent_budget(tmp_path):
    c=setup_client(tmp_path,1)
    c.request('old','s')
    child=tmp_path/'scope-v2';child.mkdir()
    (child/'budget.json').write_bytes((tmp_path/'budget.json').read_bytes())
    (child/'admission-gate.json').write_bytes((tmp_path/'admission-gate.json').read_bytes())
    (child/'billing.json').write_text(json.dumps({'root':str(tmp_path)}),encoding='utf-8')
    with pytest.raises(RuntimeError,match='BUDGET'):
        RevisionClient(child,send=lambda a,b:None).request('new','s')
