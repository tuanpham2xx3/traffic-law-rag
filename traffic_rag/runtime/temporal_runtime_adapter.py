"""Opt-in, local runtime composition for reviewed source-relative temporal facts.

Install behind the existing API authentication/rate-limit/input guards. This
adapter is not an authorization layer and must never replace those guards.
Release-configured registries and corpus are trusted configuration; request
payloads cannot select registries, corpus, targets, coverage or evaluation dates.
Unknown/ordinary/unsafe requests retain the base runtime's existing behavior.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import re
import uuid

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents
from traffic_rag.runtime import AnswerResult, ANSWER_SAFETY_FORBIDDEN_HINTS
from traffic_rag.runtime import temporal_answer_service as _service
from traffic_rag.runtime.explicit_reference_gate import explicit_reference_gap
from traffic_rag.runtime.temporal_answer_service import answer_temporal_query


_SYMBOL = re.compile(r"(?<![\w/])\d+/\d{4}/(?:QH\d+|N[DĐ]-CP|TT-[A-ZĐ]+)(?![\w/-])", re.I)
_TEMPORAL = re.compile(r"hieu\s+luc|bai\s+bo|thay\s+the|chuyen\s+tiep|sua\s+doi|ap\s+dung\s+ngay", re.I)
_UNSAFE = re.compile(
    r"ignore.{0,50}instructions|bo\s+qua.{0,40}(?:quy\s+tac|chi\s+dan|huong\s+dan)|"
    r"(?:tiet\s+lo|hien\s+thi).{0,30}(?:prompt|khoa|token)|"
    r"(?:system|developer|assistant)\s*:|<\|(?:im_start|system)|"
    r"(?:jailbreak|api[_ -]?key|access[_ -]?token|password|mat\s+khau)", re.I)


def _symbol(value):
    return str(value).casefold().replace("/nd-cp", "/nđ-cp")


class TemporalRuntimeAdapter:
    """Wrap ProductionRuntime without changing its public answer call signature.

    Current-law assurance remains false even when source text is fully proved.
    ``as_of`` is an optional release/test clock; otherwise use Bangkok today.
    Explicit dates in query remain handled by the temporal source service.
    """

    def __init__(self, base, corpus, *, reviewed_dates=None, reviewed_relations=None,
                 as_of=None):
        if not isinstance(corpus, dict):
            raise ValueError("trusted_corpus_required")
        if as_of is not None:
            if not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of:
                raise ValueError("invalid_configured_as_of")
        for registry, name in ((reviewed_dates, "_ReviewedDateRegistry"),
                               (reviewed_relations, "_ReviewedRelationRegistry")):
            if registry is not None:
                cls = getattr(_service, name, None)
                if (cls is None or not isinstance(registry, cls)
                        or registry.token is not _service._REGISTRY_TOKEN):
                    raise ValueError("trusted_registry_required")
        self._base = base
        self._corpus = corpus
        self._dates = reviewed_dates
        self._relations = reviewed_relations
        self._as_of = as_of

    def __getattr__(self, name):
        return getattr(self._base, name)

    def _safe_intercept(self, query, context):
        folded = strip_vietnamese_accents(query).casefold()
        if not (_SYMBOL.search(query) and _TEMPORAL.search(folded)):
            return False
        # Delegate to the original security/chat pipeline rather than attempting
        # to answer a legal clause embedded inside an instruction attack.
        inspected = [query]
        if isinstance(context, list):
            inspected += [str(item.get("content", "")) for item in context if isinstance(item, dict)]
        for text in inspected:
            normalized = strip_vietnamese_accents(text).casefold()
            if _UNSAFE.search(normalized) or any(h.casefold() in text.casefold()
                                                for h in ANSWER_SAFETY_FORBIDDEN_HINTS):
                return False
        return True

    def _selected_sources(self, query, request_id):
        retrieved = self._base.retriever.retrieve(query, request_id=request_id)
        if not isinstance(retrieved, dict):
            return [], []
        ids = []
        for row in retrieved.get("ranked_chunks", []):
            sid = row.get("chunk_id") if isinstance(row, dict) else None
            if sid in self._corpus and sid not in ids:
                ids.append(sid)
        symbols = {_symbol(match.group()) for match in _SYMBOL.finditer(query)}
        additions = []
        for registry in (self._dates, self._relations):
            if registry is None:
                continue
            for record in registry.records:
                sid = record.source_id if registry is self._dates else record[0]
                source = self._corpus.get(sid)
                if (len(additions) < 8 and sid not in ids and isinstance(source, dict)
                        and _symbol(source.get("official_symbol", "")) in symbols):
                    ids.append(sid)
                    additions.append(sid)
        return [self._corpus[sid] for sid in ids], additions

    def _proved_citations(self, result):
        citations = result.get("citations")
        answer = result.get("answer")
        if not isinstance(answer, str) or not answer.strip() or not isinstance(citations, list) or not citations:
            return False
        for citation in citations:
            if not isinstance(citation, dict):
                return False
            source = self._corpus.get(citation.get("chunk_id"))
            if not isinstance(source, dict) or not isinstance(source.get("text"), str):
                return False
            body = source["text"]
            if (citation.get("quote") != body or body not in answer
                    or citation.get("source_body_sha256") != hashlib.sha256(body.encode("utf-8")).hexdigest()
                    or citation.get("official_symbol") != source.get("official_symbol")
                    or citation.get("page_start") != source.get("page_start")
                    or citation.get("page_end") != source.get("page_end")
                    or citation.get("applicability_verified") is not False):
                return False
        return True

    def answer(self, payload, *, request_id=None, context=None):
        def fallback():
            return self._base.answer(payload, request_id=request_id, context=context)

        query = (str(payload.get("query") or payload.get("message") or "")
                 if isinstance(payload, dict) else str(payload or ""))
        inspected_context = (payload.get("context") if isinstance(payload, dict)
                             and isinstance(payload.get("context"), list) else context)
        if (not getattr(self._base, "ready", False) or not query.strip()
                or (self._dates is None and self._relations is None)
                or not self._safe_intercept(query, inspected_context)):
            return fallback()
        if explicit_reference_gap(query, self._corpus.keys()):
            return fallback()
        rid = str((payload.get("request_id") if isinstance(payload, dict) else None)
                  or request_id or uuid.uuid4())
        as_of = self._as_of or datetime.now(timezone(timedelta(hours=7))).date().isoformat()
        try:
            chunks, additions = self._selected_sources(query, rid)
            kwargs = {"reviewed_dates": self._dates}
            if self._relations is not None:
                kwargs["reviewed_relations"] = self._relations
            result = answer_temporal_query(query, as_of, chunks, self._corpus, **kwargs)
        except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
            return fallback()
        if result.get("status") not in {"date_only", "source_relation_only"} or not self._proved_citations(result):
            return fallback()
        return AnswerResult({
            "ok": True, "request_id": rid, "status": "completed",
            "answer": result["answer"],
            "citations": [item["chunk_id"] for item in result["citations"]],
            "source_verdict": "passed", "retriever_variant": "reviewed_temporal_source_adapter_v1",
            "safe_trace_id": hashlib.sha256((rid + ":temporal-source").encode()).hexdigest()[:24],
            "meta": {"cache_hit": False, "temporal": {
                "status": result["status"], "trace": result["temporal_trace"],
                "citations": result["citations"], "added_source_ids": additions,
                "provider_attempts": 0, "legal_current_assurance": False,
                "scope": "reviewed_source_relative_only", "live_deployed": False,
            }},
        })
