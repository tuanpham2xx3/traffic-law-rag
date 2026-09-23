"""Read-only QA report for an OCR candidate Markdown document."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from traffic_corpus.chunking.splitter import chunk_markdown_file
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


PAGE_MARKER = re.compile(r"<!--\s*tc_page:\s*(\d+)\s+method:\s*[^>]+-->")
ARTICLE_HEADING = re.compile(r"(?m)^\s*(?:#{1,6}\s*)?Điều\s+(\d+)\.")
SUSPICIOUS_PATTERNS = {
    "I1_number": re.compile(r"(?<![A-Za-z])I1(?![A-Za-z])"),
    "inverted_bang": re.compile("¡"),
    "replacement_char": re.compile("�"),
    "ocr_quote_junk": re.compile(r'["“”]\s*[_`]{1,}'),
    "legacy_stamp": re.compile(r"GỐNG THÔNG|CHINHPHU\.VNThời gian|Người ký:"),
    "mixed_page_number": re.compile(r"(?m)^\s*4I\s*$"),
    "dangling_xi": re.compile(r"(?m)^\s*xí\s*$"),
    "ocr_symbol_junk": re.compile(r"[§¬�]|^\s*[$ỊỈï][^\n]*$", re.MULTILINE),
    "broken_speed_unit": re.compile(r"knưh|km/⁄h"),
    "known_word_confusion": re.compile(
        r"chỉ nhánh|bản gôc|tín đụng|điều khiến|thồ sơ|áb dụng|cucung|xe ổ tô"
    ),
}


def audit_candidate(path: Path, *, expected_pages: int | None = None) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    parts = PAGE_MARKER.split(text)
    pages = {int(parts[index]): parts[index + 1] for index in range(1, len(parts), 2)}
    issues: list[dict[str, object]] = []
    for page, body in pages.items():
        issues.extend(
            find_ocr_issues(
                body,
                source_file=str(path),
                doc_id=path.stem,
                page=page,
                extract_method="reviewed",
            )
        )

    controls = [
        {"offset": offset, "codepoint": f"U+{ord(char):04X}", "name": unicodedata.name(char, "?")}
        for offset, char in enumerate(text)
        if unicodedata.category(char) in {"Cc", "Cf", "Co", "Cs"} and char not in "\n\r\t"
    ]
    chunks, warnings, articles = chunk_markdown_file(path, repo_root=Path.cwd())
    chunk_pages = [(chunk.page_start, chunk.page_end) for chunk in chunks]
    expected = set(range(1, expected_pages + 1)) if expected_pages else set(pages)
    marker_sequence = [int(value) for value in PAGE_MARKER.findall(text)]
    article_heading_numbers = [int(value) for value in ARTICLE_HEADING.findall(text)]
    expected_article_numbers = set(
        range(1, max(article_heading_numbers, default=0) + 1)
    )
    pattern_examples: dict[str, list[dict[str, object]]] = {}
    for name, pattern in SUSPICIOUS_PATTERNS.items():
        examples: list[dict[str, object]] = []
        for page, body in pages.items():
            for match in pattern.finditer(body):
                line = body.count("\n", 0, match.start()) + 1
                start = max(0, match.start() - 45)
                end = min(len(body), match.end() + 45)
                examples.append(
                    {
                        "page": page,
                        "line_in_page": line,
                        "match": match.group(0),
                        "context": body[start:end].replace("\n", " "),
                    }
                )
                if len(examples) >= 10:
                    break
            if len(examples) >= 10:
                break
        pattern_examples[name] = examples

    return {
        "path": str(path.resolve()),
        "markers": len(marker_sequence),
        "marker_min": min(marker_sequence, default=None),
        "marker_max": max(marker_sequence, default=None),
        "markers_in_order": marker_sequence == sorted(marker_sequence),
        "duplicate_markers": sorted(page for page, count in Counter(marker_sequence).items() if count > 1),
        "missing_markers": sorted(expected - set(marker_sequence)),
        "deterministic_issue_count": len(issues),
        "deterministic_issue_types": dict(Counter(str(issue["type"]) for issue in issues)),
        "deterministic_issue_examples": issues[:20],
        "unicode_control_count": len(controls),
        "unicode_controls": controls[:20],
        "suspicious_pattern_hits": {
            name: len(pattern.findall(text)) for name, pattern in SUSPICIOUS_PATTERNS.items()
        },
        "suspicious_pattern_examples": pattern_examples,
        "chunks": len(chunks),
        "articles": articles,
        "article_heading_count": len(article_heading_numbers),
        "article_heading_numbers": article_heading_numbers,
        "duplicate_article_headings": sorted(
            article for article, count in Counter(article_heading_numbers).items() if count > 1
        ),
        "missing_article_headings": sorted(expected_article_numbers - set(article_heading_numbers)),
        "chunks_with_pages": sum(start is not None and end is not None for start, end in chunk_pages),
        "chunk_page_min": min((start for start, _ in chunk_pages if start is not None), default=None),
        "chunk_page_max": max((end for _, end in chunk_pages if end is not None), default=None),
        "chunk_warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--expected-pages", type=int)
    args = parser.parse_args()
    print(json.dumps(audit_candidate(args.candidate, expected_pages=args.expected_pages), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
