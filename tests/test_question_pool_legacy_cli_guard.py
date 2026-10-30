"""Actual interpreter launches must reject archived provider entrypoints offline."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROOF = json.loads((ROOT / "docs/question-pool-archived-source-hashes.json").read_text())


def launch(args, cwd):
    env = dict(os.environ, PYTHONPATH=str(ROOT), APPDATA=str(cwd / "no-credentials"))
    return subprocess.run([sys.executable, *args], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=10)


@pytest.mark.parametrize("source", sorted(PROOF))
@pytest.mark.parametrize("mode", ["module", "script"])
def test_real_archived_cli_blocked_before_body(source, mode, tmp_path):
    args = ["-m", source[:-3].replace("/", ".")] if mode == "module" else [str(ROOT / source)]
    result = launch(args, tmp_path)
    assert result.returncode != 0
    assert "archived_question_pool_cli_disabled" in result.stderr
    assert not list(tmp_path.iterdir()), "archive body must not write outputs or credentials"


def test_archived_bytes_still_match_pre_guard_proof():
    from tools.data._question_pool_cli_guard import ARCHIVED_PROVIDER_MODULES
    assert ARCHIVED_PROVIDER_MODULES == {source[:-3].replace("/", ".") for source in PROOF}
    for source, expected in PROOF.items():
        assert hashlib.sha256((ROOT / source).read_bytes()).hexdigest() == expected


def test_readonly_archive_import_and_current_route_still_work(tmp_path):
    result = launch(["-c", "from tools.data.question_pool_proposition_pilot import safe_sender; "
                     "from tools.data.question_pool_coverage_execution_v3_4 import main; "
                     "from tools.data.question_pool_worker_route import make_client; print('imports_ok')"], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "imports_ok" in result.stdout


def test_current_cli_and_readonly_receipt_cli_remain_available(tmp_path):
    for name in ("question_pool_worker_route", "question_pool_coverage_receipt_ledger"):
        result = launch(["-m", "tools.data." + name, "--help"], tmp_path)
        assert result.returncode == 0, result.stderr


def test_archive_named_argument_does_not_block_unrelated_entrypoint(tmp_path):
    result = launch(["-c", "import tools.data; print('ok')", "-m",
                     "tools.data.question_pool_historical_resume"], tmp_path)
    assert result.returncode == 0, result.stderr


def test_same_basename_outside_archive_is_not_blocked(tmp_path):
    script = tmp_path / "question_pool_historical_resume.py"
    script.write_text("import tools.data; print('unrelated_ok')", encoding="utf-8")
    result = launch([str(script)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "unrelated_ok" in result.stdout


def test_module_launch_with_python_options_still_blocked(tmp_path):
    result = launch(["-X", "utf8", "-m", "tools.data.question_pool_historical_resume"], tmp_path)
    assert "archived_question_pool_cli_disabled" in result.stderr


def test_runpy_archive_script_blocks_with_mocked_network(tmp_path):
    # A local test bootstrap mocks HTTP; it never contacts the actual provider.
    script = str(ROOT / "tools/data/question_pool_historical_resume.py")
    code = ("import runpy, urllib.request; "
            "urllib.request.urlopen=lambda *a, **k: (_ for _ in ()).throw(AssertionError('NETWORK_REACHED')); "
            f"runpy.run_path({script!r}, run_name='__main__')")
    result = launch(["-c", code], tmp_path)
    assert "archived_question_pool_cli_disabled" in result.stderr
    assert "NETWORK_REACHED" not in result.stderr
