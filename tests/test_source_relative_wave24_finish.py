from tools.data.source_relative_wave24_finish import combine_rows


def test_combination_preserves_prior_rows_and_refuses_duplicate_queries():
    old={'id':'old','query':'old question','train_admitted':True,'positive':{'passage':'source'},'verified_negatives':[{'passage':'n1'},{'passage':'n2'}]}
    new={'id':'new','query':'new question','candidates':[{'label':'positive','passage':'p'},{'label':'negative','passage':'a'},{'label':'negative','passage':'b'}]}
    result=combine_rows([old],[new])
    assert result[0]==old
    assert result[1]['positive']['passage']=='p'
    assert len(result[1]['verified_negatives'])==2
    import pytest
    with pytest.raises(ValueError,match='duplicate_query'):
        combine_rows([old],[{**new,'id':'old'}])


def test_unadmitted_prior_cannot_be_silently_promoted():
    import pytest
    with pytest.raises(ValueError,match='prior_not_admitted'):
        combine_rows([{'id':'old','train_admitted':False}],[])


def test_existing_package_origin_is_preserved_during_conversion():
    r={'id':'pilot','package_origin':'source-relative-pilot12','candidates':[
       {'label':'positive','passage':'p'},{'label':'negative','passage':'a'},{'label':'negative','passage':'b'}]}
    assert combine_rows([],[r])[0]['package_origin']=='source-relative-pilot12'
