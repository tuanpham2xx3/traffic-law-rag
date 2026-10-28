"""Read-only PDF/source preflight for a downloaded road-law expansion edition."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from pypdf import PdfReader

from tools.data.discover_road_law_sources import normalized_identity, sha256_file


SYMBOL_RE = re.compile(r"(?<!\d)(\d{1,3}\s*/\s*\d{4}\s*/\s*[A-ZĐА-Я0-9][A-ZĐА-Я0-9.\-]{1,24})", re.I)


def extract_symbol_witnesses(text: str, page: int) -> list[dict]:
    witnesses = []
    for match in SYMBOL_RE.finditer(text):
        raw = re.sub(r"\s+", "", match.group(1))
        start, end = max(0, match.start() - 90), min(len(text), match.end() + 120)
        witnesses.append({
            "raw_symbol": raw,
            "normalized_symbol": normalized_identity(raw),
            "page": page,
            "context": re.sub(r"\s+", " ", text[start:end]).strip(),
        })
    return witnesses


def load_corpus_identity(corpus: Path, split_decisions: Path) -> tuple[dict[str, set[str]], set[str]]:
    rows = [json.loads(line) for line in corpus.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_chunk = {row["chunk_id"]: row for row in rows}
    splits = json.loads(split_decisions.read_text(encoding="utf-8"))
    symbol_splits: dict[str, set[str]] = defaultdict(set)
    doc_ids = set()
    for decision in splits:
        chunk = by_chunk.get(decision.get("chunk_id"))
        if not chunk:
            continue
        symbol = chunk.get("official_symbol")
        if symbol:
            symbol_splits[normalized_identity(symbol)].add(decision["split"])
        if chunk.get("doc_id"):
            doc_ids.add(chunk["doc_id"])
    return dict(symbol_splits), doc_ids


def audit(ledger_path: Path, corpus: Path, split_decisions: Path, output: Path) -> dict:
    if output.exists():
        raise FileExistsError(f"create-only output already exists: {output}")
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    if ledger.get("gate") != "PASS_DISCOVERY_DOWNLOADED" or ledger.get("train_admitted") != 0:
        raise ValueError("discovery ledger is not eligible for audit")
    symbol_splits, corpus_doc_ids = load_corpus_identity(corpus, split_decisions)
    output.mkdir(parents=True)
    pdf_rows, relation_witnesses = [], []
    new_symbol_set = {normalized_identity(source["official_symbol"]) for source in ledger["sources"]}
    lineage_ids = {source["lineage_id"] for source in ledger["sources"]}
    for source in ledger["sources"]:
        source_symbol = normalized_identity(source["official_symbol"])
        for attachment in source["attachments"]:
            path = ledger_path.parent / attachment["relative_path"]
            if not path.is_file() or sha256_file(path) != attachment["sha256"]:
                raise ValueError(f"downloaded PDF identity mismatch: {attachment['relative_path']}")
            reader = PdfReader(path)
            page_stats, witnesses = [], []
            for page_no, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""
                page_stats.append({"page": page_no, "text_chars": len(text), "has_text": bool(text.strip())})
                witnesses.extend(extract_symbol_witnesses(text, page_no))
            dedup = {}
            for witness in witnesses:
                key = (witness["normalized_symbol"], witness["page"], witness["context"])
                dedup[key] = witness
            witnesses = list(dedup.values())
            for witness in witnesses:
                target = witness["normalized_symbol"]
                if target == source_symbol:
                    relation = "self_identity"
                elif target in new_symbol_set:
                    relation = "new_edition_reference_candidate"
                elif target in symbol_splits:
                    relation = "existing_corpus_reference_candidate"
                else:
                    relation = "external_reference_candidate"
                row = {
                    "source_id": source["source_id"],
                    "source_symbol": source["official_symbol"],
                    **witness,
                    "relation_class": relation,
                    "target_existing_splits": sorted(symbol_splits.get(target, [])),
                    "relation_semantics": "UNREVIEWED",
                }
                relation_witnesses.append(row)
            total_chars = sum(p["text_chars"] for p in page_stats)
            text_pages = sum(p["has_text"] for p in page_stats)
            name = path.name.casefold()
            role = "appendix_unreviewed" if re.search(r"(?:^|[-_])(pl|kem)(?:[-_.]|$)", name) else "main_instrument_unreviewed"
            pdf_rows.append({
                "source_id": source["source_id"],
                "official_symbol": source["official_symbol"],
                "lineage_id": source["lineage_id"],
                "lineage_role": source["lineage_role"],
                "relative_path": attachment["relative_path"],
                "sha256": attachment["sha256"],
                "byte_count": attachment["byte_count"],
                "exact_existing_pdf_paths": attachment["exact_existing_pdf_paths"],
                "physical_role": role,
                "page_count": len(reader.pages),
                "text_page_count": text_pages,
                "text_character_count": total_chars,
                "mean_text_chars_per_page": round(total_chars / max(1, len(reader.pages)), 2),
                "extraction_disposition": "TEXT_EXTRACTABLE" if text_pages == len(reader.pages) and total_chars >= 100 * len(reader.pages) else "OCR_OR_PAGE_REVIEW_REQUIRED",
                "source_symbol_already_in_candidate_corpus": source_symbol in symbol_splits,
            })
    gold_refs = [row for row in relation_witnesses if "gold_blocked" in row["target_existing_splits"]]
    exact_corpus_identity_overlap = [row for row in pdf_rows if row["source_symbol_already_in_candidate_corpus"]]
    summary = {
        "instrument_count": len(ledger["sources"]),
        "physical_pdf_count": len(pdf_rows),
        "lineage_count": len(lineage_ids),
        "page_count": sum(r["page_count"] for r in pdf_rows),
        "text_extractable_pdf_count": sum(r["extraction_disposition"] == "TEXT_EXTRACTABLE" for r in pdf_rows),
        "ocr_or_page_review_pdf_count": sum(r["extraction_disposition"] != "TEXT_EXTRACTABLE" for r in pdf_rows),
        "exact_raw_pdf_matches": sum(bool(r["exact_existing_pdf_paths"]) for r in pdf_rows),
        "candidate_corpus_identity_overlap": len(exact_corpus_identity_overlap),
        "reference_witness_count": len(relation_witnesses),
        "gold_reference_witness_count": len(gold_refs),
        "train_admitted": 0,
    }
    gate = "PASS_S2_PREFLIGHT_REQUIRES_RELATION_REVIEW"
    errors = []
    if len(lineage_ids) < 3 or exact_corpus_identity_overlap:
        gate = "STOP_NOT_MET_INDEPENDENT_SOURCE_BREADTH"
        if len(lineage_ids) < 3:
            errors.append("fewer_than_three_new_lineages")
        if exact_corpus_identity_overlap:
            errors.append("source_identity_already_in_candidate_corpus")
    (output / "pdf-audit.json").write_text(json.dumps(pdf_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (output / "relation-witnesses.json").write_text(json.dumps(relation_witnesses, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    result = {
        "gate": gate,
        "errors": errors,
        "metrics": summary,
        "limitations": [
            "A legal-basis citation does not by itself prove duplicate facts or amendment linkage.",
            "Relation semantics and article-level split remain unreviewed.",
            "PyPDF text presence does not certify OCR correctness or clean tables/appendices.",
        ],
        "train_admitted": 0,
    }
    (output / "gate.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    manifest = {
        "schema": "road-law-source-preflight-v1",
        "inputs": {
            str(ledger_path): sha256_file(ledger_path),
            str(corpus): sha256_file(corpus),
            str(split_decisions): sha256_file(split_decisions),
        },
        "outputs": {name: sha256_file(output / name) for name in ("pdf-audit.json", "relation-witnesses.json", "gate.json")},
        "gate": gate,
        "train_admitted": 0,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--split-decisions", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    result = audit(args.ledger, args.corpus, args.split_decisions, args.output)
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
