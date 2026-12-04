from copy import deepcopy
import json
import shutil
import pytest
from tools.data.all33_answer_units import load_jsonl
from tools.data.all33_luna_draft_release import OUT, validate_contract, validate_outputs, digest, verify


@pytest.fixture
def contract():
    return (load_jsonl(OUT / 'fact-seeds.jsonl'), load_jsonl(OUT / 'component-split.jsonl'),
            load_jsonl(OUT / 'semantic-review-receipts.jsonl'), load_jsonl(OUT / 'review-queue.jsonl'),
            json.loads((OUT / 'protected-ledger.json').read_text(encoding='utf-8')))


def test_real_frozen_contract(contract):
    assert validate_contract(*contract) == []
    assert verify() == []


@pytest.mark.parametrize('mutation', ['duplicate', 'eval_split', 'stale_review', 'missing_review', 'protected', 'train_admitted', 'changed_evidence'])
def test_contract_rejects_drift(contract, mutation):
    seeds, split, receipts, queue, ledger = deepcopy(contract)
    if mutation == 'duplicate': seeds[1] = deepcopy(seeds[0])
    if mutation == 'eval_split': seeds[0]['split'] = 'test'
    if mutation == 'stale_review': queue[0]['target_fact'] += ' changed'
    if mutation == 'missing_review': receipts.pop()
    if mutation == 'protected': seeds[0]['instrument_id'] = 'TT-73-2024-BCA'
    if mutation == 'train_admitted': seeds[0]['train_admitted'] = True
    if mutation == 'changed_evidence': seeds[0]['evidence_text'] += ' changed'
    assert validate_contract(seeds, split, receipts, queue, ledger)


@pytest.mark.parametrize('filename', ['fact-seeds.jsonl', 'component-split.jsonl', 'policy.json'])
def test_release_detects_artifact_tamper(tmp_path, filename):
    dest = tmp_path / 'release'
    shutil.copytree(OUT, dest)
    with (dest / filename).open('ab') as stream: stream.write(b' ')
    assert 'release_hash:' + filename in verify(dest)


class TinyTokenizer:
    def encode(self, text, pair=None, **kwargs):
        return type('Encoding', (), {'ids': list(range(len(text.split()) + len((pair or '').split())))})()


@pytest.mark.parametrize('mutation', ['extra', 'missing', 'seed_changed', 'label', 'overflow', 'empty'])
def test_worker_rejects_contract_changes(contract, mutation):
    seeds = contract[0]
    rows = [{'slot_id': r['slot_id'], 'seed_sha256': digest(r), 'question': 'Hỏi gì?', 'expected_answer': 'Nội dung.'} for r in seeds]
    if mutation == 'extra': rows.append(deepcopy(rows[0]))
    if mutation == 'missing': rows.pop()
    if mutation == 'seed_changed': rows[0]['seed_sha256'] = 'wrong'
    if mutation == 'label': rows[0]['negative_label'] = 0
    if mutation == 'overflow': rows[0]['question'] = 'từ ' * 65
    if mutation == 'empty': rows[0]['expected_answer'] = ''
    assert validate_outputs(rows, seeds, TinyTokenizer())


def test_worker_shape_pass_is_not_semantic_acceptance(contract):
    seeds = contract[0]
    rows = [{'slot_id': r['slot_id'], 'seed_sha256': digest(r), 'question': 'Hỏi gì?', 'expected_answer': 'Nội dung.'} for r in seeds]
    # Intentionally generic nonsense demonstrates this gate only verifies shape;
    # it must never be called a semantic or TRAIN-admission PASS.
    assert validate_outputs(rows, seeds, TinyTokenizer()) == []
