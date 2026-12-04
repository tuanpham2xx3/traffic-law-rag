from tools.eval.evidence_bound_candidate import disposition


def test_supported_partial_remains_partial():
    assert disposition([{'status':'answered'},{'status':'limitation'}])=='partial'


def test_no_evidence_no_answer_disposition():
    assert disposition([{'status':'limitation'}])=='unsupported_source'


def test_full_answer_does_not_refuse():
    assert disposition([{'status':'answered'},{'status':'answered'}])=='answer'


def test_explicit_partial_not_silently_upgraded():
    assert disposition([{'status':'partial'}])=='partial'
