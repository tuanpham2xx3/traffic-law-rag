from pathlib import Path


SCRIPT = Path("deploy/tencent/activate-demo-release.sh")


def test_activation_waits_for_liveness_before_session_smoke() -> None:
    source = SCRIPT.read_text(encoding="utf-8")

    assert "for attempt in $(seq 1 120)" in source
    assert "http://127.0.0.1:8000/health/live" in source
    assert source.index("/health/live") < source.index("/v1/session")
    assert "waiting for API (${attempt}/120)" not in source
    assert "waiting for API (%s/120)" in source
    assert '"$attempt"' in source
    assert "for _ in" not in source


def test_activation_switches_and_rolls_back_corpus_atomically() -> None:
    source = SCRIPT.read_text(encoding="utf-8")

    assert 'corpus_release="${2:-}"' in source
    assert 'old_corpus="$(readlink -f "$root/corpus/current")"' in source
    assert 'ln -sfn "$old_corpus" "$root/corpus/current"' in source
    assert 'ln -sfn "$new_corpus" "$root/corpus/current"' in source


def test_activation_does_not_hide_supervisor_start_failures() -> None:
    source = SCRIPT.read_text(encoding="utf-8")

    assert "supervisorctl restart traffic-rag-api" not in source
    assert source.count("supervisorctl stop traffic-rag-api") == 2
    assert source.count("supervisorctl start traffic-rag-api") == 2
    assert "supervisorctl start traffic-rag-api >/dev/null || true" not in source
    assert 'test -x "$new/deploy/tencent/run-api.sh"' in source
    assert 'cd "$new"' in source
    assert 'source "$release_env"' in source
    assert 'PYTHONPATH="$new" "$root/venv/bin/python" -c' in source
    assert "import ftfy; import traffic_rag.api.local_main" in source
