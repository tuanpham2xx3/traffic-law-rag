"""Offline, strict v1 schemas and a shadow-only evidence pilot freeze.

Case keys are id/split/family/template_group/raw_question/context/draft/
actual_citations/original_sources. Context is [{id, role, text}], with role
user or assistant_reference. Sources preserve native corpus keys chunk_id,
doc_id, official_symbol, text, heading_chain, article_path, source_pages,
source_pdf, plus UTF-8 text sha256. No source/context labels are allowed.
The aggregate bound is canonical compact JSON length, including all metadata,
keys, punctuation and escaped characters, with ensure_ascii=False.

Labels contain id/assertions/requested_intents/allowed_limited_outcome/
provenance. Assertions use exact draft start/end/text/status/source_spans;
source spans use chunk_id/start/end/text/sha256. Offsets are half-open Python
Unicode character offsets, not bytes. Intent keys are id/text/coverage/
assertion_indices, optionally paired origin_id/origin_quote referencing
raw_question (origin_id='raw_question') or a context id. Provenance is
reviewers/adjudication_kind/adjudicator/development_overlap.

Validation verifies structure and exact provenance, never legal entailment.
An adjudicated label declares at least two distinct reviewers and a distinct
adjudicator; identifiers alone do not certify independent review or truth.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import re
from typing import Any


JsonObject = dict[str, Any]
CORPUS_SHA256 = "0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21"
STATUSES = ("supported", "contradicted", "insufficient")
LIMITS = {"max_intents": 16, "max_segments": 32, "max_sources": 20,
          "max_characters": 100000, "max_question_characters": 8000,
          "max_draft_characters": 16000, "max_context_turns": 12,
          "max_context_characters": 24000, "max_source_characters": 20000,
          "max_added_chunks": 4, "max_hops": 1, "may_evict_sources": False}


def _object(value: Any, required: set[str], where: str,
            optional: set[str] | None = None) -> JsonObject:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError(f"{where}: expected JSON object")
    missing = required - value.keys()
    unknown = value.keys() - required - (optional or set())
    if missing:
        raise ValueError(f"{where}: missing fields {sorted(missing)}")
    if unknown:
        raise ValueError(f"{where}: unknown fields {sorted(unknown)}")
    return value


def _text(value: Any, where: str, maximum: int = 100000, *, empty: bool = False) -> str:
    if not isinstance(value, str) or (not empty and not value.strip()) or len(value) > maximum:
        raise ValueError(f"{where}: invalid text or character bound")
    return value


def _identifier(value: Any, where: str) -> str:
    value = _text(value, where, 256)
    if value != value.strip() or any(ord(c) < 32 for c in value):
        raise ValueError(f"{where}: invalid identifier")
    return value


def _list(value: Any, where: str, maximum: int, *, minimum: int = 0) -> list:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise ValueError(f"{where}: invalid list bound")
    return value


def _enum(value: Any, options: tuple[str, ...], where: str) -> str:
    if not isinstance(value, str) or value not in options:
        raise ValueError(f"{where}: expected one of {options}")
    return value


def _boolean(value: Any, where: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{where}: expected boolean")
    return value


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _verify_sha(value: Any, text: str, where: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value) or value != _sha(text):
        raise ValueError(f"{where}: SHA256 mismatch")


def _unique(values: list, where: str) -> None:
    if len(values) != len(set(values)):
        raise ValueError(f"{where}: duplicate identity")


def _span(span: JsonObject, text: str, where: str) -> tuple[int, int]:
    start, end = span["start"], span["end"]
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
        raise ValueError(f"{where}: invalid span bounds")
    if _text(span["text"], f"{where}.text") != text[start:end]:
        raise ValueError(f"{where}: exact span text mismatch")
    return start, end


def validate_case(case: JsonObject) -> JsonObject:
    """Validate and copy a label-free native model-input case; never mutate it."""
    _object(case, {"id", "split", "family", "template_group", "raw_question", "context",
                   "draft", "actual_citations", "original_sources"}, "case")
    for key in ("id", "family", "template_group"):
        _identifier(case[key], f"case.{key}")
    _enum(case["split"], ("calibration", "heldout"), "case.split")
    _text(case["raw_question"], "case.raw_question", 8000)
    _text(case["draft"], "case.draft", 16000)
    context = _list(case["context"], "case.context", 12)
    turn_ids, context_characters = [], 0
    for turn in context:
        _object(turn, {"id", "role", "text"}, "context turn")
        turn_ids.append(_identifier(turn["id"], "context.id"))
        _enum(turn["role"], ("user", "assistant_reference"), "context.role")
        context_characters += len(_text(turn["text"], "context.text", 24000))
    _unique(turn_ids, "context turn ids")
    if "raw_question" in turn_ids or context_characters > 24000:
        raise ValueError("context: reserved turn id or total character bound")
    sources = _list(case["original_sources"], "case.original_sources", 20)
    source_ids = []
    for source in sources:
        _object(source, {"chunk_id", "doc_id", "official_symbol", "text", "heading_chain",
                         "article_path", "source_pages", "source_pdf", "sha256"}, "source")
        source_ids.append(_identifier(source["chunk_id"], "source.chunk_id"))
        _identifier(source["doc_id"], "source.doc_id")
        _text(source["official_symbol"], "source.official_symbol", 1000)
        text = _text(source["text"], "source.text", 20000)
        _verify_sha(source["sha256"], text, "source.sha256")
        for heading in _list(source["heading_chain"], "source.heading_chain", 32):
            _text(heading, "source.heading", 1000)
        path = source["article_path"]
        if not isinstance(path, dict) or len(path) > 32:
            raise ValueError("source.article_path: expected bounded mapping")
        for key, value in path.items():
            _identifier(key, "source.article_path key")
            if "gold" in key.lower() or "label" in key.lower() or key.lower() in {
                "expected_status", "stratum", "development_overlap", "assertions", "requested_intents"
            }:
                raise ValueError("source.article_path: label or gold metadata is forbidden")
            if value is not None:
                _text(value, "source.article_path value", 1000)
        pages = _list(source["source_pages"], "source.source_pages", 1000)
        if any(type(page) is not int or page < 1 for page in pages):
            raise ValueError("source.source_pages: positive integers required")
        _unique(pages, "source.source_pages")
        if source["source_pdf"] is not None:
            _text(source["source_pdf"], "source.source_pdf", 2048)
    _unique(source_ids, "source chunk ids")
    citations = _list(case["actual_citations"], "case.actual_citations", 20)
    for citation in citations:
        _identifier(citation, "citation")
        if citation not in source_ids:
            raise ValueError("citation: unknown chunk id")
    _unique(citations, "citations")
    if len(_canonical_json(case)) > LIMITS["max_characters"]:
        raise ValueError("case: total character bound exceeded")
    return deepcopy(case)


def validate_label(label: JsonObject, case: JsonObject) -> JsonObject:
    """Check assertion provenance and derive stratum (contradicted wins)."""
    case = validate_case(case)
    _object(label, {"id", "assertions", "requested_intents", "allowed_limited_outcome",
                    "provenance"}, "label")
    if _identifier(label["id"], "label.id") != case["id"]:
        raise ValueError("label.id: does not match case")
    sources = {source["chunk_id"]: source for source in case["original_sources"]}
    assertions = _list(label["assertions"], "label.assertions", 32, minimum=1)
    intervals, statuses = [], []
    for assertion in assertions:
        _object(assertion, {"start", "end", "text", "status", "source_spans"}, "assertion")
        intervals.append(_span(assertion, case["draft"], "assertion"))
        status = _enum(assertion["status"], STATUSES, "assertion.status")
        statuses.append(status)
        spans = _list(assertion["source_spans"], "assertion.source_spans", 20,
                      minimum=0 if status == "insufficient" else 1)
        for span in spans:
            _object(span, {"chunk_id", "start", "end", "text", "sha256"}, "source span")
            chunk_id = _identifier(span["chunk_id"], "source span.chunk_id")
            if chunk_id not in sources:
                raise ValueError("source span: unknown chunk id")
            _span(span, sources[chunk_id]["text"], "source span")
            _verify_sha(span["sha256"], span["text"], "source span.sha256")
    ordered_intervals = sorted(intervals)
    if any(left[1] > right[0] for left, right in zip(ordered_intervals, ordered_intervals[1:])):
        raise ValueError("assertions: overlapping draft spans")
    intents = _list(label["requested_intents"], "label.requested_intents", 16, minimum=1)
    origins = {"raw_question": case["raw_question"], **{t["id"]: t["text"] for t in case["context"]}}
    intent_ids = []
    for intent in intents:
        _object(intent, {"id", "text", "coverage", "assertion_indices"}, "intent",
                {"origin_id", "origin_quote"})
        intent_ids.append(_identifier(intent["id"], "intent.id"))
        _text(intent["text"], "intent.text", 8000)
        coverage = _enum(intent["coverage"], ("covered", "partial", "missing"), "intent.coverage")
        indices = _list(intent["assertion_indices"], "intent.assertion_indices", 32)
        if any(type(index) is not int or not 0 <= index < len(assertions) for index in indices):
            raise ValueError("intent: invalid assertion index")
        _unique(indices, "intent assertion indices")
        if (coverage == "missing" and indices) or (coverage != "missing" and not indices):
            raise ValueError("intent: coverage/index inconsistency")
        if ("origin_id" in intent) != ("origin_quote" in intent):
            raise ValueError("intent: origin id and quote must be paired")
        if "origin_id" in intent:
            origin = _identifier(intent["origin_id"], "intent.origin_id")
            quote = _text(intent["origin_quote"], "intent.origin_quote", 24000)
            if origin not in origins or quote not in origins[origin]:
                raise ValueError("intent: exact origin quote mismatch")
    _unique(intent_ids, "intent ids")
    _enum(label["allowed_limited_outcome"], ("none", "limited_answer", "clarification", "abstention"),
          "label.allowed_limited_outcome")
    provenance = _object(label["provenance"], {"reviewers", "adjudication_kind", "adjudicator",
                                               "development_overlap"}, "provenance")
    reviewers = _list(provenance["reviewers"], "provenance.reviewers", 20, minimum=1)
    for reviewer in reviewers:
        _identifier(reviewer, "reviewer")
    _unique(reviewers, "reviewers")
    kind = _enum(provenance["adjudication_kind"], ("silver", "adjudicated"), "adjudication_kind")
    adjudicator = provenance["adjudicator"]
    if adjudicator is not None:
        _identifier(adjudicator, "adjudicator")
    if kind == "adjudicated" and (len(reviewers) < 2 or adjudicator is None or adjudicator in reviewers):
        raise ValueError("adjudicated provenance requires two reviewers and distinct adjudicator")
    _boolean(provenance["development_overlap"], "provenance.development_overlap")
    result = deepcopy(label)
    result["stratum"] = "contradicted" if "contradicted" in statuses else (
        "insufficient" if "insufficient" in statuses else "supported")
    return result


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _canonical_sha(value: Any) -> str:
    return _sha(_canonical_json(value))


def freeze_protocol(calibration: list[JsonObject], heldout: list[JsonObject],
                    labels: list[JsonObject], corpus_sha256: str = CORPUS_SHA256) -> JsonObject:
    """Freeze a structural research manifest; missing labels remain a blocker.

Complete labels must meet 8/16 per-stratum quotas. Overlap and silver rows
remain scoreable and explicitly ineligible for the independent pilot.
Cross-split document identity overlap blocks eligibility even when source
body text differs; both affected case pairs and shared doc IDs are reported.
No heldout payloads or labels are returned in the protocol manifest.
"""
    if not isinstance(calibration, list) or not isinstance(heldout, list) or len(calibration) != 24 or len(heldout) != 48:
        raise ValueError("freeze requires 24 calibration and 48 heldout cases")
    if corpus_sha256 != CORPUS_SHA256:
        raise ValueError("corpus SHA256 does not match pinned candidate5613 component")
    calibration = [validate_case(case) for case in calibration]
    heldout = [validate_case(case) for case in heldout]
    for split, cases in (("calibration", calibration), ("heldout", heldout)):
        if any(case["split"] != split for case in cases):
            raise ValueError("case split does not match supplied partition")
    cases = {case["id"]: case for case in calibration + heldout}
    if len(cases) != 72:
        raise ValueError("duplicate case identity")
    _list(labels, "labels", 72)
    validated_labels = {}
    for label in labels:
        if not isinstance(label, dict):
            raise ValueError("label: expected object")
        label_id = _identifier(label.get("id"), "label.id")
        if label_id not in cases or label_id in validated_labels:
            raise ValueError("orphan or duplicate label identity")
        validated_labels[label_id] = validate_label(label, cases[label_id])
    missing = sorted(cases.keys() - validated_labels.keys())
    strata = {split: {status: 0 for status in STATUSES} for split in ("calibration", "heldout")}
    provenance_counts = {"silver": 0, "adjudicated": 0}
    development_overlap = []
    for label_id, label in validated_labels.items():
        strata[cases[label_id]["split"]][label["stratum"]] += 1
        provenance_counts[label["provenance"]["adjudication_kind"]] += 1
        if label["provenance"]["development_overlap"]:
            development_overlap.append(label_id)
    quotas = {"calibration": {status: 8 for status in STATUSES},
              "heldout": {status: 16 for status in STATUSES}}
    if not missing and strata != quotas:
        raise ValueError("freeze requires three balanced strata (8 calibration / 16 heldout each)")
    overlap = {"development_case_ids": sorted(development_overlap)}
    document_ids = set()
    for field in ("family", "template_group", "question", "draft", "source", "document"):
        pairs = []
        for left in calibration:
            for right in heldout:
                if field in ("source", "document"):
                    source_key = "sha256" if field == "source" else "doc_id"
                    shared = ({s[source_key] for s in left["original_sources"]} &
                              {s[source_key] for s in right["original_sources"]})
                    matched = bool(shared)
                    if field == "document":
                        document_ids.update(shared)
                else:
                    key = "raw_question" if field == "question" else field
                    matched = left[key] == right[key]
                if matched:
                    pairs.append([left["id"], right["id"]])
        overlap[f"cross_split_{field}_pairs"] = sorted(pairs)
    overlap["cross_split_document_ids"] = sorted(document_ids)
    result = {
        "protocol_version": "calibrated-evidence-policy-v1",
        "corpus_component": "candidate5613", "corpus_sha256": corpus_sha256,
        "actual_counts": {"calibration": 24, "heldout": 48, "labels": len(validated_labels)},
        "expected_counts": {"calibration": 24, "heldout": 48, "labels": 72},
        "strata": strata, "required_strata": quotas, "missing_label_ids": missing,
        "provenance_counts": provenance_counts, "overlap": overlap,
        "eligible_for_independent_pilot": not missing and provenance_counts["silver"] == 0 and not any(overlap.values()),
        "human_expert_certified": False, "shadow_only": True, "may_override_guard": False,
        "limits": deepcopy(LIMITS), "stages": 6, "planned_attempts": 432, "attempt_cap": 500,
        "hashes": {
            "calibration_sha256": _canonical_sha(sorted(calibration, key=lambda case: case["id"])),
            "heldout_cases_sha256": _canonical_sha(sorted(heldout, key=lambda case: case["id"])),
            "labels_sha256": _canonical_sha(sorted(labels, key=lambda label: label["id"])),
        },
    }
    result["hashes"]["protocol_sha256"] = _canonical_sha(result)
    return result
