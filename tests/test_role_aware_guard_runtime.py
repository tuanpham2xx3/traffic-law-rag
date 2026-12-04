"""Exercise opt-in runtime wiring without real provider calls."""
import pytest
import traffic_rag.runtime as runtime_module
from traffic_rag.runtime.gemini import MockGeminiProvider
from test_traffic_rag_runtime_api import _runtime, LegalCandidateRetriever


@pytest.mark.parametrize('enabled',[False,True])
def test_runtime_applies_role_guard_only_when_enabled(tmp_path,monkeypatch,enabled):
    monkeypatch.setenv('TRAFFIC_RAG_RF15_ENABLED','true')
    monkeypatch.setenv('TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE','serve')
    monkeypatch.setenv('TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD',str(enabled))
    retriever=LegalCandidateRetriever()
    provider=MockGeminiProvider(responses=[{
        'answer':'Nếu thông tin bản chà số máy, số khung không đúng với thông tin đã kê khai thì chủ xe phải mang xe đến cơ quan đăng ký xe để kiểm tra.',
        'citations':[retriever.CHUNK_ID]}])
    calls=[];original=runtime_module.apply_numeric_roles
    def counted(*args,**kwargs):
        calls.append(kwargs)
        return original(*args,**kwargs)
    monkeypatch.setattr(runtime_module,'apply_numeric_roles',counted)
    result=_runtime(tmp_path,provider,retriever=retriever).answer({
        'request_id':'role-guard-runtime','query':'Dang ky xe truc tuyen lan dau co phai mang xe den kiem tra khong?'})
    assert result['ok'] is True
    assert len(calls)==int(enabled)
    assert len(provider.calls)==1


def test_guard_rollback_does_not_reuse_enabled_cache(tmp_path,monkeypatch):
    monkeypatch.setenv('TRAFFIC_RAG_RF15_ENABLED','true')
    monkeypatch.setenv('TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE','serve')
    retriever=LegalCandidateRetriever()
    response={'answer':'Nếu thông tin bản chà số máy, số khung không đúng với thông tin đã kê khai thì chủ xe phải mang xe đến cơ quan đăng ký xe để kiểm tra.',
              'citations':[retriever.CHUNK_ID]}
    provider=MockGeminiProvider(responses=[response,response])
    runtime=_runtime(tmp_path,provider,retriever=retriever)
    query='Dang ky xe truc tuyen lan dau co phai mang xe den kiem tra khong?'
    monkeypatch.setenv('TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD','true')
    first=runtime.answer({'request_id':'role-cache-on','query':query})
    monkeypatch.setenv('TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD','false')
    second=runtime.answer({'request_id':'role-cache-off','query':query})
    assert first['ok'] and second['ok']
    assert len(provider.calls)==2 and not second['meta']['cache_hit']
    assert first['meta']['cache_identity']['cache_key_sha256']!=second['meta']['cache_identity']['cache_key_sha256']
