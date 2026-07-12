"""RF15 safe-by-default feature flags."""
from __future__ import annotations
import os
from dataclasses import dataclass

def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}

@dataclass(frozen=True)
class RF15Flags:
    enabled: bool = False
    shadow_mode: bool = True
    max_scenarios: int = 2
    kill_switch: bool = False
    llm_slot_assistant_enabled: bool = False
    llm_slot_assistant_shadow: bool = True
    llm_slot_assistant_kill_switch: bool = False
    @classmethod
    def from_env(cls) -> "RF15Flags":
        return cls(
            _bool("TRAFFIC_RAG_RF15_ENABLED", False),
            _bool("TRAFFIC_RAG_RF15_SHADOW_MODE", True),
            int(os.getenv("TRAFFIC_RAG_RF15_MAX_SCENARIOS", "2")),
            _bool("TRAFFIC_RAG_RF15_KILL_SWITCH", False),
            _bool("TRAFFIC_RAG_RF15_LLM_SLOTS_ENABLED", False),
            _bool("TRAFFIC_RAG_RF15_LLM_SLOTS_SHADOW", True),
            _bool("TRAFFIC_RAG_RF15_LLM_SLOTS_KILL_SWITCH", False),
        )
