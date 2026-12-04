import pytest
from tools.data.missing12_screen_fact_novelty import training_answer


def test_both_admitted_train_schema_generations_supported():
    assert training_answer(dict(id='old',positive=dict(answer='cũ')))=='cũ'
    assert training_answer(dict(id='new',expected_answer='mới'))=='mới'
    assert training_answer(dict(id='reranker',positive=dict(fact_strings=['nội dung'])))=='nội dung'
    assert training_answer(dict(id='facts',required_facts=[dict(fact='sự kiện')]))=='sự kiện'
    with pytest.raises(ValueError):training_answer(dict(id='invalid'))
