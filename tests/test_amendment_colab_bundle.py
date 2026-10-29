import ast
import pytest
from tools.data.amendment_colab_bundle import RUNNER, flatten_train, notebook


def row():
    return {'id':'q','query':'question','train_admitted':True,'current_split':'train',
            'positive':{'passage':'evidence'},'verified_negatives':[
                {'label':'negative','verified':True,'passage':'other one'},
                {'label':'negative','verified_negative':True,'candidate_passage_visible':'other two'}]}


def test_only_verified_binary_training_pairs():
    pairs=flatten_train([row()])
    assert [p['label'] for p in pairs]==[1.,0.,0.]
    bad=row();bad['verified_negatives'][0]['label']='partial'
    with pytest.raises(ValueError,match='unverified_negative'):flatten_train([bad])


def test_duplicate_content_does_not_satisfy_negative_minimum():
    bad=row();bad['verified_negatives'][1]['candidate_passage_visible']=' other   one '
    with pytest.raises(ValueError,match='negative_deficit'):flatten_train([bad])


def test_test_is_not_opened_in_selection_and_notebook_is_valid_python():
    tree=ast.parse(RUNNER)
    run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run')
    assert 'locked_test.jsonl' not in ast.get_source_segment(RUNNER,run)
    for cell in notebook()['cells']:
        if cell['cell_type']=='code':ast.parse(''.join(cell['source']))
    assert '--final-test' not in ''.join(''.join(c['source']) for c in notebook()['cells'])
