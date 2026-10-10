import json
from pathlib import Path
from tools.eval.prepare_production_gold100 import family

ROOT=Path(__file__).resolve().parents[1]/'reports/production-candidate-20261010/P4'

def test_family_keeps_article_and_merges_law_parts():
    assert family('LAW-TTATGTDB-2024-P1::dieu_5::khoan_1::0001')=='LAW-TTATGTDB-2024::dieu_5'

def test_draft_has_100_slots_not_fake_approval():
    rows=json.loads((ROOT/'source-selection.json').read_text(encoding='utf-8'))
    assert len(rows)==100 and len({r['id'] for r in rows})==100
    assert all(r.get('review_status')!='approved' for r in rows)
    assert sum('source' in r for r in rows)==80
    assert len({r['source']['split_family'] for r in rows[:80]})==80

def test_author_queries_only_source_no_prior_answers():
    jobs=json.loads((ROOT/'author-jobs.json').read_text(encoding='utf-8'))
    assert len(jobs)==20 and len({r['id'] for r in jobs})==20
    assert all('source_quote' in job['prompt'] for job in jobs)

def test_manifest_never_claims_independent_approval():
    data=json.loads((ROOT/'draft-manifest.json').read_text(encoding='utf-8'))
    assert data['status']=='draft_source_bound_not_approved'
    assert data['semantic_independence_not_yet_verified']
