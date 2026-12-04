"""Audit live citation metadata and source PDFs from Playwright result rows."""

from __future__ import annotations

import argparse
import io
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
from pypdf import PdfReader


def _slug(value: object) -> str:
    text = str(value or "").lower().strip().replace("đ", "d")
    text = "".join(
        character for character in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(character)
    )
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def citation_location(citation_id: str) -> dict[str, str]:
    parts = str(citation_id or "").split("::")
    # Table/schema citations are namespaced as table::<DOC>::pN::tN::...;
    # "table" is a chunk namespace, never the source document identifier.
    doc_index = 1 if parts and parts[0] == "table" else 0
    result: dict[str, str] = {"doc_id": parts[doc_index] if len(parts) > doc_index else ""}
    for part in parts[doc_index + 1:]:
        if part.startswith("dieu_"):
            result["article"] = part.removeprefix("dieu_")
        elif part.startswith("khoan_"):
            result["clause"] = part.removeprefix("khoan_")
        elif part.startswith("diem_"):
            result["point"] = part.removeprefix("diem_")
    return result


def metadata_failures(citation_id: str, detail: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    expected = citation_location(citation_id)
    path = detail.get("article_path") if isinstance(detail.get("article_path"), dict) else {}
    if str(detail.get("id") or "") != citation_id:
        failures.append("resolver_id_mismatch")
    if str(detail.get("doc_id") or "") != expected.get("doc_id"):
        failures.append("doc_id_mismatch")
    path_prefix = {"article": "dieu", "clause": "khoan", "point": "diem"}
    for key in ("article", "clause", "point"):
        wanted = expected.get(key)
        raw_path_value = str(path.get(key) or "").lower().strip()
        actual = _slug(raw_path_value).removeprefix(f"{path_prefix[key]}_")
        if key == "point" and (raw_path_value == "đ" or raw_path_value.endswith(" đ")):
            actual = "dd"
        if wanted and actual != _slug(wanted):
            failures.append(f"{key}_mismatch")
    page = detail.get("page_start")
    if not isinstance(page, int) or page < 1:
        failures.append("invalid_page_start")
    pdf_url = str(detail.get("pdf_url") or "")
    page_url = str(detail.get("pdf_page_url") or "")
    if not pdf_url.startswith("https://"):
        failures.append("invalid_pdf_url")
    if isinstance(page, int) and page > 0 and page_url != f"{pdf_url}#page={page}":
        failures.append("pdf_page_url_mismatch")
    if detail.get("verifier_status") != "passed" or detail.get("verified") is not True:
        failures.append("citation_not_verified")
    return failures


def load_citation_ids(results_path: Path) -> tuple[list[str], int]:
    rows = [json.loads(line) for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = {
        str(citation)
        for row in rows
        for citation in (row.get("citationIds") or [])
        if str(citation)
    }
    return sorted(ids), len(rows)


def _resolve(client: httpx.Client, api_origin: str, ids: list[str]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    resolved: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for start in range(0, len(ids), 50):
        batch = ids[start : start + 50]
        response = client.post(f"{api_origin.rstrip('/')}/v1/citations/resolve", json={"citation_ids": batch})
        response.raise_for_status()
        payload = response.json()
        for item in payload.get("citations") or []:
            resolved[str(item.get("id") or "")] = item
        missing.extend(str(item) for item in (payload.get("missing") or []))
    missing.extend(item for item in ids if item not in resolved and item not in missing)
    return resolved, sorted(set(missing))


def audit(results_path: Path, api_origin: str) -> dict[str, Any]:
    citation_ids, row_count = load_citation_ids(results_path)
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        resolved, missing = _resolve(client, api_origin, citation_ids)
        details: list[dict[str, Any]] = []
        pdf_cache: dict[str, tuple[int | None, list[str]]] = {}
        for citation_id in citation_ids:
            item = resolved.get(citation_id)
            failures = ["unresolved_citation"] if item is None else metadata_failures(citation_id, item)
            if item is not None:
                pdf_url = str(item.get("pdf_url") or "")
                if pdf_url and pdf_url not in pdf_cache:
                    pdf_failures: list[str] = []
                    page_count: int | None = None
                    try:
                        response = client.get(pdf_url)
                        if response.status_code != 200:
                            pdf_failures.append(f"pdf_http_{response.status_code}")
                        content_type = response.headers.get("content-type", "").lower()
                        if "application/pdf" not in content_type:
                            pdf_failures.append("pdf_content_type")
                        if "attachment" in response.headers.get("content-disposition", "").lower():
                            pdf_failures.append("pdf_forced_download")
                        if not response.content.startswith(b"%PDF-"):
                            pdf_failures.append("pdf_magic")
                        if not pdf_failures:
                            page_count = len(PdfReader(io.BytesIO(response.content)).pages)
                    except Exception as exc:  # operational evidence belongs in the report
                        pdf_failures.append(f"pdf_probe_error:{type(exc).__name__}")
                    pdf_cache[pdf_url] = (page_count, pdf_failures)
                page_count, pdf_failures = pdf_cache.get(pdf_url, (None, ["missing_pdf_url"]))
                failures.extend(pdf_failures)
                page_start = item.get("page_start")
                if isinstance(page_start, int) and page_count is not None and page_start > page_count:
                    failures.append("page_exceeds_pdf")
            details.append({
                "citation_id": citation_id,
                "doc_id": None if item is None else item.get("doc_id"),
                "page_start": None if item is None else item.get("page_start"),
                "pdf_url": None if item is None else item.get("pdf_url"),
                "failures": sorted(set(failures)),
            })

    counts = Counter(failure for row in details for failure in row["failures"])
    return {
        "decision": "PASS" if not counts and not missing else "FAIL",
        "result_row_count": row_count,
        "unique_citation_count": len(citation_ids),
        "resolved_count": len(resolved),
        "missing_count": len(missing),
        "unique_pdf_count": len(pdf_cache),
        "failure_count": sum(counts.values()),
        "failures_by_type": dict(sorted(counts.items())),
        "missing_citation_ids": missing,
        "citations": details,
    }


def write_report(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "citation-pdf-audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# Citation/PDF live audit",
        "",
        f"- Decision: **{report['decision']}**",
        f"- Result rows: {report['result_row_count']}",
        f"- Unique citations: {report['unique_citation_count']}",
        f"- Resolved: {report['resolved_count']}",
        f"- Unique PDFs: {report['unique_pdf_count']}",
        f"- Failures: {report['failure_count']}",
        "",
    ]
    if report["failures_by_type"]:
        lines.extend(["## Failures", ""])
        lines.extend(f"- `{name}`: {count}" for name, count in report["failures_by_type"].items())
        lines.append("")
    (output_dir / "citation-pdf-audit.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--api-origin", default="https://apipl.tuanpq.com")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.results, args.api_origin)
    write_report(report, args.output_dir)
    print(json.dumps({key: value for key, value in report.items() if key != "citations"}, ensure_ascii=False, indent=2))
    return 0 if report["decision"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
