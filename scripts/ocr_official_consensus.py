"""Apply unresolved OCR proposals only when an official full-text source confirms them."""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup


PAGE_MARKER = re.compile(r"(<!--\s*tc_page:\s*\d+\s+method:\s*[^>]+-->)")
PAGE_NUMBER = re.compile(r"tc_page:\s*(\d+)")


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFC", value)
    value = value.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", value).strip().casefold()


def fetch_official_text(url: str) -> tuple[str, str]:
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    html = response.text
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one(".detail-content")
    if content is None:
        raise RuntimeError("official article has no .detail-content")
    paragraphs = [
        re.sub(r"\s+", " ", node.get_text("", strip=False)).strip()
        for node in content.find_all(["p", "h2", "h3", "h4"])
    ]
    paragraphs = [value for value in paragraphs if value]
    end = next(
        (index for index, value in enumerate(paragraphs) if value.startswith("Mức phạt người điều khiển xe ô tô")),
        len(paragraphs),
    )
    legal_text = "\n".join(paragraphs[:end]).strip()
    return legal_text, hashlib.sha256(html.encode("utf-8")).hexdigest()


def load_reviews(path: Path) -> dict[int, list[dict[str, Any]]]:
    result: dict[int, list[dict[str, Any]]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        result[int(row["page"])] = list(row.get("issues") or [])
    return result


def locate(text: str, issue: dict[str, Any]) -> tuple[int, int] | None:
    original = str(issue.get("original") or "")
    if not original:
        return None
    if text.count(original) == 1:
        start = text.index(original)
        return start, start + len(original)
    left = str(issue.get("left_context") or "")
    right = str(issue.get("right_context") or "")
    def flexible(value: str) -> str:
        return r"\s+".join(re.escape(part) for part in re.split(r"\s+", value) if part)

    if left or right:
        left_gap = r"\s+" if left and left[-1].isspace() else ""
        right_gap = r"\s+" if right and right[0].isspace() else ""
        pattern = (
            flexible(left)
            + left_gap
            + "(?P<target>"
            + flexible(original)
            + ")"
            + right_gap
            + flexible(right)
        )
        matches = list(re.finditer(pattern, text))
        if len(matches) == 1:
            return matches[0].span("target")
    for anchor, offset in (
        (left + original + right, len(left)),
        (left + original, len(left)),
        (original + right, 0),
    ):
        if anchor and text.count(anchor) == 1:
            start = text.index(anchor) + offset
            return start, start + len(original)
    return None


def official_score(issue: dict[str, Any], official: str) -> tuple[float, str]:
    suggestion = str(issue.get("suggestion") or "")
    left = str(issue.get("left_context") or "")[-90:]
    right = str(issue.get("right_context") or "")[:90]
    probe = normalize(left + suggestion + right)
    if len(probe) < 30:
        return 0.0, probe
    if probe in official:
        return 100.0, probe
    words = probe.split()
    candidates: set[int] = set()
    for width in (8, 6, 4):
        if len(words) < width:
            continue
        for word_index in range(0, len(words) - width + 1, max(1, width // 2)):
            anchor = " ".join(words[word_index : word_index + width])
            char_offset = len(" ".join(words[:word_index])) + (1 if word_index else 0)
            start = official.find(anchor)
            occurrences = 0
            while start >= 0 and occurrences < 5:
                candidates.add(max(0, start - char_offset))
                occurrences += 1
                start = official.find(anchor, start + 1)
        if candidates:
            break
    best = 0.0
    for estimated in candidates:
        for shift in range(-20, 21, 5):
            start = max(0, estimated + shift)
            window = official[start : start + len(probe)]
            best = max(best, SequenceMatcher(None, probe, window).ratio() * 100.0)
    return best, probe


def apply_consensus(
    candidate: str,
    reviews: dict[int, list[dict[str, Any]]],
    official_text: str,
) -> tuple[str, list[dict[str, Any]]]:
    parts = PAGE_MARKER.split(candidate)
    official = normalize(official_text)
    ledger: list[dict[str, Any]] = []
    for index in range(1, len(parts), 2):
        page_match = PAGE_NUMBER.search(parts[index])
        if page_match is None:
            continue
        page = int(page_match.group(1))
        body_index = index + 1
        body = parts[body_index]
        patches: list[tuple[int, int, str, int]] = []
        for issue_index, issue in enumerate(reviews.get(page, [])):
            original = str(issue.get("original") or "")
            suggestion = str(issue.get("suggestion") or "")
            if not original or original not in body or original == suggestion:
                continue
            confidence = float(issue.get("confidence") or 0.0)
            support = str(issue.get("source_support") or "none")
            score, probe = official_score(issue, official)
            location = locate(body, issue)
            original_normalized = normalize(original)
            suggestion_normalized = normalize(suggestion)
            exact_official_confirmation = (
                len(original_normalized) >= 8
                and bool(suggestion_normalized)
                and suggestion_normalized in official
                and original_normalized not in official
            )
            use_official_exact_bulk = exact_official_confirmation and body.count(original) > 1
            accepted = (
                confidence >= 0.95
                and support == "page_image"
                and (
                    (score >= 97.0 and location is not None)
                    or exact_official_confirmation
                )
            )
            ledger_index = len(ledger)
            ledger.append(
                {
                    "page": page,
                    "issue_index": issue_index,
                    "original": original,
                    "suggestion": suggestion,
                    "confidence": confidence,
                    "official_score": score,
                    "accepted": accepted,
                    "rejection_reason": None if accepted else "threshold_or_location",
                    "acceptance_mode": (
                        "official_exact_bulk" if accepted and use_official_exact_bulk
                        else "located_context" if accepted and location is not None
                        else "official_exact_unique" if accepted
                        else None
                    ),
                    "probe": probe,
                }
            )
            if accepted and location is not None and not use_official_exact_bulk:
                start, end = location
                patches.append((start, end, suggestion, ledger_index))
            elif accepted:
                cursor = 0
                while True:
                    start = body.find(original, cursor)
                    if start < 0:
                        break
                    end = start + len(original)
                    patches.append((start, end, suggestion, ledger_index))
                    cursor = end
        occupied: list[tuple[int, int]] = []
        for start, end, suggestion, ledger_index in sorted(patches, reverse=True):
            if any(start < other_end and end > other_start for other_start, other_end in occupied):
                ledger[ledger_index]["accepted"] = False
                ledger[ledger_index]["rejection_reason"] = "overlapping_patch"
                continue
            body = body[:start] + suggestion + body[end:]
            occupied.append((start, end))
        parts[body_index] = body
    return "".join(parts), ledger


def apply_verified_overrides(
    candidate: str, overrides: list[dict[str, Any]]
) -> tuple[str, list[dict[str, Any]]]:
    """Apply narrowly scoped human/PDF-verified replacements to one page only."""
    parts = PAGE_MARKER.split(candidate)
    ledger: list[dict[str, Any]] = []
    by_page: dict[int, list[dict[str, Any]]] = {}
    for override in overrides:
        by_page.setdefault(int(override["page"]), []).append(override)
    for index in range(1, len(parts), 2):
        page_match = PAGE_NUMBER.search(parts[index])
        if page_match is None:
            continue
        page = int(page_match.group(1))
        body_index = index + 1
        body = parts[body_index]
        for override in by_page.get(page, []):
            operation = str(override.get("operation") or "replace")
            if operation == "truncate_after":
                anchor = str(override["anchor"])
                actual_count = body.count(anchor)
                applied = actual_count == 1
                if applied:
                    body = body[: body.index(anchor) + len(anchor)].rstrip() + "\n"
                ledger.append(
                    {
                        "page": page,
                        "operation": operation,
                        "anchor": anchor,
                        "actual_count": actual_count,
                        "applied": applied,
                        "evidence": override.get("evidence"),
                    }
                )
                continue
            original = str(override["original"])
            suggestion = str(override["suggestion"])
            expected_count = int(override.get("expected_count", 1))
            actual_count = body.count(original)
            applied = actual_count == expected_count
            if applied:
                body = body.replace(original, suggestion)
            ledger.append(
                {
                    "page": page,
                    "operation": operation,
                    "original": original,
                    "suggestion": suggestion,
                    "expected_count": expected_count,
                    "actual_count": actual_count,
                    "applied": applied,
                    "evidence": override.get("evidence"),
                }
            )
        parts[body_index] = body
    return "".join(parts), ledger


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--official-url", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--official-snapshot", type=Path, required=True)
    parser.add_argument("--verified-overrides", type=Path)
    args = parser.parse_args()

    official_text, source_sha256 = fetch_official_text(args.official_url)
    candidate = args.candidate.read_text(encoding="utf-8")
    output, ledger = apply_consensus(candidate, load_reviews(args.reviews), official_text)
    override_ledger: list[dict[str, Any]] = []
    if args.verified_overrides:
        overrides = json.loads(args.verified_overrides.read_text(encoding="utf-8"))
        output, override_ledger = apply_verified_overrides(output, overrides)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.official_snapshot.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output, encoding="utf-8")
    args.official_snapshot.write_text(official_text + "\n", encoding="utf-8")
    args.ledger.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "accepted": sum(bool(row["accepted"]) for row in ledger),
                "considered": len(ledger),
                "verified_overrides_applied": sum(bool(row["applied"]) for row in override_ledger),
                "verified_overrides": override_ledger,
                "official_sha256": hashlib.sha256(official_text.encode("utf-8")).hexdigest(),
                "official_html_sha256": source_sha256,
                "out": str(args.out.resolve()),
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
