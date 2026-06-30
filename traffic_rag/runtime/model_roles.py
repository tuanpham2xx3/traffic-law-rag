"""Explicit task-role routing without inspecting or leaking user content."""

from __future__ import annotations

from dataclasses import dataclass

from traffic_rag.api_usage.profiles import ModelUsageProfile


ROLE_RAG = "rag"
ROLE_CHORE = "chore"
ROLE_CHORE_HARD = "chore_hard"
SUPPORTED_ROLES = {ROLE_RAG, ROLE_CHORE, ROLE_CHORE_HARD}


@dataclass(frozen=True)
class ModelRoute:
    role: str
    model_id: str
    reason: str


class ModelRoleRouter:
    """Routes an explicit backend task role to one configured model."""

    def __init__(self, profiles: dict[str, ModelUsageProfile]) -> None:
        self._by_role = {profile.role: profile for profile in profiles.values()}
        missing = SUPPORTED_ROLES - set(self._by_role)
        if missing:
            raise ValueError(f"Missing model roles: {sorted(missing)}")

    def route(self, role: str) -> ModelRoute:
        normalized = str(role).strip().casefold()
        if normalized not in SUPPORTED_ROLES:
            raise ValueError(f"Unsupported model role: {role!r}")
        profile = self._by_role[normalized]
        return ModelRoute(
            role=normalized,
            model_id=profile.model_id,
            reason="explicit_backend_task_role",
        )
