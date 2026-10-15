"""Small zero-dependency BM25 baseline for chunk retrieval."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any


BM25_TEXT_MODES = {"text_only", "enriched_text_lite", "enriched_text_full"}
BM25_QUERY_STRATEGIES = {"base", "normalized", "normalized_rerank"}


TOKEN_RE = re.compile(r"[\wđĐ]+(?:-[\wđĐ]+)*", re.UNICODE)

DOC_HINTS = [
    ("ND-168-2024", ["nghi dinh 168", "nd 168", "168/2024"]),
    ("ND-165-2024", ["nghi dinh 165", "nd 165", "165/2024"]),
    ("ND-238-2026", ["nghi dinh 238", "nd 238", "238/2026"]),
    ("ND-241-2026", ["nghi dinh 241", "nd 241", "241/2026"]),
    ("TT-47-2024-BGTVT", ["thong tu 47", "tt 47", "47/2024"]),
    ("TT-65-2024-BCA", ["thong tu 65", "tt 65", "65/2024"]),
    ("TT-79-2024-BCA", ["thong tu 79", "tt 79", "79/2024"]),
    ("TT-105-2026-BCA", ["thong tu 105", "tt 105", "105/2026"]),
    ("LAW-TTATGTDB-2024", ["luat trat tu an toan giao thong duong bo", "luat ttatgtdb", "36/2024"]),
    ("LAW-DUONGBO-2024", ["luat duong bo", "35/2024"]),
]

QUERY_EXPANSIONS = [
    ("gplx", "giay phep lai xe"),
    ("phuc hoi diem", "kiem tra kien thuc phap luat phuc hoi diem giay phep lai xe"),
    ("tru het diem", "bi tru het diem giay phep lai xe"),
    ("dang ky xe", "cap chung nhan dang ky xe bien so xe chu xe"),
    ("bien so", "bien so xe dinh danh"),
    ("thu hoi", "thu hoi chung nhan dang ky xe bien so xe"),
    ("kiem dinh khi thai", "dang kiem khi thai xe mo to xe gan may"),
    ("khi thai", "kiem dinh khi thai xe mo to xe gan may"),
    ("muc phat", "phat tien xu phat vi pham hanh chinh"),
    ("nong do con", "miligam 100 mililit mau lit khi tho"),
    ("qua toc do", "chay qua toc do quy dinh"),
    ("bao tri", "kiem tra bao duong sua chua dinh ky sua chua dot xuat"),
    ("hieu luc", "effective_date validity co hieu luc thi hanh"),
    ("co hieu luc", "effective_date validity"),
    ("ap dung tu", "effective_date validity"),
    ("bai bo", "bai bo thay the het hieu luc repeal"),
    ("thay the", "thay the bai bo hieu luc replace"),
]

LEGAL_CITATION_TERMS = (
    "nghi dinh",
    "nd ",
    "nd-",
    "thong tu",
    "tt ",
    "tt-",
    "luat",
    "dieu",
    "khoan",
    "diem",
)


def strip_vietnamese_accents(text: str) -> str:
    """Fold Vietnamese accents without adding an external dependency."""
    text = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def _alias_text(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", strip_vietnamese_accents(text)).split())


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in TOKEN_RE.finditer(text):
        raw = match.group(0).lower()
        folded = strip_vietnamese_accents(raw)
        tokens.append(raw)
        if folded != raw:
            tokens.append(folded)
    return tokens


def query_hints(query: str) -> dict[str, Any]:
    return json.loads(_query_hints_cached(query))


@lru_cache(maxsize=4096)
def _query_hints_cached(query: str) -> str:
    folded = strip_vietnamese_accents(query)
    alias_folded = _alias_text(query)
    doc_id = None
    for candidate, aliases in DOC_HINTS:
        if any(alias in folded or alias in alias_folded for alias in aliases):
            doc_id = candidate
            break
    article = _group(r"\b(?:dieu)\s+(\d+)\b", folded)
    clause = _group(r"\b(?:khoan)\s+(\d+)\b", folded)
    point = _group(r"\b(?:diem)\s+(dd|[a-z])\b", folded)
    ambiguous_point = bool(point == "dd")
    hints = {
        "doc_id": doc_id,
        "article": article,
        "clause": clause,
        "point": "d" if point == "dd" else point,
        "ambiguous_point": ambiguous_point,
        "validity_query": any(term in folded for term in ["hieu luc", "ap dung tu", "bai bo", "thay the", "het hieu luc"]),
    }
    return json.dumps(hints, ensure_ascii=False, sort_keys=True)


def resolve_explicit_symbol(query: str, documents: list[dict[str, Any]]) -> dict[str, Any]:
    """Resolve numbered references from corpus identity metadata, never chunk text."""
    folded = strip_vietnamese_accents(query)
    references = list(re.finditer(r"(?<!\d)(\d{1,4})\s*/\s*(\d{4})(?:\s*/\s*((?:tt|nd|qh\d+)(?:-[a-z0-9]+)?))?\b", folded))
    if not references:
        return {"detected": False}
    matches: set[str] = set()
    unresolved: list[str] = []
    detected = False
    for reference in references:
        number, year, suffix = reference.groups()
        prefix = folded[max(0, reference.start() - 20):reference.start()]
        kind = "tt" if "thong tu" in prefix else "nd" if "nghi dinh" in prefix else None
        if suffix is None and kind is None:
            continue
        detected = True
        reference_matches: set[str] = set()
        for doc in documents:
            symbol = strip_vietnamese_accents(str(doc.get("official_symbol") or ""))
            doc_id = str(doc.get("doc_id") or "")
            if not symbol:
                parts = doc_id.lower().split("-")
                if len(parts) >= 3 and parts[0] in {"tt", "nd"}:
                    issuer = parts[3:]
                    if issuer and issuer[0] == parts[0]:
                        issuer = issuer[1:]
                    symbol = f"{parts[1]}/{parts[2]}/{parts[0]}-" + ("-".join(issuer) if issuer else "cp")
            match = re.fullmatch(r"(\d+)/(\d{4})/([a-z0-9-]+)", symbol)
            if not match or (int(match[1]), match[2]) != (int(number), year):
                continue
            if suffix and match[3] != suffix:
                continue
            if kind and not match[3].startswith(kind + "-"):
                continue
            reference_matches.add(doc_id)
        canonical_matches = {re.sub(r"(?:-P\d+|__phan\d+)$", "", value, flags=re.IGNORECASE) for value in reference_matches}
        if not reference_matches:
            unresolved.append(reference.group(0))
            continue
        if len(canonical_matches) != 1:
            return {"detected": True, "doc_id": None, "reason": "ambiguous_explicit_symbol"}
        matches.update(reference_matches)
    if not detected:
        return {"detected": False}
    canonical_matches = {re.sub(r"(?:-P\d+|__phan\d+)$", "", value, flags=re.IGNORECASE) for value in matches}
    resolved_id = next(iter(matches)) if len(matches) == 1 else next(iter(canonical_matches)) if len(canonical_matches) == 1 else None
    if resolved_id is None and not matches:
        return {"detected": True, "doc_id": None, "unresolved_symbols": unresolved, "reason": "unknown_explicit_symbol"}
    relation_query = any(term in folded for term in (
        "thay the", "bai bo", "sua doi", "bo sung", "duoc xu ly the nao",
    ))
    if unresolved and not relation_query:
        return {"detected": True, "doc_id": None, "unresolved_symbols": unresolved, "reason": "unknown_explicit_symbol"}
    return {"detected": True, "doc_id": resolved_id,
            "doc_ids": sorted(matches),
            "unresolved_symbols": unresolved,
            "reason": (
                "resolved_with_unknown_related_symbols"
                if resolved_id and unresolved
                else "resolved_explicit_symbol"
                if len(canonical_matches) == 1
                else "multiple_explicit_symbols"
            )}


def parse_legal_location(query: str, *, documents: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Parse a conservative legal citation lock from a query.

    This intentionally returns telemetry instead of raising so runtime callers can
    fail closed and record why a location lock was not applied.
    """
    folded = strip_vietnamese_accents(query)
    hints = query_hints(query)
    symbol = resolve_explicit_symbol(query, documents) if documents is not None else {"detected": False}
    if symbol.get("detected"):
        hints["doc_id"] = symbol.get("doc_id")
    validity_query = bool(hints.get("validity_query"))
    parsed_location = {
        "doc_id": hints.get("doc_id"),
        "article": hints.get("article"),
        "clause": hints.get("clause"),
        "point": hints.get("point"),
    }
    if len(symbol.get("doc_ids", [])) > 1:
        parsed_location["doc_ids"] = symbol["doc_ids"]
    if symbol.get("detected") and not symbol.get("doc_id"):
        return {"detected": True, "lockable": False, "ambiguous": True, "level": 0,
                "confidence": "none", "parsed_location": parsed_location,
                "validity_query": validity_query, "reason": symbol["reason"]}
    if hints.get("ambiguous_point"):
        return {
            "detected": True,
            "lockable": False,
            "ambiguous": True,
            "level": 0,
            "confidence": "none",
            "parsed_location": parsed_location,
            "validity_query": validity_query,
            "reason": "ambiguous_point_dd",
        }
    detected = any(term in folded for term in LEGAL_CITATION_TERMS) or bool(
        parsed_location["doc_id"] or parsed_location["article"] or parsed_location["clause"] or parsed_location["point"]
    )
    has_specific_location = bool(parsed_location["article"] or parsed_location["clause"] or parsed_location["point"])
    if not detected:
        return {
            "detected": False,
            "lockable": False,
            "ambiguous": False,
            "level": 0,
            "confidence": "none",
            "parsed_location": parsed_location,
            "validity_query": validity_query,
            "reason": "no_legal_citation_signal",
        }
    if has_specific_location and not parsed_location["doc_id"]:
        return {
            "detected": True,
            "lockable": False,
            "ambiguous": True,
            "level": 0,
            "confidence": "none",
            "parsed_location": parsed_location,
            "validity_query": validity_query,
            "reason": "missing_doc_id_for_specific_citation",
        }
    if (parsed_location["clause"] or parsed_location["point"]) and not parsed_location["article"]:
        return {
            "detected": True,
            "lockable": False,
            "ambiguous": True,
            "level": 0,
            "confidence": "none",
            "parsed_location": parsed_location,
            "validity_query": validity_query,
            "reason": "missing_article_for_specific_citation",
        }
    if parsed_location["point"] and not parsed_location["clause"]:
        return {
            "detected": True,
            "lockable": False,
            "ambiguous": True,
            "level": 0,
            "confidence": "none",
            "parsed_location": parsed_location,
            "validity_query": validity_query,
            "reason": "missing_clause_for_point_citation",
        }
    level = 0
    if parsed_location["doc_id"]:
        level = 1
    if parsed_location["doc_id"] and parsed_location["article"]:
        level = 2
    if parsed_location["doc_id"] and parsed_location["article"] and parsed_location["clause"]:
        level = 3
    if parsed_location["doc_id"] and parsed_location["article"] and parsed_location["clause"] and parsed_location["point"]:
        level = 4
    return {
        "detected": True,
        "lockable": level >= 2,
        "ambiguous": False,
        "level": level,
        "confidence": "high" if level >= 2 else "doc_only",
        "parsed_location": parsed_location,
        "validity_query": validity_query,
        "reason": "lockable" if level >= 2 else "doc_only_no_lock",
    }


def normalize_query(query: str) -> dict[str, Any]:
    return json.loads(_normalize_query_cached(query))


@lru_cache(maxsize=4096)
def _normalize_query_cached(query: str) -> str:
    folded = strip_vietnamese_accents(query)
    alias_folded = _alias_text(query)
    additions: list[str] = []
    for doc_id, aliases in DOC_HINTS:
        if any(alias in folded or alias in alias_folded for alias in aliases):
            additions.append(doc_id)
    for trigger, expansion in QUERY_EXPANSIONS:
        if trigger in folded:
            additions.append(expansion)
    normalized = " ".join([query, folded, *additions]).strip()
    return json.dumps({"query": normalized, "applied": additions}, ensure_ascii=False, sort_keys=True)


def _group(pattern: str, value: str) -> str | None:
    match = re.search(pattern, value)
    return match.group(1) if match else None


def _article_number(value: Any) -> str | None:
    match = re.search(r"\d+", str(value or ""))
    return match.group(0) if match else None


def _date_value(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _point_value(value: Any) -> str | None:
    if value is None:
        return None
    point = str(value).lower().replace("đ", "d")
    return "d" if point == "dd" else point


def _matches_location(
    doc: dict[str, Any],
    *,
    doc_id: str | None = None,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
) -> bool:
    if doc_id and doc.get("doc_id") != doc_id:
        return False
    if article and doc.get("article") != article:
        return False
    if clause and doc.get("clause") != clause:
        return False
    if point and doc.get("point") != point:
        return False
    return True


def _heading_text(chunk: dict[str, Any]) -> str:
    return " ".join(str(bit) for bit in chunk.get("heading_chain") or [] if bit)


def _validity_bits(chunk: dict[str, Any]) -> list[str]:
    validity = chunk.get("validity") or {}
    conditional = chunk.get("conditional_validity") or validity.get("conditional_validity") or {}
    bits = [
        chunk.get("effective_date"),
        chunk.get("status_hint"),
        chunk.get("validity_note"),
        validity.get("effective_date"),
        validity.get("status_hint"),
        validity.get("validity_note"),
        "effective_date_verified" if chunk.get("effective_date_verified") else None,
    ]
    for key in ("amends", "amended_by"):
        for rel in validity.get(key) or []:
            if isinstance(rel, dict):
                bits.extend([key, rel.get("doc_id"), rel.get("effective_date"), rel.get("status_hint")])
    if conditional:
        bits.extend(["conditional_validity", conditional.get("condition"), "special_case" if conditional.get("special_case") else None])
        for item in conditional.get("schedule") or []:
            if isinstance(item, dict):
                bits.extend([item.get("applies_to"), item.get("effective_date")])
    return [str(bit) for bit in bits if bit]


def _metadata_bits(chunk: dict[str, Any]) -> list[Any]:
    path = chunk.get("article_path") or {}
    path_bits = [str(v) for v in path.values() if v]
    return [
        chunk.get("doc_id"),
        chunk.get("official_symbol"),
        chunk.get("title"),
        chunk.get("doc_role"),
        " ".join(chunk.get("topics") or []),
        " ".join(chunk.get("heading_chain") or []),
        " ".join(path_bits),
    ]


def searchable_text(chunk: dict[str, Any], *, text_mode: str = "enriched_text_lite") -> str:
    if text_mode not in BM25_TEXT_MODES:
        raise ValueError(f"invalid BM25 text mode: {text_mode}")
    text = str(chunk.get("text") or "")
    if text_mode == "text_only":
        return text
    lite_text = text or str(chunk.get("enriched_text") or "")
    metadata = " ".join(str(v) for v in _metadata_bits(chunk) if v)
    if text_mode == "enriched_text_full":
        return "\n".join([metadata, metadata, str(chunk.get("enriched_text") or lite_text), " ".join(_validity_bits(chunk))])
    # Repeat metadata lightly so short legal/procedural chunks remain findable.
    return "\n".join([metadata, metadata, lite_text])


def _location_key(
    *,
    doc_id: str | None = None,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
) -> str:
    return "\x1f".join(str(part or "") for part in (doc_id, article, clause, point))


def _add_location_index_entry(index: dict[str, list[int]], doc: dict[str, Any], doc_index: int) -> None:
    doc_id = str(doc.get("doc_id") or "")
    article = doc.get("article")
    clause = doc.get("clause")
    point = doc.get("point")
    if not doc_id:
        return
    index[_location_key(doc_id=doc_id)].append(doc_index)
    if article:
        index[_location_key(doc_id=doc_id, article=str(article))].append(doc_index)
    if article and clause:
        index[_location_key(doc_id=doc_id, article=str(article), clause=str(clause))].append(doc_index)
    if article and clause and point:
        index[_location_key(doc_id=doc_id, article=str(article), clause=str(clause), point=str(point))].append(doc_index)


def _location_index_lookup(
    index: dict[str, Any],
    *,
    doc_id: str | None = None,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
) -> list[int] | None:
    if not any((doc_id, article, clause, point)):
        return None
    if not doc_id:
        return None
    location_index = index.get("location_index")
    if not isinstance(location_index, dict):
        return None
    key = _location_key(doc_id=doc_id, article=article, clause=clause, point=point)
    values = location_index.get(key)
    if values is None:
        return []
    doc_count = len(index.get("documents", []))
    doc_indexes = []
    for value in values:
        try:
            doc_index = int(value)
        except (TypeError, ValueError):
            continue
        if 0 <= doc_index < doc_count:
            doc_indexes.append(doc_index)
    return doc_indexes


def location_candidate_indexes(
    index: dict[str, Any],
    *,
    doc_id: str | None = None,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
) -> list[int]:
    docs = index.get("documents", [])
    indexed = _location_index_lookup(index, doc_id=doc_id, article=article, clause=clause, point=point)
    if indexed is not None:
        return indexed
    return [
        i
        for i, doc in enumerate(docs)
        if _matches_location(doc, doc_id=doc_id, article=article, clause=clause, point=point)
    ]


def _posting_candidate_indexes(index: dict[str, Any], q_terms: list[str]) -> list[int] | None:
    postings = index.get("postings")
    if not isinstance(postings, dict) or not q_terms:
        return None
    doc_indexes: set[int] = set()
    doc_count = len(index.get("documents", []))
    for term in set(q_terms):
        for value in postings.get(term, []):
            try:
                doc_index = int(value)
            except (TypeError, ValueError):
                continue
            if 0 <= doc_index < doc_count:
                doc_indexes.add(doc_index)
    return sorted(doc_indexes)


def build_bm25_index(chunks: list[dict[str, Any]], *, text_mode: str = "enriched_text_lite") -> dict[str, Any]:
    if text_mode not in BM25_TEXT_MODES:
        raise ValueError(f"invalid BM25 text mode: {text_mode}")
    docs = []
    location_index: dict[str, list[int]] = defaultdict(list)
    postings: dict[str, list[int]] = defaultdict(list)
    df: dict[str, int] = defaultdict(int)
    term_freqs = []
    lengths = []
    for doc_index, chunk in enumerate(chunks):
        tokens = tokenize(searchable_text(chunk, text_mode=text_mode))
        tf = Counter(tokens)
        term_freqs.append(dict(tf))
        lengths.append(len(tokens))
        for term in tf:
            df[term] += 1
            postings[term].append(doc_index)
        doc = {
            "chunk_id": chunk["chunk_id"],
            "doc_id": chunk["doc_id"],
            "official_symbol": chunk.get("official_symbol"),
            "topics": chunk.get("topics", []),
            "doc_role": chunk.get("doc_role"),
            "article": _article_number((chunk.get("article_path") or {}).get("article")),
            "clause": str((chunk.get("article_path") or {}).get("clause")) if (chunk.get("article_path") or {}).get("clause") is not None else None,
            "point": _point_value((chunk.get("article_path") or {}).get("point")),
            "heading_text": _heading_text(chunk),
            "effective_date": chunk.get("effective_date"),
            "effective_date_verified": chunk.get("effective_date_verified"),
            "status_hint": chunk.get("status_hint") or (chunk.get("validity") or {}).get("status_hint"),
            "length": len(tokens),
        }
        docs.append(doc)
        _add_location_index_entry(location_index, doc, doc_index)
    n_docs = len(docs)
    avgdl = sum(lengths) / n_docs if n_docs else 0.0
    idf = {term: math.log(1 + (n_docs - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}
    return {
        "doc_count": n_docs,
        "avgdl": avgdl,
        "documents": docs,
        "idf": idf,
        "tf": term_freqs,
        "text_mode": text_mode,
        "location_index_version": 1,
        "location_index": {key: values for key, values in location_index.items()},
        "postings_index_version": 1,
        "postings": {key: values for key, values in postings.items()},
    }


def search(
    index: dict[str, Any],
    query: str,
    *,
    top_k: int = 10,
    doc_id: str | None = None,
    topic: str | None = None,
    doc_role: str | None = None,
    article: str | None = None,
    clause: str | None = None,
    point: str | None = None,
    query_strategy: str = "base",
    query_date: str | None = None,
    include_zero_score: bool = False,
) -> list[dict[str, Any]]:
    if query_strategy not in BM25_QUERY_STRATEGIES:
        raise ValueError(f"invalid BM25 query strategy: {query_strategy}")
    k1 = 1.5
    b = 0.75
    normalized = normalize_query(query) if query_strategy in {"normalized", "normalized_rerank"} else {"query": query, "applied": []}
    hints = query_hints(query)
    if query_date:
        hints["query_date"] = query_date
    q_terms = tokenize(normalized["query"])
    avgdl = float(index.get("avgdl") or 0.0) or 1.0
    idf = index.get("idf", {})
    results = []
    documents = index.get("documents", [])
    term_freqs = index.get("tf", [])
    posting_indexes = None if include_zero_score else _posting_candidate_indexes(index, q_terms)
    if any((doc_id, article, clause, point)):
        location_indexes = location_candidate_indexes(index, doc_id=doc_id, article=article, clause=clause, point=point)
        if posting_indexes is not None:
            posting_set = set(posting_indexes)
            doc_indexes = [doc_index for doc_index in location_indexes if doc_index in posting_set]
        else:
            doc_indexes = location_indexes
    elif posting_indexes is not None:
        doc_indexes = posting_indexes
    else:
        doc_indexes = list(range(len(documents)))
    for i in doc_indexes:
        if i >= len(documents) or i >= len(term_freqs):
            continue
        doc = documents[i]
        if doc_id and doc.get("doc_id") != doc_id:
            continue
        if topic and topic not in (doc.get("topics") or []):
            continue
        if doc_role and doc.get("doc_role") != doc_role:
            continue
        if not _matches_location(doc, article=article, clause=clause, point=point):
            continue
        tf = term_freqs[i]
        dl = float(doc.get("length") or 0.0)
        score = 0.0
        for term in q_terms:
            freq = float(tf.get(term, 0.0))
            if not freq:
                continue
            denom = freq + k1 * (1 - b + b * dl / avgdl)
            score += float(idf.get(term, 0.0)) * (freq * (k1 + 1) / denom)
        if score > 0 or include_zero_score:
            row = {"score": score, "base_score": score, **doc}
            if normalized["applied"]:
                row["normalization_applied"] = normalized["applied"]
            if query_strategy == "normalized_rerank":
                boost = rerank_boost(doc, hints)
                row["rerank_boost"] = boost
                row["score"] = score + boost
            results.append(row)
    results.sort(key=lambda r: (-r["score"], r["chunk_id"]))
    return results[:top_k]


def rerank_boost(doc: dict[str, Any], hints: dict[str, Any]) -> float:
    boost = 0.0
    if hints.get("doc_id") and doc.get("doc_id") == hints["doc_id"]:
        boost += 8.0
    if hints.get("article") and doc.get("article") == hints["article"]:
        boost += 2.0
    if hints.get("clause") and doc.get("clause") == hints["clause"]:
        boost += 1.25
    if hints.get("point") and doc.get("point") == hints["point"]:
        boost += 1.0
    if hints.get("validity_query"):
        heading = strip_vietnamese_accents(str(doc.get("heading_text") or ""))
        if "hieu luc thi hanh" in heading or "dieu khoan thi hanh" in heading:
            boost += 5.0
        if doc.get("effective_date"):
            boost += 0.75
        if doc.get("effective_date_verified"):
            boost += 0.5
        if doc.get("status_hint"):
            boost += 0.25
        doc_effective = _date_value(doc.get("effective_date"))
        query_date_value = _date_value(hints.get("query_date"))
        if doc_effective and query_date_value and doc_effective > query_date_value and doc.get("doc_id") != hints.get("doc_id"):
            boost -= 8.0
    return boost


def write_bm25(path: Path, index: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
