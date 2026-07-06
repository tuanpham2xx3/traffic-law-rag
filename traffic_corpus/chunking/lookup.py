"""Location-first lookup index and CLI."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any


BASE_ALIASES: dict[str, str] = {
    "nghị định 168": "ND-168-2024",
    "nghi dinh 168": "ND-168-2024",
    "nđ 168": "ND-168-2024",
    "nd 168": "ND-168-2024",
    "168/2024": "ND-168-2024",
    "168/2024/nđ-cp": "ND-168-2024",
    "168/2024/nd-cp": "ND-168-2024",
    "nghị định 165": "ND-165-2024",
    "nghi dinh 165": "ND-165-2024",
    "nđ 165": "ND-165-2024",
    "nd 165": "ND-165-2024",
    "165/2024": "ND-165-2024",
    "165/2024/nđ-cp": "ND-165-2024",
    "165/2024/nd-cp": "ND-165-2024",
    "thông tư 47": "TT-47-2024-BGTVT",
    "thông tư số 47": "TT-47-2024-BGTVT",
    "thong tu 47": "TT-47-2024-BGTVT",
    "tt 47": "TT-47-2024-BGTVT",
    "tt47": "TT-47-2024-BGTVT",
    "47/2024": "TT-47-2024-BGTVT",
    "thông tư 65": "TT-65-2024-BCA",
    "thông tư số 65": "TT-65-2024-BCA",
    "thong tu 65": "TT-65-2024-BCA",
    "tt 65": "TT-65-2024-BCA",
    "tt65": "TT-65-2024-BCA",
    "65/2024": "TT-65-2024-BCA",
    "thông tư 79": "TT-79-2024-BCA",
    "thông tư số 79": "TT-79-2024-BCA",
    "thong tu 79": "TT-79-2024-BCA",
    "tt 79": "TT-79-2024-BCA",
    "tt79": "TT-79-2024-BCA",
    "79/2024": "TT-79-2024-BCA",
    "luật ttatgtđb": "LAW-TTATGTDB-2024",
    "luat ttatgtdb": "LAW-TTATGTDB-2024",
    "luật trật tự an toàn giao thông đường bộ": "LAW-TTATGTDB-2024",
    "luat trat tu an toan giao thong duong bo": "LAW-TTATGTDB-2024",
    "36/2024": "LAW-TTATGTDB-2024",
    "luật đường bộ": "LAW-DUONGBO-2024",
    "luat duong bo": "LAW-DUONGBO-2024",
    "35/2024": "LAW-DUONGBO-2024",
}

# Backward-compatible export used by tests and callers.
ALIASES = BASE_ALIASES


def _strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _norm(text: str) -> str:
    text = _strip_accents(text).lower()
    text = re.sub(r"[^\w/.-]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def _alias_index(aliases: dict[str, str]) -> dict[str, str]:
    expanded: dict[str, str] = {}
    for alias, doc_id in aliases.items():
        expanded[alias.lower()] = doc_id
        expanded[_norm(alias)] = doc_id
    return expanded


def parse_location_query(query: str, aliases: dict[str, str] | None = None) -> dict[str, str | None]:
    alias_lookup = _alias_index(aliases or ALIASES)
    q = _norm(query)
    doc_id = None
    for alias, candidate in sorted(alias_lookup.items(), key=lambda x: len(x[0]), reverse=True):
        if alias and alias in q:
            doc_id = candidate
            break
    article_match = re.search(r"\b(?:dieu|điều)\s+(\d+)\b", q)
    clause_match = re.search(r"\b(?:khoan|khoản)\s+(\d+)\b", q)
    point_match = re.search(r"\b(?:diem|điểm)\s+([a-zđd])\b", q)
    point = point_match.group(1).lower() if point_match else None
    if point == "d" and re.search(r"\bđiểm\s+đ\b", query.lower()):
        point = "đ"
    return {
        "doc_id": doc_id,
        "article": article_match.group(1) if article_match else None,
        "clause": clause_match.group(1) if clause_match else None,
        "point": point,
    }


def location_key(doc_id: str, article: str, clause: str | None = None, point: str | None = None) -> str:
    parts = [doc_id, article]
    if clause:
        parts.append(clause)
    if point:
        parts.append(point.lower())
    return "|".join(parts)


def build_lookup(chunks: list[dict[str, Any]]) -> dict[str, Any]:
    locations: dict[str, list[str]] = {}
    chunks_by_id: dict[str, dict[str, Any]] = {}
    aliases = dict(ALIASES)
    for chunk in chunks:
        chunk_id = chunk["chunk_id"]
        doc_id = chunk["doc_id"]
        official_symbol = chunk.get("official_symbol")
        if official_symbol:
            aliases[str(official_symbol)] = doc_id
            aliases[_norm(str(official_symbol))] = doc_id
            symbol_number = re.match(r"^(\d+/\d+)", _norm(str(official_symbol)))
            if symbol_number:
                aliases[symbol_number.group(1)] = doc_id
        path = chunk.get("article_path") or {}
        article_raw = path.get("article")
        article_match = re.search(r"\d+", str(article_raw or ""))
        if article_match:
            article = article_match.group(0)
            keys = [location_key(doc_id, article)]
            if path.get("clause"):
                keys.append(location_key(doc_id, article, str(path["clause"])))
            if path.get("clause") and path.get("point"):
                keys.append(location_key(doc_id, article, str(path["clause"]), str(path["point"])))
            for key in keys:
                locations.setdefault(key, []).append(chunk_id)
        chunks_by_id[chunk_id] = {
            "chunk_id": chunk_id,
            "doc_id": doc_id,
            "official_symbol": official_symbol,
            "article_path": path,
            "level": chunk.get("level"),
            "page_start": chunk.get("page_start"),
            "page_end": chunk.get("page_end"),
            "text_preview": str(chunk.get("text", ""))[:240],
        }
    return {"aliases": _alias_index(aliases), "locations": locations, "chunks_by_id": chunks_by_id}


def lookup_query(index: dict[str, Any], query: str) -> dict[str, Any]:
    parsed = parse_location_query(query, index.get("aliases") or ALIASES)
    article = parsed.get("article")
    if not article:
        return {"status": "parse_failed", "query": query, "parsed": parsed, "matches": []}
    doc_id = parsed.get("doc_id")
    locations = index.get("locations", {})
    chunks_by_id = index.get("chunks_by_id", {})
    if not doc_id:
        suffix = f"|{article}"
        candidates = [key for key in locations if key.endswith(suffix) or f"|{article}|" in key]
        docs = sorted({key.split("|", 1)[0] for key in candidates})
        if len(docs) != 1:
            return {"status": "ambiguous", "query": query, "parsed": parsed, "candidate_doc_ids": docs, "matches": []}
        doc_id = docs[0]
    key = location_key(doc_id, article, parsed.get("clause"), parsed.get("point"))
    chunk_ids = locations.get(key, [])
    if not chunk_ids and parsed.get("point") == "d":
        alt_key = location_key(doc_id, article, parsed.get("clause"), "đ")
        chunk_ids = locations.get(alt_key, [])
        if chunk_ids:
            key = alt_key
    if not chunk_ids and parsed.get("point"):
        key = location_key(doc_id, article, parsed.get("clause"))
        chunk_ids = locations.get(key, [])
    if not chunk_ids and parsed.get("clause"):
        key = location_key(doc_id, article)
        chunk_ids = locations.get(key, [])
    matches = [chunks_by_id[cid] for cid in chunk_ids if cid in chunks_by_id]
    return {"status": "ok" if matches else "not_found", "query": query, "parsed": parsed, "key": key, "matches": matches}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Location-first lookup over corpus_v1_lookup.json")
    parser.add_argument("--index", type=Path, default=Path("data/laws/chunks/corpus_v1_lookup.json"))
    parser.add_argument("--query", required=True)
    args = parser.parse_args(argv)
    index = json.loads(args.index.read_text(encoding="utf-8"))
    print(json.dumps(lookup_query(index, args.query), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
