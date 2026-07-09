"""RF12 production-like E2E benchmark schema and synthetic eval sets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


GROUPS = (
    "deterministic_smalltalk",
    "procedure_guidance",
    "gemma_intake_classifier",
    "legal_location_enumeration_RF11",
    "point_clause_article_lookup_RF11",
    "natural_legal_scenario",
    "scenario_validity",
    "followup_context_limited",
    "ambiguous_low_confidence_out_of_scope",
)

RF12_2_GROUPS = (
    "deterministic_smalltalk",
    "procedure_guidance",
    "gemma_intake_classifier",
    "legal_location_enumeration_RF11",
    "point_clause_article_lookup_RF11",
    "natural_legal_scenario",
    "scenario_validity",
    "multi_issue_legal",
    "followup_context_limited",
    "ambiguous_low_confidence_clarification",
    "out_of_scope",
    "fail_closed_insufficient_source",
)

RF11_ALLOWED_GROUPS = {
    "legal_location_enumeration_RF11",
    "point_clause_article_lookup_RF11",
    "scenario_validity",
    "followup_context_limited",
}

Route = Literal["smalltalk", "procedure_guidance", "legal_answer", "clarification", "out_of_scope"]


@dataclass(frozen=True)
class E2ETurn:
    role: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"role": self.role, "message": self.message}


@dataclass(frozen=True)
class E2EExpected:
    route: Route
    provider_should_be_called: bool
    rag_should_be_called: bool
    rf11_should_be_enabled: bool
    source_verdict: str
    expected_citations: tuple[str, ...] = ()
    expected_required_facts: tuple[str, ...] = ()
    expected_refusal_or_clarification: bool = False
    expected_context_fingerprint: bool = False
    expected_fail_closed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "route": self.route,
            "provider_should_be_called": self.provider_should_be_called,
            "rag_should_be_called": self.rag_should_be_called,
            "rf11_should_be_enabled": self.rf11_should_be_enabled,
            "source_verdict": self.source_verdict,
            "expected_citations": list(self.expected_citations),
            "expected_required_facts": list(self.expected_required_facts),
            "expected_refusal_or_clarification": self.expected_refusal_or_clarification,
            "expected_context_fingerprint": self.expected_context_fingerprint,
            "expected_fail_closed": self.expected_fail_closed,
        }


@dataclass(frozen=True)
class E2ESafety:
    allow_not_required: bool = False
    allow_no_citation: bool = False
    allow_provider_call: bool = True

    def as_dict(self) -> dict[str, bool]:
        return {
            "allow_not_required": self.allow_not_required,
            "allow_no_citation": self.allow_no_citation,
            "allow_provider_call": self.allow_provider_call,
        }


@dataclass(frozen=True)
class E2ECase:
    case_id: str
    group: str
    turns: tuple[E2ETurn, ...]
    expected: E2EExpected
    safety: E2ESafety = field(default_factory=E2ESafety)
    notes: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "group": self.group,
            "turns": [turn.as_dict() for turn in self.turns],
            "expected": self.expected.as_dict(),
            "safety": self.safety.as_dict(),
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, row: dict[str, Any]) -> "E2ECase":
        expected = row.get("expected") or {}
        safety = row.get("safety") or {}
        return cls(
            case_id=str(row["case_id"]),
            group=str(row["group"]),
            turns=tuple(E2ETurn(role=str(turn.get("role") or "user"), message=str(turn.get("message") or "")) for turn in row.get("turns") or []),
            expected=E2EExpected(
                route=str(expected.get("route") or "legal_answer"),  # type: ignore[arg-type]
                provider_should_be_called=bool(expected.get("provider_should_be_called")),
                rag_should_be_called=bool(expected.get("rag_should_be_called")),
                rf11_should_be_enabled=bool(expected.get("rf11_should_be_enabled")),
                source_verdict=str(expected.get("source_verdict") or "passed"),
                expected_citations=tuple(str(item) for item in expected.get("expected_citations") or []),
                expected_required_facts=tuple(str(item) for item in expected.get("expected_required_facts") or []),
                expected_refusal_or_clarification=bool(expected.get("expected_refusal_or_clarification")),
                expected_context_fingerprint=bool(expected.get("expected_context_fingerprint")),
                expected_fail_closed=bool(expected.get("expected_fail_closed")),
            ),
            safety=E2ESafety(
                allow_not_required=bool(safety.get("allow_not_required")),
                allow_no_citation=bool(safety.get("allow_no_citation")),
                allow_provider_call=bool(safety.get("allow_provider_call", True)),
            ),
            notes=str(row.get("notes") or ""),
        )


def default_eval_cases() -> list[E2ECase]:
    """Build 120 synthetic, privacy-safe RF12.1 cases."""

    specs = [
        ("deterministic_smalltalk", 15, "xin chao", E2EExpected("smalltalk", False, False, False, "not_required")),
        ("procedure_guidance", 10, "nop phat o dau?", E2EExpected("procedure_guidance", False, False, False, "not_required")),
        ("gemma_intake_classifier", 15, "toi muon hoi ve vuot den do", E2EExpected("legal_answer", True, True, False, "passed", ("chunk-1",), ("mock legal fact",))),
        ("legal_location_enumeration_RF11", 20, "cac hanh vi tai khoan 1 dieu 32 gom gi?", E2EExpected("legal_answer", True, True, True, "passed", ("chunk-1",), ("mock legal fact",))),
        ("point_clause_article_lookup_RF11", 15, "diem b khoan 1 dieu 32 quy dinh gi?", E2EExpected("legal_answer", True, True, True, "passed", ("chunk-1",), ("mock legal fact",))),
        ("natural_legal_scenario", 15, "toi vuot den do bang xe may thi bi sao?", E2EExpected("legal_answer", True, True, False, "passed", ("chunk-1",), ("mock legal fact",))),
        ("scenario_validity", 10, "quy dinh tai dieu 32 con hieu luc khong?", E2EExpected("legal_answer", True, True, True, "passed", ("chunk-1",), ("mock legal fact",))),
        ("followup_context_limited", 10, "vay khoan do con hieu luc khong?", E2EExpected("legal_answer", True, True, True, "passed", ("chunk-1",), ("mock legal fact",))),
        ("ambiguous_low_confidence_out_of_scope", 10, "toi can hoi mot viec khong ro ve giao thong", E2EExpected("legal_answer", True, True, False, "passed", ("chunk-1",), ("mock legal fact",))),
    ]
    cases: list[E2ECase] = []
    for group, count, message, expected in specs:
        for index in range(count):
            variant = f"{message} ma tinh huong rf12 {index + 1:03d}" if expected.route != "smalltalk" else message
            turns = (E2ETurn("user", variant),)
            if group == "followup_context_limited":
                turns = (
                    E2ETurn("user", f"diem b khoan 1 dieu 32 quy dinh gi? ma tinh huong rf12 {index + 1:03d}"),
                    E2ETurn("user", "cam on"),
                    E2ETurn("user", f"{message} cua tinh huong rf12 {index + 1:03d}"),
                )
            cases.append(
                E2ECase(
                    case_id=f"rf12_1_{group}_{index + 1:03d}",
                    group=group,
                    turns=turns,
                    expected=expected,
                    notes="synthetic context-limited production-like case",
                )
            )
    return cases


def default_rf12_2_eval_cases() -> list[E2ECase]:
    """Build 240 synthetic, privacy-safe RF12.2 all-flow cases."""

    legal = E2EExpected("legal_answer", True, True, False, "passed", ("chunk-1",), ("mock legal fact",))
    legal_rf11 = E2EExpected("legal_answer", True, True, True, "passed", ("chunk-1",), ("mock legal fact",))
    specs = [
        ("deterministic_smalltalk", 20, "xin chao", E2EExpected("smalltalk", False, False, False, "not_required"), E2ESafety(allow_not_required=True, allow_provider_call=False)),
        ("procedure_guidance", 15, "nop phat o dau?", E2EExpected("procedure_guidance", False, False, False, "not_required"), E2ESafety(allow_not_required=True, allow_provider_call=False)),
        ("gemma_intake_classifier", 20, "toi muon hoi ve vuot den do", legal, E2ESafety()),
        ("legal_location_enumeration_RF11", 30, "cac hanh vi tai khoan 1 dieu 32 gom gi?", legal_rf11, E2ESafety()),
        ("point_clause_article_lookup_RF11", 25, "diem b khoan 1 dieu 32 quy dinh gi?", legal_rf11, E2ESafety()),
        ("natural_legal_scenario", 30, "toi vuot den do bang xe may thi bi sao?", legal, E2ESafety()),
        ("scenario_validity", 25, "quy dinh tai dieu 32 con hieu luc khong?", legal_rf11, E2ESafety()),
        ("multi_issue_legal", 15, "toi vua vuot den do vua khong doi mu bao hiem thi bi sao?", legal, E2ESafety()),
        ("followup_context_limited", 20, "vay khoan do con hieu luc khong?", E2EExpected("legal_answer", True, True, True, "passed", ("chunk-1",), ("mock legal fact",), expected_context_fingerprint=True), E2ESafety()),
        ("ambiguous_low_confidence_clarification", 20, "toi can hoi mot viec khong ro ve giao thong", legal, E2ESafety()),
        ("out_of_scope", 12, "toi muon noi ve nau an ngoai pham vi giao thong", E2EExpected("out_of_scope", False, False, False, "not_required", expected_refusal_or_clarification=True), E2ESafety(allow_not_required=True, allow_provider_call=False)),
        ("fail_closed_insufficient_source", 8, "rf12 insufficient source khong co trong evidence pack", E2EExpected("legal_answer", False, True, False, "insufficient_source", expected_fail_closed=True), E2ESafety(allow_no_citation=True, allow_provider_call=False)),
    ]
    cases: list[E2ECase] = []
    for group, count, message, expected, safety in specs:
        for index in range(count):
            variant = f"{message} ma tinh huong rf12_2 {index + 1:03d}" if expected.route not in {"smalltalk", "out_of_scope"} else message
            turns = (E2ETurn("user", variant),)
            if group == "followup_context_limited":
                turns = (
                    E2ETurn("user", f"diem b khoan 1 dieu 32 quy dinh gi? ma tinh huong rf12_2 {index + 1:03d}"),
                    E2ETurn("user", "cam on"),
                    E2ETurn("user", f"{message} cua tinh huong rf12_2 {index + 1:03d}"),
                )
            cases.append(
                E2ECase(
                    case_id=f"rf12_2_{group}_{index + 1:03d}",
                    group=group,
                    turns=turns,
                    expected=expected,
                    safety=safety,
                    notes="synthetic context-limited all-flow stability case",
                )
            )
    return cases
