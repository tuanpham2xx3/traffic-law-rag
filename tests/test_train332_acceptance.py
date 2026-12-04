from tools.training.train332_acceptance import decide


def scores(mrr,ndcg=1.0,all_hit=1.0):
    return {'MRR@10':mrr,'nDCG@10':ndcg,'all_hit@3':all_hit}


def test_test_gain_cannot_override_validation_regression():
    result=decide(scores(1.0,.986507159,.9),scores(.975,.969819397,.9),scores(.972222222,.979496097),scores(1.0))
    assert result['gate']=='RETAIN_CURRENT_BASELINE_VALIDATION_REGRESSION'
    assert result['production_promoted'] is False


def test_nonregressing_validation_and_test_gain_is_experimental_only():
    result=decide(scores(.8,.8),scores(.8,.81),scores(.75,.8),scores(.8,.82))
    assert result['gate']=='EXPERIMENTAL_CANDIDATE_REQUIRES_SERVING_EVALUATION'
    assert result['production_promoted'] is False


def test_no_measured_gain_retains_baseline():
    result=decide(scores(.8),scores(.8),scores(.8),scores(.8))
    assert result['gate']=='RETAIN_CURRENT_BASELINE_NO_MRR_GAIN'


def test_test_ndcg_regression_is_not_accepted():
    result=decide(scores(.8,.8),scores(.8,.8),scores(.8,.85),scores(.9,.8))
    assert result['gate']=='RETAIN_CURRENT_BASELINE_TEST_REGRESSION'
