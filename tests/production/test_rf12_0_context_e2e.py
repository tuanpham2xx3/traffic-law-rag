from fastapi.testclient import TestClient

from tests.production.test_be11_chat_history import (
    API_HOST,
    USER_A,
    FakeHistory,
    build_app,
    token,
    _wait_completed,
)


def test_rf12_smalltalk_between_legal_turns_stays_provider_free_and_history_scoped(tmp_path) -> None:
    history = FakeHistory()
    app = build_app(tmp_path, history)
    with TestClient(app, base_url=f"https://{API_HOST}") as client:
        first = client.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={"idempotency_key": "rf12-legal-1", "message": "Diem b khoan 1 Dieu 32 quy dinh gi?"},
        )
        assert first.status_code == 202
        conversation_id = first.json()["conversation_id"]
        _wait_completed(client, first.json()["request_id"])
        provider_calls_after_first = len(app.state.test_provider.calls)

        smalltalk = client.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={"conversation_id": conversation_id, "idempotency_key": "rf12-thanks", "message": "cam on"},
        )
        assert smalltalk.status_code == 202
        smalltalk_status = _wait_completed(client, smalltalk.json()["request_id"])

        followup = client.post(
            "/v1/ask",
            headers={
                "origin": "https://hoidapgiaothong.pqt69.site",
                "authorization": f"Bearer {token(USER_A)}",
            },
            json={
                "conversation_id": conversation_id,
                "idempotency_key": "rf12-followup",
                "message": "Vay khoan do con hieu luc khong?",
            },
        )
        assert followup.status_code == 202
        followup_status = _wait_completed(client, followup.json()["request_id"])

    assert smalltalk_status["result"]["source_verdict"] == "not_required"
    assert smalltalk_status["result"]["citations"] == []
    assert len(app.state.test_provider.calls) == provider_calls_after_first + 1
    assert followup_status["result"]["source_verdict"] != "not_required"
    prompt = app.state.test_provider.calls[-1]["prompt"]
    assert "Server-built dialogue context JSON" in prompt
    assert "Diem b khoan 1 Dieu 32" in prompt
    assert "cam on" in prompt
