from __future__ import annotations

from pathlib import Path

import pytest

from tools.ops.be12a_product_smoke import main as be12a_smoke_main


def test_be12a_product_smoke_requires_user_and_ops_credentials(tmp_path: Path) -> None:
    env_file = tmp_path / "production.env"
    env_file.write_text(
        "\n".join(
            [
                "TRAFFIC_RAG_API_HOST=api.example.test",
                "TRAFFIC_RAG_OPS_HOST=ops.example.test",
                "TRAFFIC_RAG_ALLOWED_ORIGIN=https://www.example.test",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as error:
        be12a_smoke_main(["--env-file", str(env_file)])

    assert "TRAFFIC_RAG_BE12A_USER_A_JWT" in str(error.value)


def test_be12a_product_smoke_never_embeds_secret_test_values() -> None:
    source = Path("tools/ops/be12a_product_smoke.py").read_text(encoding="utf-8")

    assert "service_role" not in source
    assert "SUPABASE_SERVICE_ROLE" not in source
    assert "feedback comments" in source
    assert "response bodies" in source
