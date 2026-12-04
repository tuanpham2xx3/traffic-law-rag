from tools.data.train432_eval_exposure import consumed_baseline_passages, exact_exposure_matches


def test_baseline_all_consumed_roles_are_included_and_deduplicated():
    rows=[{'id':'q','positive':{'chunk_id':'p','text':'positive'},
           'additional_positives':[{'chunk_id':'p2','text':'additional'}],
           'hard_negatives':[{'chunk_id':'n','text':'negative'}],
           'candidates':[{'chunk_id':'n','text':'negative'},{'chunk_id':'c','text':'candidate'}]}]
    found=consumed_baseline_passages(rows)
    assert {x['text'] for x in found}=={'positive','additional','negative','candidate'}
    assert all(x['baseline_query_id']=='q' for x in found)


def test_exact_fact_exposure_preserves_diacritics_and_detects_containment():
    assert exact_exposure_matches('Quy định cụ thể áp dụng.',[{'text':'Heading\nQuy định   cụ thể áp dụng.\nOther'}])==[0]
    assert exact_exposure_matches('Quy định cụ thể áp dụng.',[{'text':'Quy dinh cu the ap dung.'}])==[]
