"""Inventory source-bound legal clause candidates without changing source editions.

Eligible means eligible for authoring review, never semantic or TRAIN admission.
Every nonblank source span is accounted for, including preambles and forms.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = re.compile(r"<!--\s*tc_page:\s*(\d+)\b.*?-->", re.I | re.S)
ARTICLE = re.compile(r"^\s*(?:#{1,6}\s+)?Điều\s+(\d+[a-zđ]?)\s*[.:]\s*(.*)$", re.I)
APPENDIX = re.compile(r"^\s*(?:#{1,6}\s+)?(?:\*\*)?PHỤ LỤC(?:\s+(?:số\s+)?([IVXLCDM]+|\d+))?\b", re.I)
ATTACHMENT = re.compile(r"^[\s#*]*(?:BIỂU GIÁ(?:\s+DỊCH VỤ)?|MẪU\s*SỐ\s*\d+|SỔ TIẾP NHẬN DỮ LIỆU)\b", re.I)
CLAUSE = re.compile(r"^[\s\"“‘']*(\d+)\\?\.\s+\S")
POINT = re.compile(r"^\s*([a-zđ])\)\s+\S", re.I)
EFFECT = re.compile(r"sửa đổi|bổ sung|bãi bỏ|thay thế|ngưng hiệu lực|hết hiệu lực", re.I)


def is_attachment_heading(line: str, match: re.Match | None) -> bool:
    """Reject wrapped references such as 'Phụ lục I kèm theo Nghị định này'."""
    if not match:
        return False
    rest = line[match.end():].strip(" *.:;—-()")
    if re.search(r"^(?:kèm theo|ban hành kèm|của|theo quy định|tại)\b", rest, re.I):
        return False
    if not rest:
        return True
    letters = "".join(char for char in rest if char.isalpha())
    return (bool(letters) and letters.isupper()) or line.lstrip().startswith("#")


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def normalized(value: str) -> str:
    return " ".join(PAGE.sub(" ", value).split())


def write_stage(out: Path, payload: dict[str, object], *, schema: str, inputs: list[Path], passed: bool) -> None:
    if out.exists():
        raise ValueError(f"immutable_output_exists:{out}")
    out.mkdir(parents=True)
    files = []
    for name, value in payload.items():
        if name.endswith(".jsonl"):
            data = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in value).encode("utf-8")
        else:
            data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
        (out / name).write_bytes(data)
        files.append({"path": name, "sha256": sha_bytes(data), "size_bytes": len(data)})
    manifest = {"schema": schema, "passed": passed, "files": files,
                "inputs": [{"path": str(p.resolve()), "sha256": sha_bytes(p.read_bytes())} for p in inputs],
                "train_admitted": False, "current_law_certified": False}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def topic_of(text: str) -> str:
    text = text.casefold()
    rules = [
        ("inspection_technical", ("kiểm định", "đăng kiểm", "khí thải", "an toàn kỹ thuật")),
        ("fees_finance", ("lệ phí", "mức thu", "bảo hiểm", "phí sử dụng")),
        ("licensing_training", ("giấy phép lái xe", "sát hạch", "đào tạo lái")),
        ("transport_business", ("kinh doanh vận tải", "phù hiệu", "vận tải hành khách")),
        ("infrastructure_safety", ("kết cấu hạ tầng", "hành lang", "công trình đường bộ")),
        ("procedures_documents", ("đăng ký xe", "hồ sơ", "thủ tục")),
        ("penalties_enforcement", ("phạt tiền", "xử phạt", "vi phạm")),
        ("validity_amendment", ("hiệu lực", "bãi bỏ", "sửa đổi", "bổ sung")),
    ]
    for topic, terms in rules:
        if any(term in text for term in terms):
            return topic
    return "other_normative"


def extract_source(source: dict, text: str) -> list[dict]:
    """Partition at structural boundaries, preserving every character offset.

    Ambiguous article numbering, quoted headings and unverified table/form spans
    are quarantined. Paragraph fragments retain their article and clause lead-in.
    """
    source_id = source["source_id"]
    instrument = source["instrument_id"]
    lines = list(re.finditer(r".*(?:\n|$)", text))
    page_matches = list(PAGE.finditer(text))
    page_offsets = [m.start() for m in page_matches]
    page_numbers = [int(m.group(1)) for m in page_matches]
    starts = {0, len(text)}
    events: dict[int, tuple[str, str | None, str]] = {}
    article_numbers = []
    appendix_active = False
    for match in lines:
        line = match.group().strip()
        if not line:
            continue
        am = ARTICLE.match(line)
        ap = APPENDIX.match(line)
        attachment = ATTACHMENT.match(line)
        ap = ap if is_attachment_heading(line, ap) else None
        attachment = attachment if is_attachment_heading(line, attachment) else None
        if ap or attachment:
            appendix_active = True
            starts.add(match.start())
            label = (ap.group(1) or "unnumbered") if ap else "attachment_" + sha_bytes(line.encode())[:10]
            events[match.start()] = ("appendix", label, line)
        elif am and not appendix_active:
            starts.add(match.start())
            events[match.start()] = ("article", am.group(1), line)
            article_numbers.append(am.group(1))
        elif CLAUSE.match(line) or POINT.match(line) or line.startswith("|"):
            starts.add(match.start())
        elif line.startswith("#"):
            starts.add(match.start())
            if re.match(r"^#{1,6}\s+(?:Chương|Mục|Phần)\b", line, re.I):
                events[match.start()] = ("structural", None, line)
    numeric = [int(re.match(r"\d+", number).group()) for number in article_numbers]
    ambiguous_numbering = any(b <= a for a, b in zip(numeric, numeric[1:]))
    current_article = current_appendix = current_clause = None
    heading = ""
    clause_lead = ""
    units = []
    boundaries = sorted(starts)
    for start, end in zip(boundaries, boundaries[1:]):
        raw = text[start:end]
        if not normalized(raw):
            continue
        event = events.get(start)
        if event and event[0] == "article":
            current_article, current_appendix, current_clause = event[1], None, None
            heading, clause_lead = event[2], ""
        elif event and event[0] == "appendix":
            current_article, current_appendix, current_clause = None, event[1], None
            heading, clause_lead = event[2], ""
        elif event and event[0] == "structural":
            current_article = current_appendix = current_clause = None
            heading, clause_lead = event[2], ""
        first = next((line.strip() for line in raw.splitlines() if line.strip() and not PAGE.fullmatch(line.strip())), "")
        clause = CLAUSE.match(first)
        point = POINT.match(first)
        if clause:
            current_clause = clause.group(1)
            clause_lead = normalized(raw)
        page_index = bisect.bisect_right(page_offsets, start) - 1
        page_start = page_numbers[page_index] if page_index >= 0 else None
        contained_pages = [int(m.group(1)) for m in PAGE.finditer(raw)]
        pages = list(dict.fromkeys(([page_start] if page_start is not None else []) + contained_pages))
        quote = normalized(raw)
        kind = "amendment_effect" if EFFECT.search(heading + " " + quote) else "normative"
        disposition, reason = "eligible", "source_bound_normative_candidate_requires_semantic_review"
        if current_appendix:
            kind = "form_or_appendix"
            disposition, reason = "quarantined", "appendix_semantics_require_verified_table_or_form_receipt"
        elif not current_article:
            kind = "structural_or_preamble"
            disposition, reason = "excluded", "outside_identified_normative_article"
        elif first.startswith("|") or "\n|" in raw:
            kind = "unverified_table_fact"
            disposition, reason = "quarantined", "table_row_column_context_requires_verified_receipt"
        elif ambiguous_numbering:
            disposition, reason = "quarantined", "nonmonotonic_or_duplicate_article_headings"
        elif not pages:
            disposition, reason = "quarantined", "physical_pdf_page_not_bound"
        elif len(quote.split()) < 6 or (event and len(raw.strip().splitlines()) == 1):
            disposition, reason = "excluded", "heading_or_fragment_without_answer_content"
        elif quote.endswith(":"):
            disposition, reason = "excluded", "list_lead_in_not_standalone_answer_unit"
        elif "[Bảng tại PDF" in quote:
            disposition, reason = "quarantined", "external_semantic_table_context_not_joined"
        elif re.search(r"\[(?:Cần điền|CAN DIEN)|\.{5,}|_{4,}", quote, re.I):
            disposition, reason = "quarantined", "blank_form_or_unresolved_placeholder"
        family = f"{instrument}::dieu_{current_article}" if current_article else f"{instrument}::phu_luc_{current_appendix}" if current_appendix else f"{instrument}::preamble"
        uid = "au::" + sha_bytes(f"{source_id}:{start}:{end}:{sha_bytes(raw.encode('utf-8'))}".encode())[:24]
        units.append({"unit_id": uid, "source_id": source_id, "instrument_id": instrument,
                      "source_md": source["markdown_path"], "source_sha256": source["markdown_sha256"],
                      "char_start": start, "char_end": end, "raw_quote": raw, "quote": quote,
                      "quote_sha256": sha_bytes(raw.encode("utf-8")), "physical_pages": pages,
                      "page_coordinate_system": "physical_pdf_part_local", "pdf_bindings": source["pdf_bindings"],
                      "article": current_article, "clause": current_clause, "point": point.group(1) if point else None,
                      "appendix": current_appendix, "family": family, "heading_context": heading,
                      "inherited_clause_context": clause_lead if point else "", "type": kind,
                      "topic": topic_of(heading + " " + quote), "priority": "A" if kind == "normative" else "B",
                      "disposition": disposition, "reason": reason, "semantic_reviewed": False,
                      "train_admitted": False, "current_law_certified": False})
    return units


def build_inventory(source_root: Path, registry_dir: Path) -> tuple[list[dict], dict]:
    registry = load_jsonl(registry_dir / "source-files.jsonl")
    units = []
    for source in registry:
        path = source_root / source["markdown_path"]
        data = path.read_bytes()
        if sha_bytes(data) != source["markdown_sha256"]:
            raise ValueError(f"source_hash_mismatch:{source['source_id']}")
        # Explicit LF conversion is avoided: persisted offsets bind decoded bytes exactly.
        text = data.decode("utf-8-sig")
        extracted = extract_source(source, text)
        if any(text[row["char_start"]:row["char_end"]] != row["raw_quote"] for row in extracted):
            raise ValueError("source_offset_integrity_failed")
        units.extend(extracted)
    counts = Counter(row["disposition"] for row in units)
    by_instrument = []
    for instrument in sorted({row["instrument_id"] for row in registry}):
        rows = [row for row in units if row["instrument_id"] == instrument]
        by_instrument.append({"instrument_id": instrument, "structural_units": len(rows),
                              "dispositions": dict(Counter(row["disposition"] for row in rows)),
                              "eligible_candidate_units": sum(row["disposition"] == "eligible" for row in rows)})
    summary = {"schema": "all33-answer-unit-inventory-v1", "passed": True,
               "gate": "PASS_SOURCE_BOUND_STRUCTURAL_INVENTORY", "source_files": len(registry),
               "instruments": len(by_instrument), "units": len(units), "dispositions": dict(counts),
               "unknown_dispositions": 0, "source_offset_errors": 0,
               "by_instrument": by_instrument, "semantic_answer_unit_completeness_certified": False,
               "denominator_kind": "structural clause/point candidates, not independently enumerated atomic legal facts",
               "authoring_allowed": False, "train_admitted": False}
    return units, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT / "data/laws/unified37/v1")
    parser.add_argument("--registry", type=Path, default=ROOT / "reports/all33-coverage-v2/01-registry")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-coverage-v2/02-answer-units")
    args = parser.parse_args()
    units, summary = build_inventory(args.source_root, args.registry)
    dispositions = [{key: row[key] for key in ("unit_id", "source_id", "instrument_id", "disposition", "reason")} for row in units]
    write_stage(args.out, {"answer-units.jsonl": units, "unit-dispositions.jsonl": dispositions, "summary.json": summary},
                schema="all33-answer-unit-manifest-v1", inputs=[args.registry / "manifest.json", Path(__file__)], passed=True)
    print(json.dumps({k: v for k, v in summary.items() if k != "by_instrument"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
