import hashlib
import json
from types import SimpleNamespace

from tools.data.audit_source_relative_question_pilot import audit


class Tokenizer:
    def encode(self, query, passage):
        return SimpleNamespace(ids=[1],sequence_ids=[1],offsets=[(0,len(passage))])


def fixture():
    facts=[{'fact':'supported fact','quote':'source'}]
    row={'case':{'id':'q','query':'question','required_facts':facts},
         'packet':{'canonical_family':'D::dieu_1','source':{'passage':'source'}},
         'source_visible':'source','train_admitted':False}
    raw=json.dumps(row).encode()
    review={'id':'q','raw_row_sha256':hashlib.sha256(raw).hexdigest(),
            'fact_sha256':hashlib.sha256(json.dumps(facts,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
            'source_passage_sha256':hashlib.sha256(b'source').hexdigest(),
            'verdict':'PASS','reasons':['independently read source'],'reviewer':'Codex subagent'}
    return raw,review


def test_acceptance_requires_review_pinned_to_exact_question_bytes():
    raw,review=fixture()
    assert audit([raw],[review],{'D::dieu_1'},Tokenizer())['passed']
    changed=json.loads(raw);changed['case']['query']='changed scope'
    result=audit([json.dumps(changed).encode()],[review],{'D::dieu_1'},Tokenizer())
    assert not result['passed'] and 'review_row_hash_mismatch' in result['issues']


def test_source_family_and_fact_hash_must_remain_bound():
    raw,review=fixture();review['fact_sha256']='0'*64
    result=audit([raw],[review],set(),Tokenizer())
    assert not result['passed']
    assert {'family_not_authoring_eligible','review_fact_hash_mismatch'} <= set(result['issues'])


def test_empty_wave_cannot_pass_acceptance():
    assert not audit([],[],set(),Tokenizer())['passed']


def test_honest_root_review_of_worker_authored_labels_is_accepted():
    raw,review=fixture();review['reviewer']='Codex';review['reviewer_agent']='/root'
    assert audit([raw],[review],{'D::dieu_1'},Tokenizer())['passed']
