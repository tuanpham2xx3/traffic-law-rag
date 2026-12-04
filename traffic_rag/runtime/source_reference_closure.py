"""Offline, bounded graph of explicitly attested same-document references.

This module is not wired to serving or evidence admission. It does not establish
semantic support, current legal validity, or satisfaction of an answer claim.
Offsets are Python character offsets in the ORIGINAL body, never normalized text.
Only composed Vietnamese article/clause/point locators are recognized. Document
IDs are exact: official symbols are retained as provenance, never used to guess
partition aliases. External-law, amendment and quoted contexts stay unresolved.
Clause/article references collect every structurally matching chunk; a collection
is not a claim that each chunk answers the question. Bounds apply atomically to
an edge, so a collection is never silently reduced to an arbitrary first chunk.
"""
from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass
import hashlib
import re
from typing import Any, Iterable

VERSION = "source-reference-closure-shadow-v1"
_POINTS = r"(?:các\s+)?điểm\s+[a-zđ](?:\s*(?:,|và)\s*(?:điểm\s+)?[a-zđ])*"
_CLAUSES = r"khoản\s+\d+[a-z]?(?:\s*(?:,|và)\s*(?:khoản\s+)?\d+[a-z]?)*"
_ARTICLE = r"Điều\s+(?:này|\d+[a-z]?)"
_REFERENCE = re.compile(rf"(?<!\w)(?:(?P<points>{_POINTS})\s+)?(?P<clauses>{_CLAUSES})\s+(?P<article>{_ARTICLE})(?!\w)|(?<!\w)(?P<article_only>{_ARTICLE})(?!\w)", re.IGNORECASE)
_UNSCOPED = re.compile(rf"(?<!\w)(?:{_CLAUSES}|{_POINTS})(?!\w)", re.IGNORECASE)
_EXTERNAL = re.compile(r"(?:của\s+)?(?:Luật|Nghị\s+định|Thông\s+tư|Bộ\s+luật|văn\s+bản)\b(?!\s+này\b)", re.IGNORECASE)
_AMENDMENT = re.compile(r"\bsửa\s+đổi\b|\bbổ\s+sung\b|\bbãi\s+bỏ\b|\bthay\s+thế\s+(?:Điều|khoản|điểm)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ClosureLimits:
    max_nodes: int = 32
    max_characters: int = 40000
    max_depth: int = 2
    max_scan_nodes: int = 512
    max_scan_characters: int = 200000

    def __post_init__(self) -> None:
        for field in ("max_nodes", "max_characters", "max_scan_nodes", "max_scan_characters"):
            if getattr(self, field) <= 0:
                raise ValueError(f"{field} must be positive")
        if self.max_depth < 0:
            raise ValueError("max_depth must be nonnegative")


def _location(chunk_id: str) -> tuple[str, str | None, str | None, str | None]:
    parts = chunk_id.split("::")
    values = []
    for prefix in ("dieu_", "khoan_", "diem_"):
        atoms = [p[len(prefix):] for p in parts[1:-1] if p.startswith(prefix)]
        values.append(atoms[0].casefold() if len(atoms) == 1 else None)
    return (parts[0], *values)


def _quoted(body: str, offset: int) -> bool:
    before = body[:offset]
    return before.count('"') % 2 == 1 or before.count("“") > before.count("”")


def _external_scope(scope: str) -> bool:
    for match in _EXTERNAL.finditer(scope):
        # Generic "pháp luật" names a concept, not an external legal document.
        # Inspect whitespace-separated words without changing original offsets.
        before = scope[:match.start()].split()
        if match.group(0).casefold() == 'luật' and before and before[-1].casefold() == 'pháp':
            continue
        return True
    return False


def _references(chunk: dict[str, Any]) -> list[dict[str, Any]]:
    body = chunk["text"]
    doc, current_article, _, _ = _location(chunk["chunk_id"])
    body_hash = "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
    refs = []
    covered = []
    for match in _REFERENCE.finditer(body):
        # Article headings describe this chunk, rather than referencing a target.
        line_prefix = body[body.rfind("\n", 0, match.start()) + 1:match.start()]
        if match.group("article_only") and re.fullmatch(r"\s*#{1,6}\s*", line_prefix):
            continue
        span = match.group(0)
        article_text = match.group("article") or match.group("article_only")
        local = bool(re.search(r"\bnày\b", article_text, re.IGNORECASE))
        article = current_article if local else re.search(r"\d+[a-z]?", article_text, re.IGNORECASE).group(0).casefold()
        # Suffix scan stops at sentence boundaries. Do not consume another law's locator.
        # PDF line wrapping is not a sentence boundary. Preserve it so generic
        # "pháp\nluật" and explicit "của\nLuật ..." retain their document scope.
        suffix = re.split(r"[.;]", body[match.end():match.end() + 180], maxsplit=1)[0]
        prefix_sentence = re.split(r"[.;]", body[max(0, match.start() - 180):match.start()])[-1]
        reason = None
        if _AMENDMENT.search(body):
            reason = "amendment_context_unresolved"
        elif _quoted(body, match.start()):
            reason = "quoted_context_unresolved"
        elif _external_scope(suffix) or _external_scope(prefix_sentence):
            reason = "external_document_scope_unresolved"
        elif article is None:
            reason = "current_article_unavailable"
        elif match.group("article_only") and not local:
            prefix = body[max(0, match.start() - 40):match.start()]
            explicit_current = re.match(r"\s+(?:của\s+)?(?:Luật|Nghị\s+định|Thông\s+tư|văn\s+bản)\s+này\b", suffix, re.IGNORECASE)
            if not explicit_current and not re.search(r"\b(?:tại|theo)\s*$", prefix, re.IGNORECASE):
                reason = "bare_article_scope_unresolved"
        clauses = re.findall(r"\d+[a-z]?", match.group("clauses") or "", re.IGNORECASE)
        points = []
        if match.group("points"):
            raw = re.sub(r"(?:các\s+)?điểm\s+", "", match.group("points"), flags=re.IGNORECASE)
            points = [p.strip().casefold().replace("đ", "dd") for p in re.split(r"\s*(?:,|và)\s*", raw)]
        # Repeating 'và khoản' starts a separate clause reference. In
        # 'các điểm c, d, đ, e khoản 3 và khoản 4 Điều này', points bind ONLY
        # to clause 3; clause 4 is a whole-clause target. Never cross product.
        separate_clauses = bool(re.fullmatch(
            r"khoản\s+\d+[a-z]?(?:\s+và\s+khoản\s+\d+[a-z]?)+",
            match.group("clauses") or "", re.IGNORECASE))
        if points and len(clauses) > 1:
            if separate_clauses:
                targets = [(doc, article, clauses[0], point) for point in points]
                targets.extend((doc, article, clause, None) for clause in clauses[1:])
            else:
                reason = reason or "ambiguous_point_clause_list"
                targets = []
        else:
            targets = [(doc, article, clause, point) for clause in (clauses or [None]) for point in (points or [None])]
        refs.append({"source_id": chunk["chunk_id"], "span_start": match.start(), "span_end": match.end(),
                     "source_span": span, "source_body_sha256": body_hash,
                     "source_content_hash": chunk.get("content_hash"), "target_locations": targets,
                     "refusal_reason": reason})
        covered.append((match.start(), match.end()))
    for match in _UNSCOPED.finditer(body):
        if any(start <= match.start() < end for start, end in covered):
            continue
        refs.append({"source_id": chunk["chunk_id"], "span_start": match.start(), "span_end": match.end(),
                     "source_span": match.group(0), "source_body_sha256": body_hash,
                     "source_content_hash": chunk.get("content_hash"), "target_locations": [],
                     "refusal_reason": "article_scope_not_explicit"})
    return sorted(refs, key=lambda r: (r["span_start"], r["span_end"]))


def build_source_reference_closure(
    chunks: Iterable[dict[str, Any]], seed_ids: Iterable[str], *,
    include_incoming: bool = False, limits: ClosureLimits | None = None,
) -> dict[str, Any]:
    """Build an auditable bounded graph; unknown/duplicate IDs raise ValueError.

    Incoming mode includes a bridge ONLY when its parsed explicit reference
    resolves to a reached node. It scans exact seed documents under separate
    scan limits; incomplete scans are reported. No model or provider is used.
    """
    limits = limits or ClosureLimits()
    by_id = {}
    by_document: dict[str, list[dict[str, Any]]] = {}
    locations: dict[tuple, list[str]] = {}
    for chunk in chunks:
        cid = chunk.get("chunk_id")
        if not isinstance(cid, str) or not cid or cid in by_id:
            raise ValueError(f"missing or duplicate corpus chunk ID: {cid!r}")
        by_id[cid] = chunk
        doc, article, clause, point = _location(cid)
        if not isinstance(chunk.get("text"), str) or chunk.get("doc_id") != doc:
            continue  # Retain ID so selecting an invalid source fails explicitly.
        by_document.setdefault(doc, []).append(chunk)
        if article:
            locations.setdefault((doc, article, clause, point), []).append(cid)
    seeds = tuple(dict.fromkeys(seed_ids))
    if not seeds:
        raise ValueError("at least one seed ID is required")
    for cid in seeds:
        if cid not in by_id:
            raise ValueError(f"unknown seed chunk ID: {cid}")
        if not isinstance(by_id[cid].get("text"), str) or by_id[cid].get("doc_id") != _location(cid)[0]:
            raise ValueError(f"invalid source body/document identity: {cid}")
    seed_chars = sum(len(by_id[cid]["text"]) for cid in seeds)
    if len(seeds) > limits.max_nodes or seed_chars > limits.max_characters:
        raise ValueError("seed set exceeds closure budget")

    def resolve(ref: dict[str, Any]) -> dict[str, Any]:
        edge = {**ref, "target_ids": []}
        if ref["refusal_reason"]:
            edge["status"] = "unresolved"
            return edge
        found = []
        missing = []
        ambiguous = []
        for requested in ref["target_locations"]:
            doc, article, clause, point = requested
            matched = [ids for loc, ids in locations.items() if loc[0] == doc and loc[1] == article
                       and (clause is None or loc[2] == clause) and (point is None or loc[3] == point)]
            if not matched:
                missing.append(requested)
            if any(len(ids) > 1 for ids in matched):
                ambiguous.append(requested)
            found.extend(cid for ids in matched for cid in ids)
        edge["target_ids"] = sorted(set(found))
        edge["missing_locations"] = missing
        edge["ambiguous_locations"] = ambiguous
        edge["status"] = "ambiguous" if ambiguous else "missing" if missing else "resolved_collection" if len(edge["target_ids"]) > 1 else "resolved"
        return edge

    reached = {cid: 0 for cid in seeds}
    queued = deque(seeds)
    characters = seed_chars
    edges = []
    edge_keys = set()
    issues = []
    reference_cache = {}
    incoming = {}
    scan_refusals = []
    scan_nodes = scan_characters = 0
    if include_incoming:
        docs = {_location(cid)[0] for cid in seeds}
        exhausted = False
        for doc in sorted(docs):
            for chunk in sorted(by_document.get(doc, []), key=lambda c: c["chunk_id"]):
                if scan_nodes + 1 > limits.max_scan_nodes or scan_characters + len(chunk["text"]) > limits.max_scan_characters:
                    exhausted = True
                    break
                scan_nodes += 1
                scan_characters += len(chunk["text"])
                references = [resolve(r) for r in _references(chunk)]
                reference_cache[chunk["chunk_id"]] = references
                for edge in references:
                    if edge["status"] in ("resolved", "resolved_collection"):
                        for target in edge["target_ids"]:
                            incoming.setdefault(target, []).append(edge)
                    else:
                        scan_refusals.append(edge)
            if exhausted:
                break
        if exhausted:
            issues.append({"code": "incoming_scan_budget_exceeded", "incomplete": True})

    while queued:
        cid = queued.popleft()
        refs = reference_cache.get(cid)
        if refs is None:
            refs = [resolve(r) for r in _references(by_id[cid])]
        candidates = [(edge, "outgoing") for edge in refs]
        if include_incoming:
            candidates.extend((edge, "incoming_bridge") for edge in incoming.get(cid, []))
        for original, discovery in candidates:
            key = (original["source_id"], original["span_start"], original["span_end"])
            if key in edge_keys:
                continue
            edge = {**original, "discovery": discovery}
            if edge["status"] in ("resolved", "resolved_collection"):
                required = set(edge["target_ids"]) | {edge["source_id"]}
                new = required - set(reached)
                depth = reached[cid] + 1
                extra_chars = sum(len(by_id[target]["text"]) for target in new)
                if new and depth > limits.max_depth:
                    edge["status"] = "depth_limit"
                elif len(reached) + len(new) > limits.max_nodes or characters + extra_chars > limits.max_characters:
                    edge["status"] = "closure_budget_exceeded"
                else:
                    characters += extra_chars
                    for target in sorted(new):
                        reached[target] = depth
                        queued.append(target)
            edge_keys.add(key)
            edges.append(edge)
    nodes = []
    for cid, depth in reached.items():
        chunk = by_id[cid]
        nodes.append({"chunk_id": cid, "doc_id": chunk["doc_id"], "official_symbol": chunk.get("official_symbol"),
                      "depth": depth, "source_content_hash": chunk.get("content_hash"),
                      "source_body_sha256": "sha256:" + hashlib.sha256(chunk["text"].encode("utf-8")).hexdigest(),
                      "body_characters": len(chunk["text"]), "page_start": chunk.get("page_start"), "page_end": chunk.get("page_end")})
    return {"version": VERSION, "shadow_only": True, "semantic_support_assessed": False,
            "seed_ids": list(seeds), "include_incoming": include_incoming, "nodes": nodes,
            "edges": edges, "issues": issues, "incoming_scan_refusals": scan_refusals,
            "metrics": {"node_count": len(nodes), "body_characters": characters,
                        "scan_nodes": scan_nodes, "scan_characters": scan_characters,
                        "edge_status_counts": dict(Counter(e["status"] for e in edges))}}
