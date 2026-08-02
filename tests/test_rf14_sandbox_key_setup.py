from pathlib import Path
from tools.rf14_sandbox_key_setup import replace_env_value

def test_replaces_only_requested_env_value(tmp_path: Path):
    env = tmp_path / "production.env"; env.write_text("GEMINI_PROVIDER=mock\nGEMINI_API_KEYS=old\nOTHER=value\n")
    replace_env_value(env, "GEMINI_API_KEYS", "new")
    assert env.read_text() == "GEMINI_PROVIDER=mock\nGEMINI_API_KEYS=new\nOTHER=value\n"
