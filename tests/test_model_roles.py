import json

import pytest

from traffic_rag.api_usage.profiles import load_usage_profiles
from traffic_rag.runtime.model_roles import ModelRoleRouter


def test_profile_file_and_model_role_router(tmp_path):
    profile_path = tmp_path / "profiles.json"
    profile_path.write_text(
        json.dumps(
            {
                "flash": {"role": "rag", "rpm": 12, "tpm": 225000, "rpd": 450},
                "gemma26": {"role": "chore", "rpm": 12, "tpm": None, "rpd": 1350},
                "gemma31": {"role": "chore_hard", "rpm": 12, "tpm": None, "rpd": 1350},
            }
        ),
        encoding="utf-8",
    )
    router = ModelRoleRouter(load_usage_profiles(profile_path))

    assert router.route("rag").model_id == "flash"
    assert router.route("chore").model_id == "gemma26"
    assert router.route("chore_hard").model_id == "gemma31"
    with pytest.raises(ValueError):
        router.route("unknown")
