"""Deterministic date-source facts for answer context, without authority admission."""
from datetime import date
import re

from traffic_rag.runtime.validity_provenance_links import resolve_date_provenance


_DAY = re.compile(r"(?<!\d)(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})(?!\d)")


def _iso(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("as_of requires YYYY-MM-DD")
    return date.fromisoformat(value).isoformat()


def build_temporal_context(query: str, as_of: str, chunks: list, corpus: dict) -> dict:
    """Expose source-bound general start dates and explicit uncertainties.

    The caller supplies as_of; this function never reads the system clock.
    Explicit ISO or day/month/year dates override that supplied reference day.
    Ordinary queries retain their normal answer flow even if dates are unknown.
    A general start date says nothing about later amendments, repeal, or whether
    a specific clause falls within an exception. No active assertion is emitted.
    """
    reference = _iso(as_of)
    if not isinstance(query, str):
        raise ValueError("query must be text")
    result = {
        "queried_date": reference, "date_origin": "supplied_as_of",
        "entries": [], "issues": [], "current_applicability": "unknown",
        "should_refuse": False,
        "instruction": "General source start dates only; verify precise provision, exceptions and later changes before concluding applicability.",
    }
    days = set()
    for token in _DAY.findall(query):
        try:
            if "/" in token:
                d, m, y = map(int, token.split("/"))
                days.add(date(y, m, d).isoformat())
            else:
                days.add(_iso(token))
        except ValueError:
            result["queried_date"] = None
            result["issues"].append({"reason": "invalid_query_date"})
            return result
    if len(days) > 1:
        result["queried_date"] = None
        result["issues"].append({"reason": "multiple_query_dates"})
        return result
    if days:
        result["queried_date"] = days.pop()
        result["date_origin"] = "explicit_query_date"
    seen = set()
    for seed in chunks:
        if not isinstance(seed, dict):
            result["issues"].append({"reason": "invalid_seed_record"})
            continue
        sid = seed.get("chunk_id")
        if not isinstance(sid, str):
            result["issues"].append({"reason": "invalid_seed_id"})
            continue
        if sid in seen:
            continue
        seen.add(sid)
        if not isinstance(seed.get("validity"), dict):
            result["issues"].append({"seed_id": sid, "reason": "missing_validity_metadata"})
            continue
        try:
            links = resolve_date_provenance(seed, corpus)
        except ValueError as exc:
            result["issues"].append({"seed_id": sid, "reason": str(exc)})
            continue
        # resolve_date_provenance requires every declared witness to agree.
        begins = links[0]["date"]
        before = result["queried_date"] < begins
        sources = []
        exception = False
        for link in links:
            source = corpus[link["source_id"]]
            exception |= link["exception_text_flagged"]
            sources.append({
                **link, "title": source.get("title"),
                "official_symbol": source.get("official_symbol"),
                "doc_id": source.get("doc_id"), "full_text": source["text"],
                "heading_chain": list(source.get("heading_chain", [])),
                "source_pdf": source.get("source_pdf"),
                "page_start": source.get("page_start"), "page_end": source.get("page_end"),
                "page_basis": "physical_pdf_page_from_corpus",
            })
        result["entries"].append({
            "seed_id": sid, "begins_on": begins,
            "queried_before_start": before,
            "date_relation": "not_yet_started" if before else "started_by_querydate_date_only",
            "exception_text_flagged": exception, "exception_scope": "unknown",
            "relation_scope": "unknown", "current_applicability": "unknown",
            "sources": sources,
        })
    return result
