from tools.eval.run_live_refusal_taxonomy import _actual_outcome, _ask


class _Response:
    def __init__(self, status_code: int, payload: dict, headers: dict[str, str] | None = None) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise AssertionError(f"unexpected HTTP {self.status_code}")


class _Session:
    def __init__(self) -> None:
        self.posts = 0
        self.post_bodies = []

    def post(self, *args, **kwargs):
        self.posts += 1
        self.post_bodies.append(kwargs.get("json"))
        if self.posts == 1:
            return _Response(429, {}, {"retry-after": "0"})
        return _Response(202, {"request_id": "request-1", "conversation_id": "conversation-1"})

    def get(self, *args, **kwargs):
        return _Response(200, {"status": "completed", "result": {}})


def test_actual_outcome_prefers_typed_refusal() -> None:
    snapshot = {
        "status": "refused",
        "result": {"outcome": {"type": "jurisdiction_gap", "reason_code": "unsupported_jurisdiction"}},
    }

    assert _actual_outcome(snapshot) == "jurisdiction_gap"


def test_actual_outcome_recognizes_clarification_and_scope_redirect() -> None:
    assert _actual_outcome({"status": "clarification_pending", "result": {}}) == "needs_clarification"
    assert _actual_outcome(
        {"status": "completed", "result": {"meta": {"intake": {"route": "out_of_scope"}}}}
    ) == "scope_redirect"
    assert _actual_outcome(
        {"status": "completed", "result": {"source_verdict": "unsupported_scope"}}
    ) == "scope_redirect"


def test_actual_outcome_keeps_operational_failure_separate() -> None:
    assert _actual_outcome({"status": "failed", "result": {}}) == "operational_error"


def test_ask_retries_rate_limit_with_a_fresh_admission(monkeypatch) -> None:
    monkeypatch.setattr("tools.eval.run_live_refusal_taxonomy.time.sleep", lambda _: None)
    session = _Session()
    snapshot, _ = _ask(
        session,
        api="https://api.example.test",
        headers={},
        csrf="csrf",
        message="question",
        timeout=5,
    )

    assert session.posts == 2
    assert snapshot["status"] == "completed"


def test_ask_carries_server_conversation_id_for_followup() -> None:
    session = _Session()
    session.posts = 1
    _ask(
        session,
        api="https://api.example.test",
        headers={},
        csrf="csrf",
        message="followup",
        timeout=5,
        conversation_id="conversation-1",
    )

    assert session.post_bodies[-1]["conversation_id"] == "conversation-1"
