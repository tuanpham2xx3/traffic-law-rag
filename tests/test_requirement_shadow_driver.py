import hashlib
import json
import sys

import pytest

from tools.eval import requirement_shadow as driver


SOURCE = 'Người lái xe phải đủ tuổi, sức khỏe theo quy định.'
ORIGINAL = 'Người lái xe phải đủ tuổi.'
REPAIRED = 'Người lái xe phải đủ tuổi, sức khỏe theo quy định.'
RID = 'shadow-case:repeat1'
CID = 'shadow-case'
LEDGER = {'aspects': [{'aspect_id': 'a1', 'requirements': [
    {'id': 'r1', 'chunk_id': 'SOURCE-1', 'quote': 'sức khỏe theo quy định'}]}]}


def envelope(job_id, response=None, ok=True):
    return {'results': [{'id': job_id, 'ok': ok, 'response': response}]}


def check(status, quote=''):
    return {'checks': [{'requirement_id': 'r1', 'status': status, 'draft_quote': quote}]}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    source_dir, output_dir = tmp_path / 'source', tmp_path / 'out'
    corpus_path = tmp_path / 'corpus.jsonl'
    corpus_path.write_text(json.dumps({'chunk_id': 'SOURCE-1', 'text': SOURCE},
                                      ensure_ascii=False) + '\n', encoding='utf-8')
    contract = {'id': RID, 'case_id': CID, 'question': 'Người lái xe cần điều kiện gì?',
        'support_pack': {'aspects': [{'aspect_id': 'a1', 'role': 'người lái xe',
            'requested_query': 'Người lái xe cần điều kiện gì?', 'status': 'supported',
            'extractive_supports': [{'chunk_id': 'SOURCE-1',
                'quote': 'sức khỏe theo quy định', 'source_context': SOURCE}]}],
            'semantic_vote_advisory': True},
        'admitted_chunks': [{'chunk_id': 'SOURCE-1', 'text': SOURCE}]}
    driver.write(source_dir / 'synthesis-contracts.json', [contract])
    driver.write(source_dir / 'synthesis-results.json', envelope(
        RID, {'answer': ORIGINAL, 'citations': ['SOURCE-1']}))
    driver.write(source_dir / 'corpus-manifest.json', {
        'sha256': hashlib.sha256(corpus_path.read_bytes()).hexdigest()})

    def forbid_gold(*args, **kwargs):
        pytest.fail('Gold loaded during generation/preparation')

    monkeypatch.setattr(driver, 'load_cases', forbid_gold)
    monkeypatch.setattr(driver, 'evaluate_answer', forbid_gold)

    def run(stage):
        monkeypatch.setattr(sys, 'argv', ['requirement_shadow', stage,
            '--source', str(source_dir), '--dir', str(output_dir),
            '--chunks', str(corpus_path)])
        driver.main()

    run('ledger')
    driver.write(output_dir / 'ledger-results.json', envelope(CID, LEDGER))
    return source_dir, output_dir, corpus_path, run


def test_ledger_and_judge_prepare_without_gold(workspace):
    _, output, _, run = workspace
    ledger_jobs = driver.read(output / 'ledger-jobs.json')
    assert len(ledger_jobs) == 1 and ledger_jobs[0]['id'] == CID
    assert SOURCE in ledger_jobs[0]['prompt']
    run('judge')
    jobs = driver.read(output / 'judge-jobs.json')
    assert len(jobs) == 1 and jobs[0]['id'] == RID
    assert ORIGINAL in jobs[0]['prompt']
    assert driver.read(output / 'judge-prepare-failures.json') == []


def test_complete_judge_generates_zero_repair_jobs(workspace):
    _, output, _, run = workspace
    driver.write(output / 'original-drafts.json', envelope(
        RID, {'answer': REPAIRED, 'citations': ['SOURCE-1']}))
    driver.write(output / 'judge-results.json', envelope(
        RID, check('covered', 'sức khỏe theo quy định')))
    run('repair')
    assert driver.read(output / 'repair-jobs.json') == []
    assert driver.read(output / 'repair-prepare-failures.json') == []


def test_missing_condition_generates_one_repair_without_mutating_original(workspace):
    source, output, _, run = workspace
    original_before = (output / 'original-drafts.json').read_bytes()
    source_before = (source / 'synthesis-results.json').read_bytes()
    driver.write(output / 'judge-results.json', envelope(RID, check('missing')))
    run('repair')
    jobs = driver.read(output / 'repair-jobs.json')
    assert len(jobs) == 1 and jobs[0]['id'] == RID
    assert 'ONE answer revision only' in jobs[0]['prompt']
    assert 'sức khỏe theo quy định' in jobs[0]['prompt']
    assert (output / 'original-drafts.json').read_bytes() == original_before
    assert (source / 'synthesis-results.json').read_bytes() == source_before


def test_forged_draft_quote_is_failure_and_produces_no_repair_job(workspace):
    _, output, _, run = workspace
    driver.write(output / 'judge-results.json', envelope(
        RID, check('covered', 'sức khỏe theo quy định')))
    run('repair')
    assert driver.read(output / 'repair-jobs.json') == []
    failures = driver.read(output / 'repair-prepare-failures.json')
    assert failures == [{'id': RID, 'error': 'review_quote_not_in_draft'}]


def test_recheck_uses_repaired_draft_without_loading_gold(workspace):
    _, output, _, run = workspace
    driver.write(output / 'repair-results.json', envelope(
        RID, {'answer': REPAIRED, 'citations': ['SOURCE-1']}))
    run('recheck')
    jobs = driver.read(output / 'final-judge-jobs.json')
    assert len(jobs) == 1
    prompt_data = json.loads(jobs[0]['prompt'].split('\n', 1)[1])
    assert prompt_data['draft'] == REPAIRED
    assert driver.read(output / 'original-drafts.json')['results'][0]['response']['answer'] == ORIGINAL


def test_failed_repair_is_not_silently_replaced_with_original(workspace):
    _, output, _, run = workspace
    driver.write(output / 'repair-results.json', envelope(RID, ok=False))
    run('recheck')
    assert driver.read(output / 'final-judge-jobs.json') == []
    failures = driver.read(output / 'final-judge-prepare-failures.json')
    assert len(failures) == 1 and failures[0]['id'] == RID


def test_complete_case_without_repair_is_rechecked_against_original(workspace):
    _, output, _, run = workspace
    driver.write(output / 'repair-results.json', {'results': []})
    run('recheck')
    jobs = driver.read(output / 'final-judge-jobs.json')
    assert len(jobs) == 1
    assert json.loads(jobs[0]['prompt'].split('\n', 1)[1])['draft'] == ORIGINAL


def test_report_rejects_manifest_drift_before_gold_loading(workspace):
    _, output, corpus, run = workspace
    corpus.write_text('changed corpus\n', encoding='utf-8')
    with pytest.raises(ValueError, match='Corpus hash drift'):
        run('report')
    assert not (output / 'report.json').exists()
