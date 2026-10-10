import json
from pathlib import Path
from tools.eval.prepare_production_gold100 import family

ROOT=Path(__file__).resolve().parents[1]/'reports/production-candidate-20261010/P4/draft-v2'

def test_v2_sources_exclude_full_historical_inventory():
    manifest=json.loads((ROOT/'draft-manifest.json').read_text(encoding='utf-8'))
    rows=json.loads((ROOT/'source-selection.json').read_text(encoding='utf-8'))
    assert len(rows)==100
    assert len(manifest['exclusion_inputs'])>=60
    assert manifest['excluded_family_count']>=400
    assert len({r['source']['chunk_id'] for r in rows[:80]})==80
    assert manifest['all_selected_families_holdout_only']
    assert manifest['same_family_cases_not_statistically_independent']
    assert {family(r['source']['chunk_id']) for r in rows[:80]}==set(manifest['selected_families'])

def test_v2_pdf_bounds_not_mislabeled_as_source_approval():
    report=json.loads((ROOT/'pdf-source-audit.json').read_text(encoding='utf-8'))
    assert len(report['rows'])==80 and report['resolved']==80
    assert not report['legal_or_visual_approval']
    assert all(1<=r['page_start']<=r['page_end']<=r['page_count'] for r in report['rows'])
