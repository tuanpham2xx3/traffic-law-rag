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
