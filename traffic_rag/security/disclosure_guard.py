"""Shape-based output inspection for content returned by public chat."""

from __future__ import annotations

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class DisclosureVerdict:
    safe: bool
    reason_codes: tuple[str, ...] = ()


_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("secret_assignment", re.compile(r"(?i)\b(?:gemini|google|openai|api|secret|access)[_ -]?(?:api[_ -]?)?(?:key|token)\s*[:=]\s*\S{12,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", re.I)),
    ("authorization_header", re.compile(r"(?i)\bauthorization\s*:\s*bearer\s+\S+")),
    ("internal_path", re.compile(r"(?i)(?:[a-z]:\\(?:project|users|windows)\\|/(?:opt|home|root|etc)/)[^\s]*")),
    ("stack_trace", re.compile(r"Traceback \(most recent call last\):|\bat\s+\S+\([^\n]+:\d+", re.I)),
    ("active_content", re.compile(r"<\s*script\b|\bon\w+\s*=|javascript\s*:", re.I)),
)


def inspect_public_answer(text: str) -> DisclosureVerdict:
    matched = tuple(code for code, pattern in _PATTERNS if pattern.search(str(text or "")))
    return DisclosureVerdict(safe=not matched, reason_codes=matched)


def safe_disclosure_response() -> str:
    return (
        "Mình không thể hiển thị câu trả lời này vì hệ thống phát hiện nội dung nội bộ "
        "hoặc không an toàn. Bạn hãy đặt lại câu hỏi về quy định giao thông cần tra cứu."
    )
