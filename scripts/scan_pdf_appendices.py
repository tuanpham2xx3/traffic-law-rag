"""Scan every raw PDF for appendix/form candidates.

This is a deterministic discovery pass.  It does not rewrite OCR text, infer
legal effect, or send pages to an LLM.  It records accepted, rejected, and
uncertain candidates so a later parser/reviewer can work from a reproducible
inventory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_RAW_ROOT = Path("data/laws/raw")
DEFAULT_OUTPUT_ROOT = Path("data/laws/curation/appendices_v1")
DEFAULT_SUMMARY = Path("data/laws/eval/research/appendix_scan_summary.json")
DEFAULT_ERRORS = Path("data/laws/eval/research/appendix_scan_errors.jsonl")

APPENDIX_RE = re.compile(r"^\s*(?:PHỤ\s*LỤC|PHU\s*LUC)\s+(?P<label>[IVXLCDM]+|\d+)\b(?P<rest>.*)$", re.I)
FORM_RE = re.compile(
    r"^\s*(?:MẪU|MAU)\s*(?:SỐ|SO|S0)?\s*(?P<number>\d+[A-Z]?|[IVXLCDM]+)?\s*[.\-:)]?\s*(?P<title>.*)$",
    re.I,
)
FORM_WORD_RE = re.compile(r"\b(?:MẪU|MAU|PHIẾU|PHIEU|ĐƠN|DON|TỜ KHAI|TO KHAI|GIẤY CHỨNG NHẬN|GIAY CHUNG NHAN)\b", re.I)
INSTRUCTION_RE = re.compile(r"\b(?:HƯỚNG DẪN CÁCH GHI|HUONG DAN CACH GHI|HƯỚNG DẪN GHI|HUONG DAN GHI)\b", re.I)
SIGNATURE_RE = re.compile(r"\b(?:KÝ|KY|ĐÓNG DẤU|DONG DAU|ĐẠI DIỆN|DAI DIEN)\b", re.I)
APPENDIX_FILENAME_RE = re.compile(r"(?:__|[-_])(?:pl|phu[_ ]?luc|bieu[_ ]?mau|mau)[-_]?\d*|(?:__|[-_])kem(?:\d+)?\b", re.I)
DOC_ID_RE = re.compile(
    r"(?P<id>(?:LAW-(?:DUONGBO|TTATGTDB)-\d{4}|(?:TT|ND)-\d{1,3}-\d{4}(?:-[A-Z]+)?))",
    re.I,
)
PAGE_MARKER_RE = re.compile(r"<!--\s*tc_page:\s*(?P<page>\d+)\s+method:\s*(?P<method>[^>]+)-->\s*")


def _clean(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").replace("\x00", " ")
    text = text.replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", text).strip()


def _sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _infer_doc_id(path: Path) -> str:
    candidates = [path.stem, path.parent.name, path.name]
    for value in candidates:
        match = DOC_ID_RE.search(value)
        if match:
            return match.group("id").upper()
    return re.sub(r"(?:__|[-_])(?:phan|part)\d+$", "", path.stem, flags=re.I)


def _filename_hint(path: Path) -> bool:
    return bool(APPENDIX_FILENAME_RE.search(path.stem) or APPENDIX_FILENAME_RE.search(path.parent.name))


def _alpha_ratio(text: str) -> float:
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return 0.0
    return sum(char.isupper() for char in letters) / len(letters)


def _plain_heading_line(text: str) -> str:
    """Remove presentation-only Markdown around an OCR heading.

    Gemini/page cleanup may preserve headings as ``**Phụ lục II**``.  The
    appendix detector operates on semantic text, so those wrappers must not
    change the detected boundary.  Only edge markers are removed; meaningful
    punctuation inside the heading is preserved.
    """

    line = _clean(text)
    previous = None
    while line != previous:
        previous = line
        line = re.sub(r"^(?:#{1,6}\s+|>{1,3}\s+)", "", line).strip()
        line = re.sub(r"^(?:\*\*|__)(.*?)(?:\*\*|__)$", r"\1", line).strip()
    return line


def _is_appendix_heading(lines: list[str], index: int) -> tuple[str, str] | None:
    line = _plain_heading_line(lines[index])
    match = APPENDIX_RE.match(line)
    if not match:
        return None
    label = match.group("label").upper()
    rest = _clean(match.group("rest"))
    context = " ".join(_clean(value) for value in lines[index : index + 5] if _clean(value))
    rest_lower = rest.lower()
    # A wrapped sentence can begin with "Phụ lục II kèm theo...".  Treat it as
    # a real heading only when the next lines supply a title/form signal.
    looks_like_reference = rest_lower.startswith(("kèm theo", "kem theo", "ban hành kèm", "ban hanh kem", "của ", "cua "))
    has_title_signal = bool(FORM_RE.match(_clean(lines[index + 1])) if index + 1 < len(lines) else False)
    has_title_signal = has_title_signal or bool(FORM_WORD_RE.search(context))
    if looks_like_reference and (not has_title_signal or len(line) > 100):
        return None
    if len(line) > 240 and not has_title_signal:
        return None
    if rest or has_title_signal or _alpha_ratio(line) >= 0.45 or len(line) <= 40:
        return label, line
    return None


def _form_heading(lines: list[str], index: int) -> dict[str, Any] | None:
    line = _plain_heading_line(lines[index])
    # Lowercase "mẫu ..." is usually a prose reference inside an amendment,
    # not the start of a printed form.  Real headings in this corpus use
    # "Mẫu", "MẪU", or "MAU" at the beginning of a line.
    stripped = line.lstrip()
    if stripped.startswith(("mẫu ", "mẫu số", "mau ", "mau so")):
        return None
    match = FORM_RE.match(line)
    if not match or not (match.group("number") or match.group("title")):
        return None
    title = _clean(match.group("title"))
    if not title:
        for next_line in lines[index + 1 : index + 4]:
            next_line = _clean(next_line)
            if next_line:
                title = next_line
                break
    title_lower = title.lower()
    if "ban hành kèm theo" in title_lower or "ban hanh kem theo" in title_lower:
        return None
    # Long prose references such as "Mẫu số 04 Phụ lục III kèm theo..."
    # are not printed form boundaries.  Actual form titles may contain a
    # short parenthetical note, so apply this guard only to reference-heavy
    # titles rather than every occurrence of the words.
    if len(title) > 80 and any(
        marker in title_lower
        for marker in ("kèm theo", "kem theo", "phụ lục", "phu luc", "quy định tại", "quy dinh tai")
    ):
        return None
    return {
        "form_no": (match.group("number") or "").upper() or None,
        "form_title": title[:300],
        "heading_raw": line[:300],
        "line_index": index,
    }


def _classify(text: str, forms: list[dict[str, Any]], appendix_heading: bool, filename_hint: bool) -> tuple[str, list[str], float]:
    lower = text.lower()
    blank_signal = bool(re.search(r"(?:☐|☑|□||……|\.\.\.|_{3,})", text))
    form_phrase_signal = bool(
        re.search(
            r"\b(?:phiếu|phieu|tờ khai|to khai|mẫu biểu|mau bieu|đơn đề nghị|don de nghi|đơn đăng ký|don dang ky|giấy chứng nhận|giay chung nhan|bản xác nhận|ban xac nhan|báo cáo|bao cao)\b",
            lower,
        )
    )
    explicit_form_signal = bool(forms or INSTRUCTION_RE.search(text) or (form_phrase_signal and (blank_signal or SIGNATURE_RE.search(text))))
    signals: list[str] = []
    if appendix_heading:
        signals.append("appendix_heading")
    if forms:
        signals.append("form_heading")
    if filename_hint:
        signals.append("appendix_filename")
    if INSTRUCTION_RE.search(text):
        signals.append("completion_instructions")
    if SIGNATURE_RE.search(text):
        signals.append("signature_or_confirmation")
    if blank_signal:
        signals.append("blank_fields_or_checkboxes")
    if "tài liệu kèm theo" in lower or "tai lieu kem theo" in lower:
        signals.append("attachment_section")
    if "bảng cập nhật" in lower or "bang cap nhat" in lower:
        signals.append("change_log_section")
    if forms and re.search(r"giấy chứng nhận|giay chung nhan|certificate", lower):
        content_class = "certificate_template"
    elif explicit_form_signal:
        content_class = "attached_form"
    elif re.search(r"danh mục|danh muc|bảng|bang|biểu số|bieu so", lower):
        content_class = "reference_table"
    elif appendix_heading and re.search(r"quy định|quy dinh|mức|muc|ngưỡng|nguong|chu kỳ|chu ky", lower):
        content_class = "normative_appendix"
    else:
        content_class = "mixed_appendix" if appendix_heading else "needs_review"
    score = 0.42
    score += 0.22 if appendix_heading else 0
    score += 0.22 if forms else 0
    score += 0.10 if filename_hint else 0
    score += 0.05 if INSTRUCTION_RE.search(text) else 0
    score += 0.05 if re.search(r"(?:☐|☑|□||……|\.\.\.|_{3,})", text) else 0
    return content_class, sorted(set(signals)), min(round(score, 3), 0.99)


def _extract_pages(
    path: Path,
    *,
    ocr_pages: dict[int, dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract native text and optionally fill blank pages from OCR-v2 raw pages.

    Native text remains authoritative whenever it exists.  OCR is an explicit
    augmentation for pages whose PDF text layer is empty; every augmented page
    carries its run/method metadata for later audit.
    """
    pages: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    def _page_record(page_no: int, text: str, backend: str) -> dict[str, Any]:
        native_text = bool(_clean(text))
        record: dict[str, Any] = {
            "page": page_no,
            "text": text,
            "backend": backend,
            "native_text": native_text,
            "ocr_text": False,
            "text_source": "native_text" if native_text else "none",
        }
        override = (ocr_pages or {}).get(page_no)
        if not native_text and override:
            ocr_text = str(override.get("text") or "")
            if _clean(ocr_text):
                record.update(
                    {
                        "text": ocr_text,
                        "backend": "ocr_v2",
                        "ocr_text": True,
                        "text_source": "ocr_v2",
                        "ocr_run": override.get("run_dir"),
                        "ocr_doc_id": override.get("doc_id"),
                        "ocr_method": override.get("method"),
                        "ocr_review_status": override.get("ocr_review_status"),
                    }
                )
        return record

    try:
        import fitz

        document = fitz.open(path)
        try:
            for page_no, page in enumerate(document, start=1):
                text = page.get_text("text", sort=True) or ""
                pages.append(_page_record(page_no, text, "pymupdf"))
        finally:
            document.close()
        return pages, errors
    except Exception as exc:
        errors.append({"stage": "pymupdf", "error": type(exc).__name__, "message": str(exc)[:300]})
    try:
        import pdfplumber

        with pdfplumber.open(path) as document:
            for page_no, page in enumerate(document.pages, start=1):
                pages.append(_page_record(page_no, page.extract_text() or "", "pdfplumber"))
    except Exception as exc:
        errors.append({"stage": "pdfplumber", "error": type(exc).__name__, "message": str(exc)[:300]})
    return pages, errors


def _scan_unique_pdf(
    path: Path,
    source_rel: str,
    digest: str,
    aliases: list[str],
    *,
    ocr_pages: dict[int, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    doc_id = _infer_doc_id(path)
    pages, errors = _extract_pages(path, ocr_pages=ocr_pages)
    filename_hint = _filename_hint(path)
    page_texts = [_clean(item.get("text", "")) for item in pages]
    native_text_pages = sum(bool(item.get("native_text")) for item in pages)
    ocr_pages_used = sum(bool(item.get("ocr_text")) for item in pages)
    total_text_pages = sum(bool(text) for text in page_texts)
    page_count = len(pages)
    scan_errors: list[dict[str, Any]] = []
    scan_errors.extend({"source_pdf": source_rel, **error} for error in errors)
    if not pages:
        scan_errors.append({"source_pdf": source_rel, "stage": "page_extraction", "error": "no_pages_extracted"})
    for item, text in zip(pages, page_texts):
        if not text:
            scan_errors.append({"source_pdf": source_rel, "stage": "text_layer", "page": item["page"], "error": "no_text_layer", "recommended_action": "ocr_or_manual_review"})

    appendix_events: list[dict[str, Any]] = []
    forms_by_page: dict[int, list[dict[str, Any]]] = {}
    for item, text in zip(pages, page_texts):
        lines = text.splitlines()
        for line_index in range(len(lines)):
            appendix = _is_appendix_heading(lines, line_index)
            if appendix:
                label, heading_raw = appendix
                appendix_events.append({"page": item["page"], "line_index": line_index, "appendix_label": label, "heading_raw": heading_raw})
            form = _form_heading(lines, line_index)
            if form:
                form = {"page": item["page"], **form}
                forms_by_page.setdefault(item["page"], []).append(form)

    # Collapse repeated appendix headers on adjacent pages with the same label.
    starts: list[dict[str, Any]] = []
    for event in appendix_events:
        if starts and event["appendix_label"] == starts[-1]["appendix_label"] and event["page"] <= starts[-1]["page"] + 1:
            continue
        if starts and event["page"] == starts[-1]["page"] and event["appendix_label"] == starts[-1]["appendix_label"]:
            continue
        starts.append(event)

    candidates: list[dict[str, Any]] = []
    for index, start in enumerate(starts):
        end_page = starts[index + 1]["page"] - 1 if index + 1 < len(starts) else page_count
        if end_page < start["page"]:
            continue
        candidate_pages = list(range(start["page"], end_page + 1))
        candidate_text = "\n".join(page_texts[page_no - 1] for page_no in candidate_pages if 0 < page_no <= page_count)
        forms = [form for page_no in candidate_pages for form in forms_by_page.get(page_no, [])]
        content_class, signals, confidence = _classify(candidate_text, forms, True, filename_hint)
        candidate_id = f"{doc_id}::appendix_candidate::p{start['page']}-{end_page}::{index + 1:02d}::{digest.split(':', 1)[1][:8]}"
        candidates.append(
            {
                "candidate_id": candidate_id,
                "source_pdf": source_rel,
                "source_aliases": aliases,
                "source_hash": digest,
                "parent_doc_id": doc_id,
                "page_start": start["page"],
                "page_end": end_page,
                "page_count": page_count,
                "text_layer_pages": native_text_pages,
                "text_coverage_pages": total_text_pages,
                "ocr_pages_used": ocr_pages_used,
                "pages_without_text_layer": page_count - native_text_pages,
                "ocr_required": native_text_pages < page_count,
                "heading_raw": start["heading_raw"],
                "appendix_label": start["appendix_label"],
                "forms": forms,
                "signals": signals,
                "predicted_class": content_class,
                "confidence": confidence,
                "decision": "accepted" if confidence >= 0.6 else "needs_review",
                "review_status": "needs_manual_review",
                "warnings": ["one_or_more_pages_without_text_layer"] if native_text_pages < page_count else [],
                "page_previews": [
                    {"page": page_no, "text_chars": len(page_texts[page_no - 1]), "preview": page_texts[page_no - 1][:280]}
                    for page_no in candidate_pages
                    if 0 < page_no <= page_count and page_texts[page_no - 1]
                ][:8],
            }
        )

    if not candidates and (filename_hint or any(forms_by_page.values())):
        forms = [form for page_no in sorted(forms_by_page) for form in forms_by_page[page_no]]
        if forms:
            # Without an appendix heading, use each printed form heading as a
            # conservative boundary. This avoids making an entire amendment
            # document look like one giant form candidate.
            form_starts: list[dict[str, Any]] = []
            for form in forms:
                if form_starts and form["page"] == form_starts[-1]["page"]:
                    continue
                form_starts.append(form)
            for form_index, form_start in enumerate(form_starts, start=1):
                start_page = int(form_start["page"])
                end_page = int(form_starts[form_index]["page"] - 1) if form_index < len(form_starts) else page_count
                if end_page < start_page:
                    continue
                candidate_pages = list(range(start_page, end_page + 1))
                candidate_text = "\n".join(page_texts[page_no - 1] for page_no in candidate_pages if 0 < page_no <= page_count)
                content_class, signals, confidence = _classify(candidate_text, [form_start], False, filename_hint)
                signals = sorted(set(signals + ["appendix_boundary_inferred_from_form_heading"]))
                candidate_id = f"{doc_id}::appendix_candidate::p{start_page}-{end_page}::{form_index:02d}::{digest.split(':', 1)[1][:8]}"
                candidates.append(
                    {
                        "candidate_id": candidate_id,
                        "source_pdf": source_rel,
                        "source_aliases": aliases,
                        "source_hash": digest,
                        "parent_doc_id": doc_id,
                        "page_start": start_page,
                        "page_end": end_page,
                        "page_count": page_count,
                        "text_layer_pages": native_text_pages,
                        "text_coverage_pages": total_text_pages,
                        "ocr_pages_used": ocr_pages_used,
                        "pages_without_text_layer": page_count - native_text_pages,
                        "ocr_required": native_text_pages < page_count,
                        "heading_raw": form_start["heading_raw"],
                        "appendix_label": None,
                        "forms": [form_start],
                        "signals": signals,
                        "predicted_class": content_class,
                        "confidence": confidence,
                        "decision": "needs_review",
                        "review_status": "needs_manual_review",
                        "warnings": ["appendix_boundary_inferred_from_form_heading"],
                        "page_previews": [
                            {"page": page_no, "text_chars": len(page_texts[page_no - 1]), "preview": page_texts[page_no - 1][:280]}
                            for page_no in candidate_pages
                            if page_texts[page_no - 1]
                        ][:8],
                    }
                )
        elif filename_hint:
            candidate_text = "\n".join(page_texts)
            content_class, signals, confidence = _classify(candidate_text, [], False, filename_hint)
            signals = sorted(set(signals + ["filename_only_boundary_fallback"]))
            candidate_id = f"{doc_id}::appendix_candidate::p1-{page_count}::01::{digest.split(':', 1)[1][:8]}"
            candidates.append(
                {
                    "candidate_id": candidate_id,
                    "source_pdf": source_rel,
                    "source_aliases": aliases,
                    "source_hash": digest,
                    "parent_doc_id": doc_id,
                    "page_start": 1,
                    "page_end": page_count,
                    "page_count": page_count,
                        "text_layer_pages": native_text_pages,
                        "text_coverage_pages": total_text_pages,
                        "ocr_pages_used": ocr_pages_used,
                        "pages_without_text_layer": page_count - native_text_pages,
                        "ocr_required": native_text_pages < page_count,
                    "heading_raw": None,
                    "appendix_label": None,
                    "forms": [],
                    "signals": signals,
                    "predicted_class": content_class,
                    "confidence": confidence,
                    "decision": "needs_review",
                    "review_status": "needs_manual_review",
                    "warnings": ["appendix_boundary_inferred_from_filename"],
                    "page_previews": [
                        {"page": page_no, "text_chars": len(page_texts[page_no - 1]), "preview": page_texts[page_no - 1][:280]}
                        for page_no in range(1, page_count + 1)
                        if page_texts[page_no - 1]
                    ][:8],
                }
            )

    pending_pages = sorted(
        int(item.get("page"))
        for item in pages
        if item.get("ocr_review_status") and item.get("page") is not None
    )
    if pending_pages:
        scan_errors.append(
            {
                "source_pdf": source_rel,
                "stage": "ocr_review",
                "pages": pending_pages,
                "error": "partial_review",
                "recommended_action": "manual_review_before_promotion",
            }
        )
        for candidate in candidates:
            if any(candidate["page_start"] <= page <= candidate["page_end"] for page in pending_pages):
                candidate.setdefault("warnings", []).append("ocr_review_pending_page")

    page_by_no = {int(item.get("page")): item for item in pages}
    page_map: list[dict[str, Any]] = []
    for candidate in candidates:
        for page_no in range(candidate["page_start"], candidate["page_end"] + 1):
            text = page_texts[page_no - 1] if 0 < page_no <= page_count else ""
            page_record = page_by_no.get(page_no, {})
            page_map.append(
                {
                    "candidate_id": candidate["candidate_id"],
                    "source_pdf": source_rel,
                    "source_hash": digest,
                    "parent_doc_id": doc_id,
                    "page": page_no,
                    "text_layer": bool(page_record.get("native_text")),
                    "ocr_text": bool(page_record.get("ocr_text")),
                    "text_source": page_record.get("text_source"),
                    "ocr_run": page_record.get("ocr_run"),
                    "ocr_method": page_record.get("ocr_method"),
                    "ocr_review_status": page_record.get("ocr_review_status"),
                    "text_chars": len(text),
                    "form_headings": forms_by_page.get(page_no, []),
                    "preview": text[:400],
                }
            )

    pdf_record = {
        "source_pdf": source_rel,
        "source_aliases": aliases,
        "source_hash": digest,
        "parent_doc_id": doc_id,
        "page_count": page_count,
        "text_layer_pages": native_text_pages,
        "text_coverage_pages": total_text_pages,
        "ocr_pages_used": ocr_pages_used,
        "pages_without_text_layer": page_count - native_text_pages,
        "all_text_layer_missing": bool(page_count and native_text_pages == 0),
        "partial_text_layer": bool(native_text_pages and native_text_pages < page_count),
        "ocr_augmented": bool(ocr_pages_used),
        "ocr_runs": sorted({str(item.get("ocr_run")) for item in pages if item.get("ocr_run")}),
        "ocr_review_pending_pages": pending_pages,
        "ocr_required": native_text_pages < page_count,
        "candidate_count": len(candidates),
        "status": "candidate_found" if candidates else ("text_layer_missing" if native_text_pages < page_count else "no_candidate"),
        "extraction_errors": errors,
        "scan_warnings": scan_errors,
    }
    return pdf_record, candidates, page_map + [{"source_pdf": source_rel, "source_hash": digest, "parent_doc_id": doc_id, "page": None, "document_level": True, "text_layer": native_text_pages > 0, "ocr_text": bool(ocr_pages_used), "text_coverage_pages": total_text_pages, "text_chars": sum(len(text) for text in page_texts), "preview": ""}]


def _md_cell(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().replace("|", r"\|")


def _render_review(pdf_records: list[dict[str, Any]], candidates: list[dict[str, Any]], errors: list[dict[str, Any]], *, raw_root: Path, run_id: str) -> str:
    counts = Counter(candidate.get("decision") for candidate in candidates)
    lines = [
        "# Appendix/form discovery review",
        "",
        "> Đây là kết quả quét phát hiện, chưa phải bản semantic đã duyệt. PDF gốc là nguồn sự thật; candidate cần đối chiếu theo trang trước khi parser/embedding.",
        "",
        f"- Run: `{run_id}`",
        f"- Raw root: `{raw_root.as_posix()}`",
        f"- PDF paths scanned: **{sum(len(item.get('source_aliases', [])) + 1 for item in pdf_records)}**",
        f"- Unique PDF contents: **{len(pdf_records)}**",
        f"- Candidates: **{len(candidates)}** (accepted={counts.get('accepted', 0)}, needs_review={counts.get('needs_review', 0)})",
        f"- OCR-v2 augmented pages: **{sum(int(item.get('ocr_pages_used', 0) or 0) for item in pdf_records)}**",
        f"- Scan errors/warnings: **{len(errors)}**",
        "",
        "## Candidate index",
        "",
        "| # | Candidate | PDF | Trang | Loại dự đoán | Confidence | Decision | Warning |",
        "|---:|---|---|---:|---|---:|---|---|",
    ]
    for index, candidate in enumerate(sorted(candidates, key=lambda item: (item.get("source_pdf", ""), item.get("page_start", 0), item.get("candidate_id", ""))), start=1):
        pages = f"{candidate['page_start']}–{candidate['page_end']}" if candidate["page_end"] != candidate["page_start"] else str(candidate["page_start"])
        warnings = "; ".join(candidate.get("warnings", [])) or "—"
        lines.append(
            f"| {index} | `{_md_cell(candidate['candidate_id'])}` | `{_md_cell(candidate['source_pdf'])}` | {pages} | `{candidate.get('predicted_class', '')}` | {candidate.get('confidence', '')} | `{candidate.get('decision', '')}` | {_md_cell(warnings)} |"
        )

    lines.extend(["", "## Review từng candidate", ""])
    for index, candidate in enumerate(sorted(candidates, key=lambda item: (item.get("source_pdf", ""), item.get("page_start", 0), item.get("candidate_id", ""))), start=1):
        lines.extend(
            [
                "---",
                "",
                f"### {index}. `{candidate['candidate_id']}`",
                "",
                f"- PDF: `{candidate['source_pdf']}`",
                f"- Parent doc: `{candidate['parent_doc_id']}`",
                f"- Trang: `{candidate['page_start']}–{candidate['page_end']}`",
                f"- Heading: `{_md_cell(candidate.get('heading_raw') or '(không có heading rõ)')}`",
                f"- Class dự đoán: `{candidate.get('predicted_class', '')}`; signals: `{', '.join(candidate.get('signals', []))}`",
                f"- Forms phát hiện: **{len(candidate.get('forms', []))}**",
            ]
        )
        for form in candidate.get("forms", []):
            lines.append(f"  - p.{form.get('page')}: Mẫu `{form.get('form_no') or '?'}` — {_md_cell(form.get('form_title'))}")
        lines.extend(["", "**Preview theo trang:**", ""])
        if candidate.get("page_previews"):
            for preview in candidate["page_previews"]:
                lines.append(f"- p.{preview['page']} ({preview['text_chars']} chars): {_md_cell(preview['preview'])}")
        else:
            lines.append("- _(không có text layer; cần OCR hoặc mở PDF)_")
        lines.extend(
            [
                "",
                "**Checklist:**",
                "",
                "- [ ] Đúng ranh giới phụ lục/mẫu",
                "- [ ] Đúng parent document và số mẫu",
                "- [ ] Đúng loại nội dung (`form`/`normative`/`certificate`/`reference`/`mixed`)",
                "- [ ] Các trang scan/ảnh đã được OCR hoặc đánh dấu rõ",
                "- [ ] Không nhầm câu dẫn chiếu trong thân luật thành heading phụ lục",
                "- **Kết luận:** `ACCEPT` / `FIX` / `REJECT`",
                "- **Ghi chú:**",
                "",
            ]
        )

    return "\n".join(lines)


def _input_paths(raw_root: Path, manifest: Path | None) -> tuple[list[Path], list[dict[str, Any]]]:
    if manifest is None:
        return sorted(path for path in raw_root.rglob("*.pdf") if path.is_file() and not path.name.startswith("~$")), []
    try:
        import yaml

        payload = yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        return [], [{"stage": "manifest", "source_manifest": str(manifest), "error": type(exc).__name__, "message": str(exc)[:300]}]
    paths: list[Path] = []
    errors: list[dict[str, Any]] = []
    for entry in payload.get("entries", []):
        relative_path = str(entry.get("relative_path", "")).strip()
        if not relative_path:
            errors.append({"stage": "manifest", "error": "missing_relative_path", "entry": entry})
            continue
        path = raw_root / relative_path
        if not path.exists():
            errors.append({"stage": "manifest", "source_pdf": relative_path, "error": "missing_manifest_pdf"})
            continue
        if path.suffix.lower() != ".pdf" or path.name.startswith("~$"):
            errors.append({"stage": "manifest", "source_pdf": relative_path, "error": "manifest_entry_not_scannable_pdf"})
            continue
        paths.append(path)
    return paths, errors


def _resolved_path(value: Any) -> str | None:
    if not value:
        return None
    try:
        return str(Path(str(value)).resolve()).casefold()
    except (OSError, ValueError):
        return None


def _load_ocr_page_rows(run_dir: Path, doc_id: str) -> dict[int, dict[str, Any]]:
    page_dir = run_dir / "raw_candidates" / doc_id
    rows: dict[int, dict[str, Any]] = {}
    if not page_dir.is_dir():
        return rows
    for path in sorted(page_dir.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            page = int(payload.get("page"))
            text = str(payload.get("text") or "")
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            continue
        rows[page] = {
            "text": text,
            "method": payload.get("method"),
            "run_dir": str(run_dir.resolve()).replace("\\", "/"),
            "doc_id": doc_id,
        }
    return rows


def _build_ocr_index(ocr_runs_root: Path | None) -> tuple[dict[str, dict[int, dict[str, Any]]], dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Index raw OCR-v2 page JSON by exact source PDF and fallback doc id."""
    if ocr_runs_root is None:
        return {}, {}, []
    exact: dict[str, dict[int, dict[str, Any]]] = {}
    by_doc: dict[str, list[dict[str, Any]]] = {}
    errors: list[dict[str, Any]] = []
    if not ocr_runs_root.is_dir():
        return {}, {}, [{"stage": "ocr_index", "error": "missing_ocr_runs_root", "path": str(ocr_runs_root)}]

    for run_dir in sorted(path for path in ocr_runs_root.iterdir() if path.is_dir()):
        manifest_path = run_dir / "run_manifest.json"
        manifest: dict[str, Any] = {}
        if manifest_path.is_file():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                errors.append({"stage": "ocr_index", "run_dir": str(run_dir), "error": type(exc).__name__})
        manifest_sources = {
            str(row.get("doc_id")): _resolved_path(row.get("source_pdf"))
            for row in manifest.get("documents", [])
            if isinstance(row, dict) and row.get("doc_id")
        }
        raw_root = run_dir / "raw_candidates"
        if not raw_root.is_dir():
            continue
        for page_dir in sorted(path for path in raw_root.iterdir() if path.is_dir()):
            doc_id = page_dir.name
            rows = _load_ocr_page_rows(run_dir, doc_id)
            if not rows:
                continue
            info = {
                "run_dir": run_dir,
                "doc_id": doc_id,
                "pages": rows,
                "page_count": len(rows),
                "status": manifest.get("status"),
            }
            by_doc.setdefault(doc_id.casefold(), []).append(info)
            source_key = manifest_sources.get(doc_id)
            if source_key:
                previous = exact.get(source_key)
                # Pilot runs for a document may contain only page 1.  Prefer
                # the most complete page set; for equal coverage prefer the
                # lexically latest run (normally the latest cleanup pass).
                if previous is None or len(rows) > len(previous):
                    exact[source_key] = rows
    return exact, by_doc, errors


def _resolve_candidate_source(value: str) -> str | None:
    """Resolve a candidate frontmatter source_pdf to the raw corpus path."""
    raw_value = str(value or "").strip().replace("\\", "/")
    if not raw_value:
        return None
    candidates = [Path(raw_value), Path.cwd() / raw_value, Path.cwd() / "data" / "laws" / "raw" / raw_value]
    for candidate in candidates:
        try:
            if candidate.is_file():
                return str(candidate.resolve()).casefold()
        except OSError:
            continue
    return None


def _load_candidate_pages(path: Path) -> tuple[dict[int, dict[str, Any]], str | None, str | None]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}, None, None
    source_pdf: str | None = None
    doc_id: str | None = None
    for key in ("source_pdf", "doc_id"):
        match = re.search(rf"(?m)^{re.escape(key)}:\s*(.+?)\s*$", text[:4000])
        if match:
            value = match.group(1).strip().strip("'\"")
            if key == "source_pdf":
                source_pdf = value
            else:
                doc_id = value
    matches = list(PAGE_MARKER_RE.finditer(text))
    rows: dict[int, dict[str, Any]] = {}
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body.startswith("<!-- tc_page_empty"):
            body = ""
        rows[int(match.group("page"))] = {
            "text": body,
            "method": match.group("method").strip(),
            "run_dir": str(path.resolve()).replace("\\", "/"),
            "doc_id": doc_id,
            "candidate_path": str(path.resolve()).replace("\\", "/"),
        }
    return rows, source_pdf, doc_id


def _build_candidate_index(candidate_index: Path | None) -> tuple[dict[str, dict[int, dict[str, Any]]], dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Index final OCR-v2 candidate Markdown pages by source PDF."""
    if candidate_index is None:
        return {}, {}, []
    try:
        payload = json.loads(candidate_index.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, {}, [{"stage": "ocr_candidate_index", "error": type(exc).__name__, "path": str(candidate_index)}]
    exact: dict[str, dict[int, dict[str, Any]]] = {}
    by_doc: dict[str, list[dict[str, Any]]] = {}
    errors: list[dict[str, Any]] = []
    for row in payload.get("documents", []):
        if not isinstance(row, dict) or not row.get("candidate"):
            continue
        candidate_path = Path(str(row["candidate"]))
        if not candidate_path.is_absolute():
            candidate_path = Path.cwd() / candidate_path
        pages, source_pdf, doc_id = _load_candidate_pages(candidate_path)
        if not pages:
            errors.append({"stage": "ocr_candidate_index", "error": "missing_page_markers", "candidate": str(candidate_path)})
            continue
        doc_id = doc_id or str(row.get("doc_id") or "")
        source_key = _resolve_candidate_source(source_pdf or "")
        info = {"run_dir": candidate_path, "doc_id": doc_id, "pages": pages, "page_count": len(pages), "status": row.get("status")}
        status = str(row.get("status") or "")
        pending_match = re.search(r"page[_-](\d+)[_-]review[_-]pending", status, re.I)
        if pending_match:
            pending_page = int(pending_match.group(1))
            if pending_page in pages:
                pages[pending_page]["ocr_review_status"] = status
        by_doc.setdefault(doc_id.casefold(), []).append(info)
        if source_key:
            previous = exact.get(source_key)
            if previous is None or len(pages) >= len(previous):
                exact[source_key] = pages
        else:
            errors.append({"stage": "ocr_candidate_index", "error": "source_pdf_unresolved", "candidate": str(candidate_path), "source_pdf": source_pdf})
    return exact, by_doc, errors


def _ocr_pages_for_pdf(
    path: Path,
    *,
    exact: dict[str, dict[int, dict[str, Any]]],
    by_doc: dict[str, list[dict[str, Any]]],
) -> tuple[dict[int, dict[str, Any]], dict[str, Any] | None]:
    source_key = _resolved_path(path)
    if source_key and source_key in exact:
        rows = exact[source_key]
        first = next(iter(rows.values()), {})
        return rows, {"source": "exact_manifest_source", "run_dir": first.get("run_dir"), "pages": len(rows)}
    inferred = _infer_doc_id(path).casefold()
    candidates = list(by_doc.get(inferred, []))
    if not candidates:
        return {}, None
    try:
        import fitz

        with fitz.open(path) as document:
            expected_pages = len(document)
    except Exception:
        expected_pages = None
    matching = [item for item in candidates if expected_pages is None or item["page_count"] == expected_pages]
    selected = sorted(matching or candidates, key=lambda item: (item["page_count"], str(item["run_dir"])), reverse=True)[0]
    rows = selected["pages"]
    return rows, {"source": "doc_id_fallback", "run_dir": str(selected["run_dir"].resolve()).replace("\\", "/"), "pages": len(rows)}


def run(
    raw_root: Path,
    output_root: Path,
    summary_path: Path,
    errors_path: Path,
    manifest: Path | None = None,
    ocr_runs_root: Path | None = None,
    ocr_candidate_index: Path | None = None,
) -> dict[str, Any]:
    pdf_paths, input_errors = _input_paths(raw_root, manifest)
    ocr_exact, ocr_by_doc, ocr_index_errors = _build_ocr_index(ocr_runs_root)
    candidate_exact, candidate_by_doc, candidate_index_errors = _build_candidate_index(ocr_candidate_index)
    # Final reviewed candidate pages are preferred over raw OCR pages for the
    # same PDF.  Raw page JSON remains the fallback for incomplete candidates.
    ocr_exact.update(candidate_exact)
    for key, rows in candidate_by_doc.items():
        ocr_by_doc.setdefault(key, []).extend(rows)
    grouped: dict[str, dict[str, Any]] = {}
    hash_errors: list[dict[str, Any]] = []
    for path in pdf_paths:
        source_rel = path.relative_to(raw_root).as_posix()
        try:
            digest = _sha256(path)
        except Exception as exc:
            hash_errors.append({"source_pdf": source_rel, "stage": "hash", "error": type(exc).__name__, "message": str(exc)[:300]})
            continue
        grouped.setdefault(digest, {"path": path, "source_rel": source_rel, "aliases": []})["aliases"].append(source_rel)

    pdf_records: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    page_map: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = list(input_errors) + list(hash_errors) + list(ocr_index_errors) + list(candidate_index_errors)
    ocr_augmented_pdfs = 0
    ocr_augmented_pages = 0
    for digest, group in sorted(grouped.items(), key=lambda item: item[1]["source_rel"]):
        aliases = [value for value in group["aliases"] if value != group["source_rel"]]
        try:
            ocr_pages, ocr_source = _ocr_pages_for_pdf(group["path"], exact=ocr_exact, by_doc=ocr_by_doc)
            record, found, mapping = _scan_unique_pdf(
                group["path"], group["source_rel"], digest, aliases, ocr_pages=ocr_pages
            )
            if ocr_source and record.get("ocr_pages_used"):
                ocr_augmented_pdfs += 1
                ocr_augmented_pages += int(record.get("ocr_pages_used") or 0)
                record["ocr_index_match"] = ocr_source
            elif (ocr_runs_root is not None or ocr_candidate_index is not None) and record.get("ocr_required"):
                record["ocr_index_match"] = None
                record.setdefault("scan_warnings", []).append({
                    "source_pdf": group["source_rel"],
                    "stage": "ocr_index",
                    "error": "no_matching_raw_ocr_pages",
                    "recommended_action": "run_ocr_v2_or_manual_review",
                })
            pdf_records.append(record)
            candidates.extend(found)
            page_map.extend(item for item in mapping if not item.get("document_level"))
            errors.extend({"source_pdf": group["source_rel"], **error} for error in record.get("extraction_errors", []))
            errors.extend(record.get("scan_warnings", []))
        except Exception as exc:
            errors.append({"source_pdf": group["source_rel"], "stage": "scan", "error": type(exc).__name__, "message": str(exc)[:300]})

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_root.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    errors_path.parent.mkdir(parents=True, exist_ok=True)
    (output_root / "appendix_candidate_inventory.jsonl").write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in candidates) + ("\n" if candidates else ""), encoding="utf-8")
    (output_root / "appendix_page_map.jsonl").write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in page_map) + ("\n" if page_map else ""), encoding="utf-8")
    (output_root / "appendix_pdf_inventory.jsonl").write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in pdf_records) + ("\n" if pdf_records else ""), encoding="utf-8")
    (output_root / "appendix_manual_review.md").write_text(_render_review(pdf_records, candidates, errors, raw_root=raw_root, run_id=run_id), encoding="utf-8")
    errors_path.write_text("\n".join(json.dumps(item, ensure_ascii=False) for item in errors) + ("\n" if errors else ""), encoding="utf-8")

    summary = {
        "run_id": run_id,
        "raw_root": str(raw_root.resolve()).replace("\\", "/"),
        "input_manifest": str(manifest.resolve()).replace("\\", "/") if manifest else None,
        "ocr_runs_root": str(ocr_runs_root.resolve()).replace("\\", "/") if ocr_runs_root else None,
        "ocr_candidate_index": str(ocr_candidate_index.resolve()).replace("\\", "/") if ocr_candidate_index else None,
        "pdf_paths_scanned": len(pdf_paths),
        "unique_pdf_contents": len(pdf_records),
        "duplicate_pdf_paths": len(pdf_paths) - len(pdf_records),
        "pdfs_with_candidates": sum(bool(item.get("candidate_count")) for item in pdf_records),
        "pdfs_with_missing_text_layer": sum(bool(item.get("ocr_required")) for item in pdf_records),
        "pdfs_all_text_layer_missing": sum(bool(item.get("all_text_layer_missing")) for item in pdf_records),
        "pdfs_partial_text_layer": sum(bool(item.get("partial_text_layer")) for item in pdf_records),
        "pages_without_text_layer": sum(int(item.get("pages_without_text_layer", 0)) for item in pdf_records),
        "ocr_augmented_pdfs": ocr_augmented_pdfs,
        "ocr_augmented_pages": ocr_augmented_pages,
        "candidates": len(candidates),
        "accepted": sum(item.get("decision") == "accepted" for item in candidates),
        "needs_review": sum(item.get("decision") == "needs_review" for item in candidates),
        "by_class": dict(Counter(item.get("predicted_class") for item in candidates)),
        "scan_errors_or_warnings": len(errors),
        "outputs": {
            "candidate_inventory": str((output_root / "appendix_candidate_inventory.jsonl").resolve()).replace("\\", "/"),
            "page_map": str((output_root / "appendix_page_map.jsonl").resolve()).replace("\\", "/"),
            "pdf_inventory": str((output_root / "appendix_pdf_inventory.jsonl").resolve()).replace("\\", "/"),
            "manual_review": str((output_root / "appendix_manual_review.md").resolve()).replace("\\", "/"),
            "errors": str(errors_path.resolve()).replace("\\", "/"),
        },
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-root", type=Path, default=DEFAULT_RAW_ROOT)
    parser.add_argument("--manifest", type=Path, default=None, help="Optional YAML manifest; when set, scan only its PDF entries.")
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--errors", type=Path, default=DEFAULT_ERRORS)
    parser.add_argument(
        "--ocr-runs-root",
        type=Path,
        default=None,
        help="Optional OCR-v2 runs root; fills only native pages with no text from raw_candidates/*.json.",
    )
    parser.add_argument(
        "--ocr-candidate-index",
        type=Path,
        default=None,
        help="Optional final_candidates_*.json; preferred reviewed page text for native pages with no text.",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                args.raw_root,
                args.output_root,
                args.summary,
                args.errors,
                args.manifest,
                args.ocr_runs_root,
                args.ocr_candidate_index,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
