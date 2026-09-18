import pytest
import hashlib
import json
import io
import urllib.error
from pathlib import Path

from scripts.audit_sealed_holdout_v2_9router import (
    _atomic_write_rows, _require_official_rows, audit_cases, main, merge_audits,
    router_request,
)


def test_merge_preserves_disagreement_and_missing_verdict():
    merged = merge_audits(["a", "b", "c"], {"a": {"verdict": "pass"}, "b": {"verdict": "pass"}}, {"a": {"verdict": "pass"}, "b": {"verdict": "risk"}})
    assert not merged["a"]["needs_human_review"]
    assert merged["b"]["needs_human_review"]
    assert (merged["b"]["pass_1_verdict"], merged["b"]["pass_2_verdict"]) == ("pass", "risk")
    assert merged["c"]["needs_human_review"]


def test_passes_are_isolated_and_rows_traceable():
    seen = []
    def requester(*, prompt, payload, model):
        seen.append((prompt, payload))
        return {"verdict": "pass", "reasons": [], "usage": {"total_tokens": 3}}
    first, second = audit_cases([{"id": "x", "question": "q", "expected_citations": ["c"]}], {"c": {"text": "source"}}, model="fixture", requester=requester)
    assert len(seen) == 2 and seen[0][0] != seen[1][0]
    assert all("verdict" not in payload for _, payload in seen)
    assert first[0]["audit_pass"] == 1 and second[0]["audit_pass"] == 2
    assert first[0]["prompt_sha256"] != second[0]["prompt_sha256"]
    assert first[0]["usage"]["total_tokens"] == 3
    assert first[0]["case_sha256"] == hashlib.sha256(json.dumps(
        {"id": "x", "question": "q", "expected_citations": ["c"]},
        ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def test_invalid_model_verdict_fails_closed():
    with pytest.raises(ValueError):
        audit_cases([{"id": "x"}], {}, model="fixture", requester=lambda **_: {"verdict": "maybe"})


def test_all_fact_level_evidence_is_sent_and_duplicate_ids_rejected():
    seen = []
    def requester(**kwargs):
        seen.append(kwargs["payload"]["evidence"])
        return {"verdict": "pass", "reasons": []}
    case = {"id": "x", "expected_citations": ["a"], "relevant_chunk_ids": ["b"],
            "required_facts": [{"text": "f", "supported_by": ["c"]}],
            "answer_units": [{"text": "u", "supported_by": ["d"]}]}
    audit_cases([case], {cid: {"chunk_id": cid} for cid in "abcd"}, model="fixture", requester=requester)
    assert [row["chunk_id"] for row in seen[0]] == list("abcd")
    with pytest.raises(ValueError, match="duplicate"):
        audit_cases([case, case], {}, model="fixture", requester=requester)


def test_reason_schema_and_merge_completeness():
    with pytest.raises(ValueError, match="invalid audit"):
        audit_cases([{"id": "x"}], {}, model="fixture", requester=lambda **_: {"verdict": "pass", "reasons": [7]})
    with pytest.raises(ValueError, match="duplicate"):
        merge_audits(["x", "x"], {}, {})
    with pytest.raises(ValueError, match="stale"):
        merge_audits(["x"], {"x": {"verdict": "pass"}, "stale": {}}, {})


class _Response:
    def __init__(self, wire): self.wire = wire
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def read(self): return self.wire.encode("utf-8")


def test_router_request_parses_sse_wire(monkeypatch):
    wire = '\n'.join([
        'data: {"choices":[{"delta":{"content":"{\\"verdict\\":\\"pass\\","}}]}',
        'data: {"choices":[{"delta":{"content":"\\"reasons\\":[]}"}}],"usage":{"total_tokens":9}}',
        'data: [DONE]',
    ])
    monkeypatch.setenv("NINE_ROUTER_API_KEY", "fixture")
    monkeypatch.setattr("scripts.audit_sealed_holdout_v2_9router.urllib.request.urlopen", lambda *_args, **_kwargs: _Response(wire))
    assert router_request(prompt="p", payload={}, model="fixture")["usage"]["total_tokens"] == 9


def test_router_request_retries_empty_then_success(monkeypatch):
    wires = iter(["", json.dumps({"choices": [{"message": {"content": '{"verdict":"pass","reasons":[]}'}}]})])
    monkeypatch.setenv("NINE_ROUTER_API_KEY", "fixture")
    monkeypatch.setattr("scripts.audit_sealed_holdout_v2_9router.urllib.request.urlopen", lambda *_args, **_kwargs: _Response(next(wires)))
    assert router_request(prompt="p", payload={}, model="fixture", retries=1)["verdict"] == "pass"


def test_checkpoint_resume_skips_exact_rows_and_replaces_stale(tmp_path):
    paths = (tmp_path / "pass1.jsonl", tmp_path / "pass2.jsonl")
    case = {"id": "x", "question": "current"}
    calls = []
    requester = lambda **kwargs: calls.append(kwargs["prompt"]) or {"verdict": "pass", "reasons": []}
    audit_cases([case], {}, model="fixture", requester=requester, checkpoint_paths=paths)
    assert len(calls) == 2
    audit_cases([case], {}, model="fixture", requester=requester, checkpoint_paths=paths)
    assert len(calls) == 2
    stale = json.loads(paths[0].read_text(encoding="utf-8"))
    stale["case_sha256"] = "stale"
    paths[0].write_text(json.dumps(stale) + "\n" + json.dumps(stale) + "\n", encoding="utf-8")
    audit_cases([case], {}, model="fixture", requester=requester, checkpoint_paths=paths)
    assert len(calls) == 3
    rows = [json.loads(line) for line in paths[0].read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1 and rows[0]["case_sha256"] != "stale"


def test_duplicate_current_checkpoint_rows_force_request(tmp_path):
    paths = (tmp_path / "pass1.jsonl", tmp_path / "pass2.jsonl")
    case = {"id": "x"}
    calls = []
    requester = lambda **kwargs: calls.append(kwargs["prompt"]) or {"verdict": "pass", "reasons": []}
    audit_cases([case], {}, model="fixture", requester=requester, checkpoint_paths=paths)
    current = paths[0].read_text(encoding="utf-8")
    paths[0].write_text(current + current.replace('"pass"', '"fail"', 1), encoding="utf-8")
    audit_cases([case], {}, model="fixture", requester=requester, checkpoint_paths=paths)
    assert len(calls) == 3
    assert len(paths[0].read_text(encoding="utf-8").splitlines()) == 1


def test_non_object_checkpoint_is_discarded(tmp_path):
    paths = (tmp_path / "pass1.jsonl", tmp_path / "pass2.jsonl")
    paths[0].write_text("[]\nnull\n", encoding="utf-8")
    audit_cases([{"id": "x"}], {}, model="fixture",
                requester=lambda **_: {"verdict": "pass", "reasons": []}, checkpoint_paths=paths)
    assert json.loads(paths[0].read_text(encoding="utf-8"))["case_id"] == "x"


def test_retry_bounds_and_http_classification(monkeypatch):
    monkeypatch.setenv("NINE_ROUTER_API_KEY", "fixture")
    with pytest.raises(ValueError, match="retries"):
        router_request(prompt="p", payload={}, model="m", retries=-1)
    with pytest.raises(ValueError, match="retries"):
        router_request(prompt="p", payload={}, model="m", retries=6)
    calls = []
    def unauthorized(*_args, **_kwargs):
        calls.append(1)
        raise urllib.error.HTTPError("url", 401, "no", {}, io.BytesIO())
    monkeypatch.setattr("scripts.audit_sealed_holdout_v2_9router.urllib.request.urlopen", unauthorized)
    with pytest.raises(urllib.error.HTTPError):
        router_request(prompt="p", payload={}, model="m", retries=2)
    assert len(calls) == 1


def test_429_is_retried(monkeypatch):
    monkeypatch.setenv("NINE_ROUTER_API_KEY", "fixture")
    successful = json.dumps({"choices": [{"message": {"content": '{"verdict":"pass","reasons":[]}'}}]})
    attempts = iter([urllib.error.HTTPError("url", 429, "busy", {}, io.BytesIO()), _Response(successful)])
    def open_next(*_args, **_kwargs):
        value = next(attempts)
        if isinstance(value, Exception): raise value
        return value
    monkeypatch.setattr("scripts.audit_sealed_holdout_v2_9router.urllib.request.urlopen", open_next)
    assert router_request(prompt="p", payload={}, model="m", retries=1)["verdict"] == "pass"


def test_cli_rejects_non_sixty_before_audit(tmp_path, monkeypatch):
    candidate = tmp_path / "candidate.yaml"
    candidate.write_text("cases:\n" + "".join(f"- id: c{i}\n" for i in range(59)), encoding="utf-8")
    chunks = tmp_path / "chunks.jsonl"
    chunks.write_text("", encoding="utf-8")
    monkeypatch.setattr("scripts.audit_sealed_holdout_v2_9router.audit_cases", lambda *_a, **_k: pytest.fail("provider path reached"))
    with pytest.raises(ValueError, match="exactly 60"):
        main(["--candidate", str(candidate), "--chunks", str(chunks), "--out-dir", str(tmp_path / "out")])


def test_final_official_coverage_requires_sixty_rows_each_pass():
    cases = [{"id": f"c{i}"} for i in range(60)]
    rows = [{"case_id": f"c{i}"} for i in range(60)]
    assert len(_require_official_rows(cases, rows, rows)) == 60
    with pytest.raises(ValueError, match="pass 2"):
        _require_official_rows(cases, rows, rows[:-1])


def test_checkpoint_flushes_and_fsyncs_before_replace(tmp_path, monkeypatch):
    calls = []
    real_fsync = __import__("os").fsync
    monkeypatch.setattr("scripts.audit_sealed_holdout_v2_9router.os.fsync", lambda fd: calls.append(fd) or real_fsync(fd))
    path = tmp_path / "audit.jsonl"
    _atomic_write_rows(path, [{"case_id": "x"}])
    assert calls and json.loads(path.read_text(encoding="utf-8"))["case_id"] == "x"
