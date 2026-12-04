from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CAP = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1")


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def pdf_text(p: Path) -> tuple[int, str, int]:
    reader = PdfReader(str(p))
    pages = [page.extract_text() or "" for page in reader.pages]
    return len(reader.pages), "\n".join(pages), sum(bool(text.strip()) for text in pages)


def docx_text(p: Path) -> str:
    with zipfile.ZipFile(p) as zf:
        root = ElementTree.fromstring(zf.read("word/document.xml"))
    return " ".join(node.text or "" for node in root.iter() if node.tag.endswith("}t"))


def norm(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def main() -> None:
    specs = [
        {
            "instrument_id": "ND-105-2025",
            "role": "external_relation_source",
            "official_record": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-105-2025-nd-cp-44912/56377.htm",
            "files": [
                CAP / "amendment-harness-v1/gap-official-sources-v3/ND-105-2025/official.pdf",
                CAP / "amendment-harness-v1/acceptance-official-sources-v1/ND-105-2025-PART2/official.pdf",
            ],
            "symbol": "105/2025/N\u0110-CP",
            "identity_evidence": "previous official capture; symbol check against extracted PDF text",
        },
        {
            "instrument_id": "ND-135-2021",
            "role": "external_relation_target",
            "official_record": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-135-2021-nd-cp-36493.htm",
            "files": [CAP / "amendment-harness-v1/acceptance-official-sources-v1/ND-135-2021/official.pdf"],
            "symbol": "135/2021/N\u0110-CP",
            "identity_evidence": "captured official page/PDF binding; symbol and relevant article headings checked",
            "article_headings_to_check": ["\u0110i\u1ec1u 9", "\u0110i\u1ec1u 12", "\u0110i\u1ec1u 15", "\u0110i\u1ec1u 18"],
        },
        {
            "instrument_id": "ND-144-2025",
            "role": "external_relation_target",
            "official_record": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-144-2025-nd-cp-45101.htm",
            "files": [
                HERE / "external-official-captures/ND-144-2025/source-record.html",
                HERE / "external-official-captures/ND-144-2025/ND-144-2025-part1.pdf",
                HERE / "external-official-captures/ND-144-2025/ND-144-2025-part2.pdf",
            ],
            "symbol": "144/2025/N\u0110-CP",
            "identity_evidence": "captured official record and both attached PDFs; symbol and target article headings checked",
            "article_headings_to_check": ["\u0110i\u1ec1u 31", "\u0110i\u1ec1u 46"],
        },
        {
            "instrument_id": "ND-220-2026",
            "role": "external_relation_source",
            "official_record": "official C\u00f4ng b\u00e1o metadata and PDF binding in existing report artifact",
            "files": [CAP / "amendment-harness-v1/pdf-viewer-sources-v1/ND-220-2026/official.pdf"],
            "symbol": "220/2026/N\u0110-CP",
            "identity_evidence": "prior binding says identity/articles checked; snapshot explicitly for viewing only and not admitted",
        },
        {
            "instrument_id": "ND-319-2026",
            "role": "external_relation_source",
            "official_record": "official C\u00f4ng b\u00e1o listing; linked DOCX captured in existing report artifact",
            "files": [CAP / "amendment-harness-v1/gap-official-sources-v3/ND-319-2026/official.docx"],
            "symbol": "319/2026/N\u0110-CP",
            "identity_evidence": "symbol checked in captured official DOCX; no PDF image review in this addendum",
        },
        {
            "instrument_id": "TT-108-2026-BCA",
            "role": "external_relation_source",
            "official_record": "https://congbao.chinhphu.vn/van-ban/thong-tu-so-108-2026-tt-bca-470055/67051.htm",
            "files": [CAP / "bca/TT-108-2026-BCA/official-pdf-response-system-tls.bin"],
            "capture_metadata": CAP / "bca/TT-108-2026-BCA/official-pdf-capture-system-tls.json",
            "symbol": "108/2026/TT-BCA",
            "identity_evidence": "official page capture plus HTTP 200 PDF snapshot, PDF magic, page count and symbol checked",
        },
        {
            "instrument_id": "TT-117-2026-BTC",
            "role": "external_relation_source",
            "official_record": "official-source HTML and PDF capture in existing BXD relation ledger",
            "files": [
                CAP / "bxd/relation-ledger-v1/TT-117-2026-BTC.0.pdf",
                CAP / "bxd/relation-ledger-v1/TT-117-2026-BTC.official.html",
            ],
            "symbol": "117/2026/TT-BTC",
            "identity_evidence": "official-source HTML/PDF files hash-pinned; identity recheck recorded separately from legal edge closure",
        },
    ]

    records = []
    for spec in specs:
        source_strings = []
        file_rows = []
        for path in spec["files"]:
            if not path.is_absolute():
                path = ROOT / path
            if not path.is_file():
                file_rows.append({"path": str(path.relative_to(ROOT)), "exists": False})
                continue
            raw = path.read_bytes()
            file_row = {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "exists": True,
                        "sha256": digest(path), "size_bytes": len(raw)}
            if path.suffix.lower() == ".pdf" or path.name.lower().endswith(".bin"):
                pages, text, text_pages = pdf_text(path)
                file_row["format_check"] = "pdf" if raw.startswith(b"%PDF-") else "not_pdf"
                file_row["page_count"] = pages
                file_row["extractable_text_page_count"] = text_pages
                source_strings.append(text)
            elif path.suffix.lower() == ".docx":
                text = docx_text(path)
                file_row["format_check"] = "docx_zip"
                source_strings.append(text)
            elif path.suffix.lower() == ".html":
                text = path.read_text(encoding="utf-8", errors="replace")
                file_row["format_check"] = "html_capture"
                source_strings.append(text)
            else:
                file_row["format_check"] = "html_or_metadata_capture"
                source_strings.append(path.read_text(encoding="utf-8", errors="replace"))
            file_rows.append(file_row)
        combined = "\n".join(source_strings)
        article_checks = {a: norm(a) in norm(combined) for a in spec.get("article_headings_to_check", [])}
        symbol_present = norm(spec["symbol"]) in norm(combined)
        all_present = all(x.get("exists") for x in file_rows)
        records.append({
            "instrument_id": spec["instrument_id"], "role": spec["role"],
            "official_record": spec["official_record"], "files": file_rows,
            "source_files_present": all_present, "symbol": spec["symbol"],
            "symbol_present_in_captured_source": symbol_present,
            "requested_article_heading_checks": article_checks,
            "identity_evidence_note": spec["identity_evidence"],
            "relation_edge_closure": "NOT_VERIFIED",
            "corpus_admission": False,
            "split_or_train_admission": False,
            "current_legal_validity_certified": False,
        })

    summary = {
        "schema": "unified37-external-relation-source-addendum-v1",
        "as_of": "2026-11-02",
        "documents": len(records),
        "all_external_source_files_present": all(x["source_files_present"] for x in records),
        "all_document_symbols_found": all(x["symbol_present_in_captured_source"] for x in records),
        "article_anchor_checks": {x["instrument_id"]: x["requested_article_heading_checks"] for x in records if x["requested_article_heading_checks"]},
        "relation_closure_complete": False,
        "new_split_issued": False,
        "train_admitted": 0,
        "scope": "External official source availability and identity/anchor probes only; not a relation-closure, legal-currentness, corpus-promotion, or question-admission decision.",
    }
    out = HERE / "external-source-evidence.json"
    report = HERE / "external-source-evidence.md"
    out.write_text(json.dumps({"summary": summary, "documents": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    lines = [
        "# External relation-source evidence addendum v1", "",
        "This addendum checks only official-source artifact availability, hashes, symbols, and selected target article headings. It does not complete relation closure, promote documents into the 37-file corpus, certify current legal validity, or issue a split.", "",
        f"- Documents checked: {len(records)} / 7 missing endpoints.",
        f"- Required captured files present: {summary['all_external_source_files_present']}.",
        f"- Document symbols found in captured source bytes: {summary['all_document_symbols_found']}.",
        "- ND135 target article headings 9/12/15/18 checked; ND144 target article headings 31/46 checked. These are locator-presence probes only, not exact target payload or Gold/split clearance.",
        "- Every document remains outside corpus admission and TRAIN; all relation edges remain subject to their separate closure gates.", "",
        "Use `external-source-evidence.json` and its manifest for exact paths and SHA-256 values.", "",
    ]
    report.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    input_paths = sorted({f["path"] for row in records for f in row["files"] if f.get("exists")})
    inputs = {rel: digest(ROOT / rel) for rel in input_paths}
    manifest = {
        "schema": "unified37-external-relation-source-addendum-manifest-v1",
        "inputs": inputs,
        "outputs": {"external-source-evidence.json": digest(out), "external-source-evidence.md": digest(report)},
        "builder": {"path": str(Path(__file__).relative_to(ROOT)).replace("\\", "/"), "sha256": digest(Path(__file__))},
        "relation_closure_complete": False, "new_split_issued": False, "train_admitted": 0,
    }
    (HERE / "external-source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"documents": len(records), "files_present": summary["all_external_source_files_present"],
                      "symbols_found": summary["all_document_symbols_found"], "gate": "EVIDENCE_ONLY_NO_CLOSURE_OR_ADMISSION"}, ensure_ascii=True))


if __name__ == "__main__":
    main()
