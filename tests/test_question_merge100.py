import copy

import pytest

from tools.data.question_merge100 import structural
from tools.eval.verify_question_pilot50 import canonical_hash


class TokenizerStub:
    def __init__(self, size=4):
        self.size = size

    def encode(self, query, passage):
        return type('Encoding', (), {'ids': list(range(self.size))})()


def sample():
    q = {
        'id': 'q1', 'query': 'What rule applies?', 'intent': 'ask_rule',
        'topic': 'road_rules', 'style': 'direct',
        'required_facts': [{'text': 'A specific fact.', 'source_quote': 'source says A specific fact.'}],
        'candidates': [
            {'label': 'positive', 'chunk_id': 'c1', 'passage': 'source says A specific fact.'},
            {'label': 'negative', 'chunk_id': 'c2', 'passage': 'unrelated passage one', 'supported_fact_indices': []},
            {'label': 'negative', 'chunk_id': 'c3', 'passage': 'unrelated passage two', 'supported_fact_indices': []},
        ],
    }
    q['fact_revision_sha256'] = canonical_hash(q['required_facts'])
    return q


def test_structural_gate_accepts_two_distinct_none_negatives():
    result = structural(sample(), TokenizerStub(), 'tokenizer-hash')
    assert result['verdict'] == 'PASS_STRUCTURAL'
    assert result['negative_pairs'] == 2


def test_structural_gate_rejects_partial_or_supported_negative():
    q = sample()
    q['candidates'][1]['supported_fact_indices'] = [0]
    with pytest.raises(ValueError, match='partial_as_negative'):
        structural(q, TokenizerStub(), 'tokenizer-hash')


def test_structural_gate_rejects_duplicate_negative_prose():
    q = sample()
    q['candidates'][2]['passage'] = q['candidates'][1]['passage']
    with pytest.raises(ValueError, match='duplicate_negative_prose'):
        structural(q, TokenizerStub(), 'tokenizer-hash')


def test_structural_gate_rejects_runtime_overflow():
    with pytest.raises(ValueError, match='runtime_token_overflow'):
        structural(copy.deepcopy(sample()), TokenizerStub(385), 'tokenizer-hash')
