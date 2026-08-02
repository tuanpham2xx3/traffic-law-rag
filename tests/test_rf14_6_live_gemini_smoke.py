from tools.rf14_6_live_gemini_smoke import _approval_allows, _safe_target


def test_requires_approved_nonproduction_sandbox_and_fingerprint():
    approval = {"approved": True, "billing_limit_confirmed": True, "target_environment": "staging", "allowed_tests": ["provider_redteam"]}
    assert _approval_allows(approval, {"sandbox_env_fingerprint": "sha256:environment"}, target="staging")[0] is True
    assert _approval_allows({**approval, "approved": False}, {"sandbox_env_fingerprint": "x"}, target="staging")[0] is False


def test_refuses_production_like_or_nonlocal_targets():
    assert _safe_target("http://127.0.0.1:8000", "local") is True
    assert _safe_target("https://api.example.com", "staging") is False
    assert _safe_target("https://anything.example.com", "local") is False
