import json

from tools.data.resume_proposition_review import combined_usage, recover_completed


def test_usage_retains_prior_requests_failures_and_unknown_tokens(tmp_path):
    roots=[tmp_path/'old',tmp_path/'new']
    for root in roots:(root/'raw').mkdir(parents=True)
    (roots[0]/'raw/api-a.request.json').write_text(json.dumps({'token_reservation_proxy':100}),encoding='utf8')
    (roots[0]/'raw/api-a.json').write_text(json.dumps({'ok':False}),encoding='utf8')
    result=combined_usage(roots)
    assert result['reserved_requests']==1
    assert result['unknown_usage_reservation_proxy']==100
    assert result['consecutive_failures']==1


def test_recovery_rebuilds_completed_labels_from_actual_prior_raw():
    from pathlib import Path
    old=Path('reports/reranker-balanced-v1/P2-propositions-v4')
    result=recover_completed(old)
    assert len(result['propositions'])==98
    assert len(result['completed_families'])==19
    assert result['unprocessed_families']==40
    assert all(p['train_admitted'] is False for p in result['propositions'])


def test_recursive_recovery_retains_all_judged_facts_and_unjudged_author():
    from pathlib import Path
    result=recover_completed(Path('reports/reranker-balanced-v1/P2-propositions-v5'))
    assert len(result['propositions'])==287
    assert len(result['completed_families'])==53
    assert result['unprocessed_families']==6
    assert len(result['pending_authors'])==0


def test_completed_wave_reconstructs_all59_articles_without_train_admission():
    from pathlib import Path
    result=recover_completed(Path('reports/reranker-balanced-v1/P2-propositions-v6'))
    assert len(result['completed_families'])==59
    assert result['unprocessed_families']==0
    assert len(result['propositions'])==327
    assert all(p['review_status']=='silver' and p['train_admitted'] is False and
               p['pair_384_visibility_verified'] is False for p in result['propositions'])
