from tools.data.source_relative_negative_wave import validate_negative


FACTS=[{'fact':'limit is150','quote':'150 million'}]


def negative():
    return {'label':'negative','verified':True,'uncertain':False,
            'supported_fact_indexes':[],'facts_supported':[False],
            'fact_revision_sha256':'hash','fact_strings':['limit is150'],
            'candidate_passage_visible':'property limit50 million',
            'pair_tokens':30,'reason':'Property-only limit, not health/life limit.',
            'per_fact_reasons':[{'fact':'limit is150','supported':False,'reason':'property only'}]}


def test_zero_fact_negative_requires_matching_current_fact_revision():
    n=negative()
    assert not validate_negative(n,FACTS,'hash')
    n['fact_revision_sha256']='old'
    assert 'fact_revision_mismatch' in validate_negative(n,FACTS,'hash')


def test_partial_and_quote_overlap_cannot_be_accepted_as_negative():
    n=negative();n['supported_fact_indexes']=[0];n['facts_supported']=[True]
    assert 'nonzero_or_incomplete_fact_support' in validate_negative(n,FACTS,'hash')
    n=negative();n['candidate_passage_visible']='the limit is150 million'
    assert 'required_quote_in_negative' in validate_negative(n,FACTS,'hash')


def test_unverified_or_truncated_contract_fails_closed():
    n=negative();n['verified']='true';n['pair_tokens']=385
    errors=validate_negative(n,FACTS,'hash')
    assert {'negative_semantics_invalid','pair_visibility_invalid'} <= set(errors)
