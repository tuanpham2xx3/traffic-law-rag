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
    legal_candidate_mode: str = "off"
    legal_candidate_canary_percent: float = 0.0
    legal_candidate_kill_switch: bool = False
    parser_v2_mode: str = "off"
    parser_v2_canary_percent: float = 0.0
    parser_v2_kill_switch: bool = False
    role_aware_numeric_guard: bool = False

    @property
    def legal_candidate_enabled(self) -> bool:
        return self.legal_candidate_mode in {"shadow", "canary", "serve"} and not self.legal_candidate_kill_switch

    @property
    def parser_v2_enabled(self) -> bool:
        return self.parser_v2_mode in {"shadow", "canary", "serve"} and not self.parser_v2_kill_switch

    @classmethod
    def from_env(cls) -> "RF15Flags":
        # The deployment rollout config historically declared MODE=serve but
        # omitted the legacy ENABLED switch.  Treat an omitted switch as
        # enabled only for the explicit serve mode; an explicit false still
        # wins so the kill/rollback path remains available.
        enabled_value = os.getenv("TRAFFIC_RAG_RF15_ENABLED")
        enabled = (
            _bool("TRAFFIC_RAG_RF15_ENABLED", False)
            if enabled_value is not None
            else os.getenv("TRAFFIC_RAG_RF15_MODE", "").strip().lower() == "serve"
        )
        candidate_mode = os.getenv("TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_MODE", "off").strip().lower()
        if candidate_mode not in {"off", "shadow", "canary", "serve"}:
            candidate_mode = "off"
        try:
            canary_percent = float(os.getenv("TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_CANARY_PERCENT", "0"))
        except ValueError:
            canary_percent = 0.0
        if not 0.0 <= canary_percent <= 5.0:
            canary_percent = 0.0
        parser_v2_mode = os.getenv("TRAFFIC_RAG_PARSER_V2_MODE", "off").strip().lower()
        if parser_v2_mode not in {"off", "shadow", "canary", "serve"}:
            parser_v2_mode = "off"
        try:
            parser_v2_canary_percent = float(os.getenv("TRAFFIC_RAG_PARSER_V2_CANARY_PERCENT", "0"))
        except ValueError:
            parser_v2_canary_percent = 0.0
        if not 0.0 <= parser_v2_canary_percent <= 100.0:
            parser_v2_canary_percent = 0.0
        return cls(
            enabled=enabled,
            shadow_mode=_bool("TRAFFIC_RAG_RF15_SHADOW_MODE", True),
            max_scenarios=int(os.getenv("TRAFFIC_RAG_RF15_MAX_SCENARIOS", "2")),
            kill_switch=_bool("TRAFFIC_RAG_RF15_KILL_SWITCH", False),
            llm_slot_assistant_enabled=_bool("TRAFFIC_RAG_RF15_LLM_SLOTS_ENABLED", False),
            llm_slot_assistant_shadow=_bool("TRAFFIC_RAG_RF15_LLM_SLOTS_SHADOW", True),
            llm_slot_assistant_kill_switch=_bool("TRAFFIC_RAG_RF15_LLM_SLOTS_KILL_SWITCH", False),
            legal_candidate_mode=candidate_mode,
            legal_candidate_canary_percent=canary_percent,
            legal_candidate_kill_switch=_bool("TRAFFIC_RAG_RF15_LEGAL_CANDIDATE_KILL_SWITCH", False),
            parser_v2_mode=parser_v2_mode,
            parser_v2_canary_percent=parser_v2_canary_percent,
            parser_v2_kill_switch=_bool("TRAFFIC_RAG_PARSER_V2_KILL_SWITCH", False),
            role_aware_numeric_guard=_bool("TRAFFIC_RAG_ROLE_AWARE_NUMERIC_GUARD", False),
        )
