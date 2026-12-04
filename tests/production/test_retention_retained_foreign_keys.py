"""Retained children keep expired parents; cleanup never disables foreign keys."""
import time

import pytest

from traffic_rag.storage.sqlite import SQLiteStore


def seed(tmp_path):
    store=SQLiteStore(tmp_path/'runtime.sqlite3');store.migrate()
    now=time.time()
    store.create_session(session_hash='s',csrf_hash='c',expires_at=now-90000)
    with store.connect() as conn:
        conn.execute("INSERT INTO request_status(request_id,session_hash,status,created_at,updated_at,result_json) VALUES ('r','s','completed',?,?,'{}')",(now-10000,now-10000))
    return store,now


def test_retained_feedback_blocks_request_and_session_cleanup_then_expires(tmp_path):
    store,now=seed(tmp_path)
    with store.connect() as conn:
        conn.execute("INSERT INTO feedback(feedback_id,session_hash,request_id,rating,categories_json,expires_at,created_at) VALUES ('f','s','r',1,'[]',?,?)",(now+100,now))
    result=store.cleanup_expired(now=now,request_result_ttl_seconds=3600,session_ttl_seconds=60,feedback_ttl_seconds=90*86400)
    assert result['request_status']==result['sessions']==0
    with store.connect() as conn:
        assert conn.execute('PRAGMA foreign_keys').fetchone()[0]==1
        assert conn.execute('SELECT COUNT(*) FROM feedback').fetchone()[0]==1
        assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]
    # The normal child TTL subsequently permits collection of both parents.
    result=store.cleanup_expired(now=now+101,request_result_ttl_seconds=3600,session_ttl_seconds=60)
    assert result['feedback']==result['request_status']==result['sessions']==1


@pytest.mark.parametrize('idempotency_ttl',[None,3600])
def test_retained_idempotency_keeps_session_even_when_request_removed(tmp_path,idempotency_ttl):
    store,now=seed(tmp_path)
    with store.connect() as conn:
        conn.execute("INSERT INTO idempotency(session_hash,idempotency_hash,request_id,created_at) VALUES ('s','i','r',?)",(now,))
    result=store.cleanup_expired(now=now,request_result_ttl_seconds=3600,session_ttl_seconds=60,idempotency_ttl_seconds=idempotency_ttl)
    assert result['request_status']==1 and result['sessions']==0
    with store.connect() as conn:
        assert conn.execute('SELECT COUNT(*) FROM idempotency').fetchone()[0]==1
        assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]
    result=store.cleanup_expired(now=now+3601,request_result_ttl_seconds=3600,session_ttl_seconds=60,idempotency_ttl_seconds=3600)
    assert result['idempotency']==result['sessions']==1
