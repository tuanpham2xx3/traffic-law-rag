"""Training-only mining must not assign negative labels from retrieval scores."""
import importlib


def test_pool_uses_only_consumed_passages_and_keeps_source_receipts():
    m=importlib.import_module('tools.data.mine_train432_hard_negatives')
    q={'id':'q','query':'Q','canonical_family':'DOC::dieu_1','candidates':[
        {'label':'positive','passage':'Actual rule','canonical_family':'DOC::dieu_1'}]}
    pool=m.training_pool([q])
    assert len(pool)==1 and pool[0]['text']=='Actual rule'
    assert pool[0]['consumption_receipts'][0]['query_id']=='q'
    assert pool[0]['source_split']=='train'


def test_candidate_selection_excludes_positive_existing_negatives_and_fact_quotes():
    m=importlib.import_module('tools.data.mine_train432_hard_negatives')
    q={'id':'q','query':'Q','canonical_family':'D::dieu_1',
       'required_facts':[{'fact':'F','quote':'This entire quoted required fact is a known positive.'}],
       'candidates':[{'label':'positive','passage':'Positive text'},{'label':'negative','passage':'Known negative'}]}
    pool={str(i):{'chunk_id':str(i),'text':t,'canonical_family':'D::dieu_2'} for i,t in enumerate([
        'Positive text','Known negative','This entire quoted required fact is a known positive.',
        'Potential confusing but unjudged rule'])}
    ranked=[{'chunk_id':str(i),'rank':i+1,'score':1.0} for i in range(4)]
    jobs=m.select_review_candidates(q,pool,ranked,max_count=2)
    assert len(jobs)==1 and jobs[0]['candidate_chunk_id']=='3'
    assert jobs[0]['label'] is None and jobs[0]['review_status']=='PENDING_FACT_REVIEW'
    assert not jobs[0]['hardness_verified']


def test_cross_source_duplicate_passage_not_chosen_as_negative():
    m=importlib.import_module('tools.data.mine_train432_hard_negatives')
    q={'id':'q','query':'Q','canonical_family':'D::dieu_1','required_facts':[],
       'candidates':[{'label':'positive','passage':'  Same   text '}]}
    assert m.select_review_candidates(q,{'x':{'chunk_id':'x','text':'Same text',
        'canonical_family':'E::dieu_1'}},[{'chunk_id':'x','rank':1,'score':1.0}])==[]
