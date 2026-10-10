"""Isolated worker accounting checks; no credentials or network are accessed."""
from contextlib import contextmanager
import io
import json
import sys
import urllib.error

import pytest

from tools.eval import author_gold100_local as worker


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    jobs = [{'id': 'one', 'prompt': 'first'}, {'id': 'two', 'prompt': 'second'}]
    (tmp_path / 'author-jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
    ledger = {'limit': 10, 'reserved_attempts': 0, 'completed_attempts_confirmed': 0, 'jobs': []}

    @contextmanager
    def locked():
        yield ledger

    monkeypatch.setattr(worker, 'ROOT', tmp_path)
    monkeypatch.setattr(worker, 'LEDGER', tmp_path / 'ledger.json')
    monkeypatch.setattr(worker, 'local_key', lambda: 'synthetic-test-placeholder')
    monkeypatch.setattr(worker, 'locked_ledger', locked)
    monkeypatch.setattr(sys, 'argv', ['worker', '--draft-dir', str(tmp_path), '--limit', '2'])
    return tmp_path, ledger


def successful_wire():
    return io.BytesIO(json.dumps({'choices': [{'message': {
        'content': json.dumps({'cases': []})}}], 'usage': {'total_tokens': 1}}).encode())


def test_http503_stops_after_first_saved_failure(isolated, monkeypatch):
    root, ledger = isolated
    calls = []

    def unavailable(request, timeout):
        calls.append(request)
        raise urllib.error.HTTPError(request.full_url, 503, 'unavailable', {}, None)

    monkeypatch.setattr(worker.urllib.request, 'urlopen', unavailable)
    assert worker.main() == 1
    rows = json.loads((root / 'author-local-authenticated-results.json').read_text())['results']
    assert len(rows) == len(calls) == ledger['reserved_attempts'] == ledger['completed_attempts_confirmed'] == 1
    assert rows[0]['id'] == 'one' and not rows[0]['ok'] and rows[0]['status'] == 503
    assert ledger['jobs'][0]['status'] == 'failed'
    assert ledger['jobs'][0]['reserved_before_dispatch']


def test_valid_json_returns_zero_and_accounts_success(isolated, monkeypatch):
    root, ledger = isolated
    monkeypatch.setattr(worker.urllib.request, 'urlopen', lambda request, timeout: successful_wire())
    assert worker.main() == 0
    rows = json.loads((root / 'author-local-authenticated-results.json').read_text())['results']
    assert len(rows) == ledger['reserved_attempts'] == ledger['completed_attempts_confirmed'] == 2
    assert all(row['ok'] and row['response'] == {'cases': []} for row in rows)
    assert all(job['status'] == 'completed' for job in ledger['jobs'])


def test_resume_skips_existing_failure_without_retry(isolated, monkeypatch):
    root, ledger = isolated
    previous = {'provider': 'synthetic', 'model': 'ag/gemini-3.7-flash-medium', 'retries': 0,
                'results': [{'id': 'one', 'ok': False, 'error_class': 'http_error', 'status': 503}]}
    path = root / 'author-local-authenticated-results.json'
    path.write_text(json.dumps(previous), encoding='utf-8')
    prompts = []

    def successful(request, timeout):
        prompts.append(json.loads(request.data)['messages'][-1]['content'])
        return successful_wire()

    monkeypatch.setattr(worker.urllib.request, 'urlopen', successful)
    assert worker.main() == 0
    payload = json.loads(path.read_text())
    assert payload['results'][0] == previous['results'][0]
    assert payload['results'][1]['id'] == 'two'
    assert prompts == ['second']
    assert ledger['reserved_attempts'] == ledger['completed_attempts_confirmed'] == 1
    assert ledger['jobs'][0]['id'] == 'two'
    assert payload['retries'] == 0
