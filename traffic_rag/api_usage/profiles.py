"""Validated model-specific usage profiles."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_PROFILE_PATH = Path("config/gemini.usage-profiles.json")


@dataclass(frozen=True)
class ModelUsageProfile:
    model_id: str
    role: str
    rpm: int
    rpd: int
    tpm: int | None


def load_usage_profiles(path: Path | str = DEFAULT_PROFILE_PATH) -> dict[str, ModelUsageProfile]:
    profile_path = Path(path)
    if not profile_path.exists():
        return {}
    payload: Any = json.loads(profile_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Gemini usage profiles must be a JSON object")
    result: dict[str, ModelUsageProfile] = {}
    for model_id, raw in payload.items():
        if not isinstance(model_id, str) or not isinstance(raw, dict):
            raise ValueError("Invalid Gemini usage profile entry")
        rpm = int(raw["rpm"])
        rpd = int(raw["rpd"])
        tpm_raw = raw.get("tpm")
        tpm = None if tpm_raw is None else int(tpm_raw)
        role = str(raw.get("role") or "").strip()
        if rpm < 1 or rpd < 1 or (tpm is not None and tpm < 1) or not role:
            raise ValueError(f"Invalid limits for model profile {model_id}")
        result[model_id] = ModelUsageProfile(
            model_id=model_id,
            role=role,
            rpm=rpm,
            rpd=rpd,
            tpm=tpm,
        )
    return result
