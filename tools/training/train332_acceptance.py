"""Conservative result gate; a test gain cannot hide validation regression."""
from __future__ import annotations

METRICS=('MRR@10','nDCG@10','all_hit@3')

def decide(baseline_validation,candidate_validation,baseline_test,candidate_test,*,tolerance=1e-9):
    validation_regressions=[k for k in METRICS if candidate_validation[k]<baseline_validation[k]-tolerance]
    test_regressions=[k for k in METRICS if candidate_test[k]<baseline_test[k]-tolerance]
    if validation_regressions:
        gate='RETAIN_CURRENT_BASELINE_VALIDATION_REGRESSION'
    elif test_regressions:
        gate='RETAIN_CURRENT_BASELINE_TEST_REGRESSION'
    elif candidate_test['MRR@10']<=baseline_test['MRR@10']+tolerance:
        gate='RETAIN_CURRENT_BASELINE_NO_MRR_GAIN'
    else:
        gate='EXPERIMENTAL_CANDIDATE_REQUIRES_SERVING_EVALUATION'
    return {'gate':gate,'validation_regressions':validation_regressions,'test_regressions':test_regressions,
            'production_promoted':False,'wrong_accept_measured':False,
            'reason':'Validation must be nonregressing before a test improvement can qualify as experimental; serving acceptance remains separate.'}
