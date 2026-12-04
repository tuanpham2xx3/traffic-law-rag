from tools.eval.evidence_citation_prune import proposal


def fixture():
    row={'generated':True,'hard_verifier':{'verdict':'passed'},'support_evaluated':True,'completeness_evaluated':True,
         'support':{'supported_advisory':True,'checks':[{'bindings':[{'chunk_id':'a'}]}]},
         'completeness':{'complete_advisory':True,'checks':[{'bindings':[{'chunk_id':'b'}]}]},
         'draft':{'citations':['a','b','unused']}}
    typed={'units':[{'obligation_id':'o1','status':'answered','text':'Text','bindings':[
        {'chunk_id':'a','source_quote':'A'},{'chunk_id':'b','source_quote':'B'},{'chunk_id':'unused','source_quote':'U'}]}]}
    return row,typed


def test_union_of_both_review_bindings_kept():
    row,typed=fixture();assert [b['chunk_id'] for b in proposal(row,typed)['units'][0]['bindings']]==['a','b']


def test_never_circumvent_existing_guard_rejection():
    row,typed=fixture();row['hard_verifier']['verdict']='rejected';assert proposal(row,typed) is None


def test_unknown_reviewer_citation_fail_closed():
    row,typed=fixture();row['support']['checks'][0]['bindings'][0]['chunk_id']='outside';assert proposal(row,typed) is None


def test_no_empty_legal_unit_after_pruning():
    row,typed=fixture();typed['units'][0]['bindings']=typed['units'][0]['bindings'][2:];assert proposal(row,typed) is None


def test_missing_review_does_not_prune():
    row,typed=fixture();row['completeness_evaluated']=False;assert proposal(row,typed) is None
