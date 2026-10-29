import json
import pytest
from tools.data.amendment_question_worker import Client, unique, validate_review, build_packets


def test_optional_prose_answer_and_strict_fact_review():
    case={'answer':None,'required_facts':[{'fact':'x','quote':'x'}]}
    review={'answerable':True,'scope_correct':True,'no_external_context':True,
            'facts_supported':[True],'reasons':['Source supports the exact fact.']}
    assert validate_review(case,review)==[]
    review['facts_supported']=['true']
    assert 'facts_supported' in validate_review(case,review)


def test_duplicate_or_unknown_model_id_is_rejected():
    with pytest.raises(ValueError,match='response_id_set_invalid'):
        unique({'cases':[{'id':'a'},{'id':'a'}]},'cases',{'a'})
    with pytest.raises(ValueError,match='response_id_set_invalid'):
        unique({'cases':[{'id':'b'}]},'cases',{'a'})


def test_provider_failure_budget_survives_restart(tmp_path):
    def fail(prompt,name):return {'ok':False,'error':'provider_failed'}
    for i in range(3):
        result,_=Client(tmp_path,'model',10,send=fail).request(str(i),'author')
        assert result['ok'] is False
    with pytest.raises(RuntimeError,match='STOP_PROVIDER_THREE_FAILURES'):
        Client(tmp_path,'model',10,send=fail).request('four','author')
    assert len(list((tmp_path/'raw').glob('*.request.json')))==3


def test_builder_uses_new_document_and_never_admits(tmp_path):
    eligible=[{'canonical_family':'NEW::dieu_1','authoring_allowed':True,'train_admitted':False}]
    units=[{'article_family':'NEW::dieu_1','instrument':'NEW','text':'rule','unit_id':'u',
            'topic':'fees','disposition':'normative_answer_unit'}]
    source=tmp_path/'NEW.md';source.write_text('rule',encoding='utf-8')
    chunks=[{'doc_id':'NEW','text':'rule','chunk_id':'c','source_revision_sha256':'a'*64,'source_md':str(source)}]
    result=build_packets(eligible,units,chunks,size=1)
    assert result[0]['doc_id']=='NEW'
    assert result[0]['train_admitted'] is False
