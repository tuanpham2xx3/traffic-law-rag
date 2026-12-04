from tools.data.question_pool_gemini_repair_worker import revise,packet

def test_or_alternative_remains_single_fact():
    r={'id':'s500_0199','query':'Q','facts':[],'positive_visible':'a) Xử lý, khắc phục trong phạm vi quản lý hoặc kiến nghị cơ quan quản lý đường bộ, người quản lý, sử dụng đường bộ xử lý, khắc phục kịp thời;','fact_revision_sha256':'old','draft_sha256':'old'}
    result=revise(r)
    assert len(result['facts'])==1
    assert ' hoặc ' in result['facts'][0]['fact']
    assert result['facts'][0]['quote'] in result['positive_visible']
    assert result['fact_revision_sha256']!='old'

def test_prompt_projection_never_serializes_token_arrays():
    r={'id':'a','query':'Q','facts':[],'positive_visible':'P','draft_sha256':'h','pair_token_ids':[1,2]}
    assert 'pair_token_ids' not in packet(r)
