import copy
from tools.eval.rescore_identity_labels import rescore


def test_label_rescore_preserves_original_ranks_and_payload():
    rows = [{'id':'q','expected':['D::dieu_1::0001'],'post_rerank':['D::dieu_2::0002'],
             'pre_rerank_top50':['D::dieu_2::0002'], 'latency_ms':1,'reranker':{}}]
    original = {'rows':{'control':rows}}
    before = copy.deepcopy(original)
    result = rescore(original,[{'id':'q','relevant_chunk_ids':['D::dieu_2::0099']}])
    assert original == before
    assert result['changed_target_case_ids'] == ['q']
    updated = result['arms']['control']['rows'][0]
    assert updated['post_rerank'] == rows[0]['post_rerank']
    assert updated['metrics']['stable_recall_at_10'] == 1
    assert updated['metrics']['exact_recall_at_10'] == 0
