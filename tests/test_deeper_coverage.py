import pytest
from tools.data.prepare_deeper_coverage import select_deeper_sources, DEEP_EXTRACT, DEEP_JUDGE
from tools.data.run_deeper_coverage import is_prior_fact


def test_only_explicit_more_sources_with_headroom():
    packets=[{'id':'a','source_family':'F'}, {'id':'b','source_family':'G'}, {'id':'c','source_family':'H'}]
    ds=[{'source_id':'a','more_atoms_possible':True},{'source_id':'b','more_atoms_possible':False},
        {'source_id':'c','more_atoms_possible':'true'}]
    keep,why=select_deeper_sources(packets,ds,[],lambda sid:sid)
    assert [p['id'] for p in keep]==['a']


def test_caps_remain3_and8():
    packets=[{'id':'a','source_family':'F'}, {'id':'b','source_family':'G'}]
    ds=[{'source_id':p['id'],'more_atoms_possible':True} for p in packets]
    baseline=[{'positive_chunk_id':'a'}]*3+[{'positive_chunk_id':f'g{i}'} for i in range(8)]
    keep,why=select_deeper_sources(packets,ds,baseline,lambda sid:'F' if sid=='a' else 'G')
    assert not keep and {d['reason'] for d in why}=={'source_cap','family_cap'}


def test_revision_is_separate_and_explicit_about_partial_context():
    assert 'DEEPER-FACT-EXTRACTION-v1' in DEEP_EXTRACT
    assert 'never paraphrase' in DEEP_EXTRACT
    assert 'visible_passage alone' in DEEP_JUDGE
    assert 'previously_extracted_facts_here' in DEEP_EXTRACT


def test_duplicate_guard_checks_both_fact_and_quote():
    prior=[{'fact':'A fact','quote':'A quote'}]
    assert is_prior_fact({'fact':'a FACT','quote':'different'},prior)
    assert is_prior_fact({'fact':'different','quote':'a quote'},prior)
    assert not is_prior_fact({'fact':'new','quote':'new quote'},prior)


def test_worker_rejects_new_label_for_identical_prior_fact(monkeypatch):
    import tools.data.run_deeper_coverage as module
    monkeypatch.setattr(module,'PRIOR',[{'fact':'already asked','quote':'old quote'}])
    monkeypatch.setattr(module,'ORIGINAL_EXTRACTION',lambda row,packet:True)
    monkeypatch.setattr(module,'ORIGINAL_JUDGMENT',lambda row,packet,ex:True)
    row={'atoms':[{'fact':'already asked','quote':'new text','coverage':'new'}]}
    assert not module.deeper_extraction(row,{})
    assert not module.deeper_judgment({'atoms':[{'index':0,'accepted':True,'coverage':'new'}]}, {},row)
    # Preserve a genuine reviewer covered disposition rather than overwriting
    # it with a fabricated negative/new label.
    assert module.deeper_judgment({'atoms':[{'index':0,'accepted':True,'coverage':'covered'}]}, {},row)
