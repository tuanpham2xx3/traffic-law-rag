import pytest
from tools.eval.finalize_source_aware_benchmark import check_scores


def meta(applied=True):
    return {'applied': applied, 'fallback': None if applied else 'timeout', 'latency_ms': 1.0}


def row(score=1.0):
    return {'chunk_id': 'a', 'source_rank': 1, 'reranker_score': score}


def test_actual_score_inventory():
    check_scores([row()], ['a'], meta(), True)


@pytest.mark.parametrize('score', [True, float('nan'), float('inf'), '1'])
def test_bad_scores_fail(score):
    with pytest.raises(ValueError): check_scores([row(score)], ['a'], meta(), True)


def test_full_union_requires_every_source():
    with pytest.raises(ValueError): check_scores([row()], ['a', 'b'], meta(), True)


def test_score_sort_must_be_reproducible():
    with pytest.raises(ValueError):
        check_scores([row(0), {'chunk_id': 'b', 'source_rank': 2, 'reranker_score': 1}], ['a', 'b'], meta(), True)


def test_fallback_cannot_reorder():
    with pytest.raises(ValueError): check_scores([{'chunk_id': 'b'}], ['a'], meta(False), True)


def test_source_rank_drift():
    value = row(); value['source_rank'] = 2
    with pytest.raises(ValueError): check_scores([value], ['a'], meta(), True)
