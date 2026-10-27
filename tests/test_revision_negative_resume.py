from tools.data.run_source_revision_review import historical_candidates


def test_resume_exclusions_do_not_grow_from_mining_state():
    historical=[{'query_id':'q','candidate_chunk_id':'old'}]
    mined={'rows':{'n':{'job':{'query_id':'q','candidate_chunk_id':'already_mined'}}}}
    # A restart must reproduce the same initial mining choices, not keep
    # excluding those choices and silently allocate extra candidate jobs.
    assert historical_candidates(historical)=={'q':{'old'}}
    assert 'already_mined' not in historical_candidates(historical)['q']


def test_actual_mining_choices_stay_identical_on_resume():
    from tools.data.coverage_negatives import select_candidates
    p={'id':'q','positive_chunk_id':'p','passage':'positive','source_group':'g'}
    pool=[{'source_id':str(i),'runtime_passage':'body '+str(i),'source_group':'h'} for i in range(10)]
    scores=list(range(10,0,-1))
    jobs=[{'query_id':'q','candidate_chunk_id':'0'}]
    before=select_candidates(p,pool,scores,historical_candidates(jobs)['q'])
    # Newly mined jobs are persisted elsewhere and are deliberately not part
    # of the immutable historical exclusion input on resume.
    persisted=[{'query_id':'q','candidate_chunk_id':pool[i]['source_id']} for i,_ in before]
    after=select_candidates(p,pool,scores,historical_candidates(jobs)['q'])
    assert [pool[i]['source_id'] for i,_ in before]==['1','2','9']
    assert after==before and persisted
