import importlib


def test_query_equivalence_units_union_only_reviewed_full_equivalence_pairs():
    m=importlib.import_module('tools.data.freeze_train432_nested_subsets')
    rows=[{'id':'a'},{'id':'b'},{'id':'c'}]
    old=m.load_jsonl
    try:
        m.load_jsonl=lambda path: [{'disposition':'full_equivalence','query_ids':['a','b']}]
        units=m._query_equivalence_groups(rows)
    finally:
        m.load_jsonl=old
    assert units['a']==units['b']
    assert units['c'] not in {units['a'],units['b']}


def test_actual_nested_sets_are_150_300_432_and_pair_complete():
    m=importlib.import_module('tools.data.freeze_train432_nested_subsets')
    stages=m.build()
    ids={name:{r['id'] for r in data['questions.jsonl']} for name,data in stages.items()}
    assert (len(ids['S150']),len(ids['S300']),len(ids['S432']))==(150,300,432)
    assert ids['S150'] < ids['S300'] < ids['S432']
    for name,data in stages.items():
        assert all(p['query_id'] in ids[name] for p in data['train-pairs.jsonl'])
        assert len({u for r in data['selection.jsonl'] for u in r['fact_coverage_unit_ids']})==data['summary.json']['coverage_units']
