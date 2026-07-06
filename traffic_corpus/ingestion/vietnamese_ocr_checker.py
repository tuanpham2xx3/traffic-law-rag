"""Diagnostic Vietnamese OCR checks.

The checker only reports possible issues. It never mutates legal text.
"""

from __future__ import annotations

import re
from typing import Any


COMMON_OCR_LEGAL_ERRORS = {
    "\u0110\u1ec9\u1ec1u": "\u0110i\u1ec1u",
    "\u0110i\u00eau": "\u0110i\u1ec1u",
    "Di\u1ec1u": "\u0110i\u1ec1u",
    "kh\u1ecfan": "kho\u1ea3n",
    "kho\u00e0n": "kho\u1ea3n",
    "diem": "\u0111i\u1ec3m",
    "\u0111i\u1ebfm": "\u0111i\u1ec3m",
    "ph\u01b0ong": "ph\u01b0\u01a1ng",
    "th\u00f2ng": "th\u00f4ng",
}

BAD_CHARS = ("\ufffd", "\x00", "\u25a1", "\u25a0")
RE_SUSPECT_CLAUSE_MARKER = re.compile(r"^\s*[Il\|]\.\s+\S+", re.M)
RE_SUSPECT_POINT_DOT = re.compile(r"^\s*([a-z\u0111])\.\s+\S+", re.I | re.M)
RE_SUSPECT_POINT_D = re.compile(r"^\s*d\)\s+\S+", re.I | re.M)


def find_ocr_issues(
    text: str,
    *,
    source_file: str,
    doc_id: str,
    page: int | None = None,
    chunk_id: str | None = None,
    extract_method: str | None = None,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for bad in BAD_CHARS:
        if bad in text:
            issues.append(
                _issue(
                    source_file=source_file,
                    doc_id=doc_id,
                    page=page,
                    chunk_id=chunk_id,
                    issue_type="bad_character",
                    original=bad,
                    suggestion="",
                    severity="error",
                    extract_method=extract_method,
                )
            )
    for original, suggestion in COMMON_OCR_LEGAL_ERRORS.items():
        for _ in re.finditer(re.escape(original), text):
            issues.append(
                _issue(
                    source_file=source_file,
                    doc_id=doc_id,
                    page=page,
                    chunk_id=chunk_id,
                    issue_type="possible_ocr_error",
                    original=original,
                    suggestion=suggestion,
                    severity="warning",
                    extract_method=extract_method,
                )
            )
    for match in RE_SUSPECT_CLAUSE_MARKER.finditer(text):
        issues.append(
            _issue(
                source_file=source_file,
                doc_id=doc_id,
                page=page,
                chunk_id=chunk_id,
                issue_type="suspect_clause_marker",
                original=match.group(0).strip(),
                suggestion="1. / numbered clause marker",
                severity="warning",
                extract_method=extract_method,
            )
        )
    for match in RE_SUSPECT_POINT_DOT.finditer(text):
        issues.append(
            _issue(
                source_file=source_file,
                doc_id=doc_id,
                page=page,
                chunk_id=chunk_id,
                issue_type="suspect_point_marker",
                original=match.group(0).strip(),
                suggestion=f"{match.group(1)})",
                severity="warning",
                extract_method=extract_method,
            )
        )
    return issues


def write_ocr_quality_markdown(issues: list[dict[str, Any]]) -> str:
    lines = ["# OCR quality report", ""]
    if not issues:
        lines.append("No OCR issues detected.")
        return "\n".join(lines) + "\n"
    lines.extend(
        [
            "| Doc | Page | Type | Original | Suggestion | Severity |",
            "|---|---:|---|---|---|---|",
        ]
    )
    for issue in issues:
        lines.append(
            "| "
            + " | ".join(
                [
                    str(issue.get("doc_id") or ""),
                    str(issue.get("page") or ""),
                    str(issue.get("type") or ""),
                    _md_cell(str(issue.get("original") or "")),
                    _md_cell(str(issue.get("suggestion") or "")),
                    str(issue.get("severity") or ""),
                ]
            )
            + " |"
        )
    return "\n".join(lines) + "\n"


def _issue(
    *,
    source_file: str,
    doc_id: str,
    page: int | None,
    chunk_id: str | None,
    issue_type: str,
    original: str,
    suggestion: str,
    severity: str,
    extract_method: str | None,
) -> dict[str, Any]:
    return {
        "source_file": source_file,
        "doc_id": doc_id,
        "page": page,
        "chunk_id": chunk_id,
        "type": issue_type,
        "original": original,
        "suggestion": suggestion,
        "severity": severity,
        "accepted": False,
        "extract_method": extract_method,
    }


def _md_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")
