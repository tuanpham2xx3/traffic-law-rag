import json
from pathlib import Path

from tools.data.diagnose_split_capacity import diagnostic


def test_counterfactuals_reproduce_frozen_baseline_and_never_admit_data():
    report = diagnostic()
    root = Path('reports/reranker-balanced-v1/P1-split-v3')
    baseline = json.loads((root / 'summary.json').read_text(encoding='utf8'))
    scenarios = {r['label']: r for r in report['scenarios']}
    assert scenarios['baseline_v3']['canonical_family_splits'] == baseline['metrics']['family_splits']
    assert report['source_or_eligibility_modified'] is False
    assert scenarios['remove_cross_document_symbol_reference_conservative']['default_cap_train_query_bound'] == 108
    assert all(r['prior_groups_retained'] for r in report['scenarios'])
    assert all(r['not_an_approved_split'] for r in report['scenarios'][1:])
