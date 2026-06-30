from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClassifierResult:
    scope: str
    intent: str
    slots: dict[str, str]
    confidence: float
    reason_code: str


class DisabledClarificationClassifier:
    async def classify(self, *, message: str, active_intents: tuple[str, ...]) -> ClassifierResult | None:
        return None
