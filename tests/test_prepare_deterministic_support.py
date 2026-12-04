import json
import pytest

from tools.eval.prepare_deterministic_support import prepare


def test_explicit_zero_call_provenance(tmp_path):
    fixture=tmp_path/'fixture.json'
    fixture.write_text(json.dumps({'cases':[{'id':'x','question':'What?','draft':'A. B.',
        'cited_ids':['s'],'admitted_chunks':[{'chunk_id':'s','text':'A. B.'}],
        'expected_supported':True}]}),encoding='utf-8')
    root=tmp_path/'run'
    out=prepare(root,fixture)
    assert out=={'planned_drafts':1,'partitions_valid':1,'extraction_model_calls':0,'review_jobs':1}
    data=json.loads((root/'extract-results.json').read_text(encoding='utf-8'))
    assert data['model'] is None and data['model_calls']==0
    row=data['results'][0]
    assert row['usage'] is None and row['planned_extraction_prompt_executed'] is False
    assert row['origin']=='deterministic_partition_not_provider'
    assert ''.join(s['quote'] for s in row['response']['segments'])=='A. B.'
    assert all(s['kind']=='factual' for s in row['response']['segments'])
    before=(root/'extract-results.json').read_bytes()
    with pytest.raises(ValueError,match='run_exists'):
        prepare(root,fixture)
    assert (root/'extract-results.json').read_bytes()==before
