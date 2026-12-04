"""Diagnostic citation identity audit; never rewrites Gold or scoring metrics.

Legal locations use document ID or an explicitly shared official symbol and
the exact ID article path with only the terminal sequence removed.
A shared location does not establish source-body identity or semantic support.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

import yaml

ROOT = Path(__file__).resolve().parents[2]
VERSION = "citation-identity-audit-v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_chunks(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def legal_location(chunk_id: str) -> str | None:
    """Require document + article path + numeric sequence; do not fuzzy match."""
    parts = chunk_id.split("::")
    if len(parts) < 3 or not parts[0] or not re.fullmatch(r"\d+", parts[-1]):
        return None
    if not all(re.fullmatch(r"(?:dieu|khoan|diem|chuong|muc|phu_luc|bang)_[\w.-]+", p) for p in parts[1:-1]):
        return None
    return "::".join(parts[:-1])


def source_metadata(chunk: dict) -> dict:
    fields = ("chunk_id", "doc_id", "official_symbol", "article_path", "content_hash",
              "source_md", "source_pdf", "pdf_path", "pdf_url", "page_start", "page_end", "extract_method")
    result = {key: chunk[key] for key in fields if key in chunk}
    text = chunk.get("text")
    if isinstance(text, str):
        result["body_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        result["body_characters"] = len(text)
    return result


class CitationIndex:
    def __init__(self, chunks: list[dict]):
        self.ids: dict[str, list[dict]] = defaultdict(list)
        self.locations: dict[str, list[dict]] = defaultdict(list)
        self.symbol_locations: dict[tuple[str, str], list[dict]] = defaultdict(list)
        for chunk in chunks:
            self.ids[chunk["chunk_id"]].append(chunk)
            location = legal_location(chunk["chunk_id"])
            if location:
                self.locations[location].append(chunk)
                if chunk.get("official_symbol"):
                    self.symbol_locations[(chunk["official_symbol"], location.split("::", 1)[1])].append(chunk)

    def diagnose(self, citation: str, legacy: CitationIndex | None = None) -> dict:
        exact = self.ids.get(citation, [])
        location = legal_location(citation)
        matches = exact or (self.locations.get(location, []) if location else [])
        old = legacy.ids.get(citation, []) if legacy else []
        match_basis = "exact_id" if exact else "document_id_and_legal_path"
        if not matches and location and len(old) == 1 and old[0].get("official_symbol"):
            matches = self.symbol_locations.get((old[0]["official_symbol"], location.split("::", 1)[1]), [])
            match_basis = "retrieved_legacy_official_symbol_and_legal_path"
        if len(exact) == 1:
            status = "exact_id"
        elif len(matches) > 1:
            status = "ambiguous"
        elif matches:
            status = "unique_legal_location_match"
        else:
            status = "absent"
        body_comparison = {"status": "legacy_body_unavailable"}
        if len(old) > 1:
            body_comparison = {"status": "ambiguous_legacy_id"}
        elif len(old) == 1 and isinstance(old[0].get("text"), str):
            body_comparison = {
                "status": "compared_retrieved_legacy_body" if matches else "legacy_body_retrieved_no_candidate",
                "legacy_source": source_metadata(old[0]),
                "candidates": [{"chunk_id": m["chunk_id"],
                                "exact_text_equal": old[0]["text"] == m.get("text")
                                if isinstance(m.get("text"), str) else None} for m in matches],
            }
        return {"citation_id": citation, "status": status, "legal_location": location,
                "match_basis": match_basis if matches else None,
                "candidate_count": len(matches), "candidates": [source_metadata(m) for m in matches],
                "body_comparison": body_comparison, "semantic_support": "not_assessed"}


def audit(corpus: Path, gold_paths: list[Path], report_paths: list[Path], legacy_corpus: Path | None = None) -> dict:
    index = CitationIndex(load_chunks(corpus))
    legacy = CitationIndex(load_chunks(legacy_corpus)) if legacy_corpus else None
    cases = {}
    for path in gold_paths:
        for case in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("cases", []):
            if case["id"] in cases:
                raise ValueError(f"duplicate Gold case: {case['id']}")
            cases[case["id"]] = case
    replay = defaultdict(list)
    for path in report_paths:
        for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
            case_id = row["id"].split(":")[0]
            replay[case_id].append({"report": str(path), "row_id": row["id"],
                "original_legacy_gold_metrics": {phase: row[phase].get("legacy_gold_metrics") for phase in ("before", "after")},
                "draft_citations": {phase: row[phase]["draft"].get("citations", []) for phase in ("before", "after")}})
    rows = []
    for case_id, runs in replay.items():
        if case_id not in cases:
            raise ValueError(f"missing Gold case: {case_id}")
        case = cases[case_id]
        references = defaultdict(list)
        for field in ("expected_citations", "relevant_chunk_ids"):
            for citation in case.get(field, []):
                references[citation].append(field)
        for n, fact in enumerate(case.get("required_facts", [])):
            if isinstance(fact, dict):
                for citation in fact.get("supported_by", []):
                    references[citation].append(f"required_facts[{n}].supported_by")
        diagnostics = []
        for citation, fields in references.items():
            item = index.diagnose(citation, legacy)
            item["gold_fields"] = fields
            item["candidate_cited_by_runs"] = [{"row_id": r["row_id"], "phase": phase,
                "candidate_ids": [m["chunk_id"] for m in item["candidates"] if m["chunk_id"] in r["draft_citations"][phase]]}
                for r in runs for phase in ("before", "after")]
            diagnostics.append(item)
        rows.append({"case_id": case_id, "question": case["question"],
                     "gold_source_provenance": case.get("source_provenance"),
                     "citation_diagnostics": diagnostics, "replay_runs": runs})
    paths = [corpus, *gold_paths, *report_paths, *([legacy_corpus] if legacy_corpus else [])]
    return {"version": VERSION, "diagnostic_only": True, "gold_modified": False, "metrics_recomputed": False,
            "semantic_support_assessed": False,
            "limitations": ["Matching legal locations does not establish semantic support or justify Gold changes.",
                            "Legacy body provenance is the supplied local corpus; authoring snapshot identity is not established.",
                            "Page and PDF metadata are copied from chunks and not independently verified."],
            "inputs": [{"path": str(p), "sha256": sha256(p)} for p in paths],
            "summary": {"case_count": len(rows), "replay_run_count": sum(len(r["replay_runs"]) for r in rows),
                        "citation_occurrence_status_counts": dict(Counter(d["status"] for r in rows for d in r["citation_diagnostics"]))},
            "rows": rows}


def render_markdown(result: dict) -> str:
    lines = ["# Citation identity diagnostic v1", "", json.dumps(result["summary"], ensure_ascii=False), "",
             "Gold and original replay metrics are preserved. Legal-location matches are diagnostic only; semantic support is not assessed.", "",
             "| Case | Gold citation | Identity status | Pinned candidate IDs | Body comparison |", "|---|---|---|---|---|"]
    for row in result["rows"]:
        for item in row["citation_diagnostics"]:
            bodies = item["body_comparison"]
            comparison = bodies["status"]
            if "candidates" in bodies:
                comparison += ": " + ", ".join(f"{c['chunk_id']} exact_text_equal={c['exact_text_equal']}" for c in bodies["candidates"])
            lines.append(f"| {row['case_id']} | {item['citation_id']} | {item['status']} | {', '.join(c['chunk_id'] for c in item['candidates']) or 'none'} | {comparison} |")
    lines.extend(["", *result["limitations"], "", "Input hashes, original metrics, source pages, and per-run candidate citation presence are in audit.json.", ""])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--gold", type=Path, action="append", required=True)
    parser.add_argument("--report", type=Path, action="append", required=True)
    parser.add_argument("--legacy-corpus", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.corpus, args.gold, args.report, args.legacy_corpus)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.output / "audit.md").write_text(render_markdown(result), encoding="utf-8")
    print(json.dumps(result["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
