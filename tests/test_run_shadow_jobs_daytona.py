import json
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from tools.eval import run_shadow_jobs_daytona as runner


@pytest.fixture
def remote_job(tmp_path, monkeypatch):
    jobs = tmp_path / 'jobs.json'
    jobs.write_text('[{"id":"control","prompt":"public source text"}]', encoding='utf-8')
    output = tmp_path / 'nested' / 'results.json'
    fs = MagicMock()
    payload = b'{"results":[{"id":"control","ok":true,"response":{"checks":[]}}]}'
    fs.download_file.return_value = payload
    process = MagicMock()
    process.exec.return_value = SimpleNamespace(
        result='{"completed":1,"total":1,"ok":true}', exit_code=0)
    sandbox = SimpleNamespace(fs=fs, process=process)
    client = MagicMock()
    client.get.return_value = sandbox
    client_factory = MagicMock(return_value=client)
    monkeypatch.setattr(runner, '_client', client_factory)

    def run(name='requirement-review-v2', timeout=123):
        monkeypatch.setattr(sys, 'argv', ['run_shadow_jobs_daytona',
            '--sandbox', 'mock-sandbox', '--jobs', str(jobs), '--output', str(output),
            '--run-name', name, '--timeout', str(timeout)])
        return runner.main()

    return SimpleNamespace(run=run, jobs=jobs, output=output, payload=payload,
                           fs=fs, process=process, client=client, factory=client_factory)


def test_valid_name_uses_frozen_provider_bootstrap_and_downloads_json_bytes(remote_job):
    job = remote_job
    assert job.run() == 0
    job.client.get.assert_called_once_with('mock-sandbox')
    root = '/home/daytona/traffic-rag/incoming/requirement-review-v2'
    job.fs.upload_file.assert_called_once_with(str(job.jobs.resolve()), root + '-jobs.json')
    command = ("bash -c 'set -e; set -a; source /home/daytona/traffic-rag/secrets/runtime-antigravity.env; "
        "set +a; export PYTHONDONTWRITEBYTECODE=1; export PYTHONPATH=/home/daytona/traffic-rag/app/current; "
        "exec /home/daytona/traffic-rag/venv/bin/python -B /home/daytona/traffic-rag/incoming/semantic_shadow_worker.py "
        f"--jobs {root}-jobs.json --output {root}-results.json'")
    job.process.exec.assert_called_once_with(command, timeout=123)
    job.fs.download_file.assert_called_once_with(root + '-results.json')
    assert job.output.read_bytes() == job.payload


@pytest.mark.parametrize('name', ['', '../escape', 'run;env', 'run name', 'run_name',
                                 'UPPERCASE', 'a' * 81, "run'", 'run\nname'])
def test_invalid_run_name_never_creates_client(remote_job, name):
    with pytest.raises(ValueError, match='Invalid shadow run name'):
        remote_job.run(name)
    remote_job.factory.assert_not_called()
    remote_job.process.exec.assert_not_called()
    assert not remote_job.output.exists()


def test_stdout_discards_raw_sdk_output_and_extra_token_fields(remote_job, capsys):
    remote_job.process.exec.return_value.result = (
        'SDK access_token=SECRET_TOKEN_SENTINEL\n'
        '{"completed":1,"total":1,"ok":true,"token":"JSON_SECRET_SENTINEL"}\n'
        '{"completed":1,"total":1,"ok":true}\n'
        'provider raw exception=SDK_ERROR_SENTINEL\n')
    assert remote_job.run() == 0
    output = capsys.readouterr().out
    assert 'SECRET_TOKEN_SENTINEL' not in output
    assert 'JSON_SECRET_SENTINEL' not in output
    assert 'SDK_ERROR_SENTINEL' not in output
    summaries = [json.loads(line) for line in output.splitlines() if line.startswith('{')]
    assert summaries == [{'completed': 1, 'total': 1, 'ok': True}]


def test_nonzero_remote_exit_is_returned_after_result_download(remote_job, capsys):
    remote_job.process.exec.return_value = SimpleNamespace(
        result='RAW_REMOTE_ERROR_SENTINEL', exit_code=7)
    assert remote_job.run() == 7
    assert remote_job.output.read_bytes() == remote_job.payload
    remote_job.fs.download_file.assert_called_once()
    assert 'RAW_REMOTE_ERROR_SENTINEL' not in capsys.readouterr().out
