"""CER/WER and legal-field scoring for a human-verified OCR gold JSONL."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Sequence


_PROTECTED = re.compile(
    r"\b(?:Điều\s+\d+[a-z]?|khoản\s+\d+[a-z]?|điểm\s+[a-zđ]|"
    r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d+(?:[.,]\d+)?\s*(?:đồng|triệu|tỷ|%|km/?h|mg/?l))\b",
    re.I,
)


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split())


def _distance(left: Sequence[Any], right: Sequence[Any]) -> int:
    if len(left) < len(right):
        left, right = right, left
    previous = list(range(len(right) + 1))
    for row_index, left_item in enumerate(left, start=1):
        current = [row_index]
        for col_index, right_item in enumerate(right, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[col_index] + 1,
                    previous[col_index - 1] + (left_item != right_item),
                )
            )
        previous = current
    return previous[-1]


def score_pair(reference: str, candidate: str) -> dict[str, Any]:
    ref = _normalize(reference)
    cand = _normalize(candidate)
    ref_words = ref.split()
    cand_words = cand.split()
    protected_ref = Counter(match.group(0).casefold() for match in _PROTECTED.finditer(ref))
    protected_cand = Counter(match.group(0).casefold() for match in _PROTECTED.finditer(cand))
    char_edits = _distance(ref, cand)
    word_edits = _distance(ref_words, cand_words)
    return {
        "reference_chars": len(ref),
        "reference_words": len(ref_words),
        "char_edits": char_edits,
        "word_edits": word_edits,
        "cer": char_edits / max(1, len(ref)),
        "wer": word_edits / max(1, len(ref_words)),
        "protected_exact": protected_ref == protected_cand,
        "protected_reference": dict(protected_ref),
        "protected_candidate": dict(protected_cand),
    }


def score_rows(rows: list[dict[str, Any]], *, require_verified: bool = True) -> dict[str, Any]:
    if require_verified and any(row.get("verified") is not True for row in rows):
        raise ValueError("Every OCR gold row must have verified=true")
    details: list[dict[str, Any]] = []
    totals = Counter()
    by_group: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        score = score_pair(str(row.get("reference") or ""), str(row.get("candidate") or ""))
        detail = {"doc_id": row.get("doc_id"), "page": row.get("page"), "group": row.get("group"), **score}
        details.append(detail)
        group = str(row.get("group") or "unknown")
        for key in ("reference_chars", "reference_words", "char_edits", "word_edits"):
            totals[key] += int(score[key])
            by_group[group][key] += int(score[key])
        totals["pages"] += 1
        by_group[group]["pages"] += 1
        totals["protected_pass"] += int(bool(score["protected_exact"]))
        by_group[group]["protected_pass"] += int(bool(score["protected_exact"]))

    def summary(counts: Counter[str]) -> dict[str, Any]:
        pages = counts["pages"]
        return {
            "pages": pages,
            "cer": counts["char_edits"] / max(1, counts["reference_chars"]),
            "wer": counts["word_edits"] / max(1, counts["reference_words"]),
            "protected_exact_rate": counts["protected_pass"] / max(1, pages),
        }

    return {
        "schema_version": "ocr-gold-score-v1",
        "summary": summary(totals),
        "by_group": {group: summary(counts) for group, counts in sorted(by_group.items())},
        "details": details,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score OCR candidates against verified page gold text.")
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--allow-unverified", action="store_true")
    args = parser.parse_args(argv)
    rows = [json.loads(line) for line in args.gold.read_text(encoding="utf-8").splitlines() if line.strip()]
    report = score_rows(rows, require_verified=not args.allow_unverified)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
