"""Local date-answer wrapper; entrypoint integration is an explicit caller task."""
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from traffic_rag.runtime.temporal_context import build_temporal_context
from traffic_rag.runtime.temporal_validity import resolve_temporal_validity
from traffic_rag.runtime.full_channel_union import source_record_hash, _reject_labels
from traffic_rag.runtime.validity_provenance_links import document_kind, family


_QUESTION = re.compile(r"hiệu\s+lực|áp\s+dụng\s+ngày", re.I)
_SYMBOL = re.compile(r"(?<![\w/])\d+/\d{4}/(?:QH\d+|N[DĐ]-CP|TT-[A-ZĐ]+)(?![\w/-])", re.I)
_REGISTRY_TOKEN = object()
_RELATION_QUESTION = re.compile(r"bãi\s+bỏ|hết\s+hiệu\s+lực|sửa\s+đổi|chuyển\s+tiếp", re.I)


def _canonical_symbol(value):
    return str(value).casefold().replace("/nd-cp", "/nđ-cp")


@dataclass(frozen=True)
class _ReviewedDateSource:
    source_id: str
    body_sha256: str
    full_quote: str
    document_id: str
    official_symbol: str
    dates: tuple  # (ISO date, reviewed role, exact reviewed target)
    source_record_sha256: str
    governing_scope: str | None


@dataclass(frozen=True)
class _ReviewedDateRegistry:
    records: tuple
    review_report_sha256: str
    selection_sha256: str
    token: object


@dataclass(frozen=True)
class _ReviewedRelationRegistry:
    records: tuple
    review_report_sha256: str
    selection_sha256: str
    token: object


def load_reviewed_relation_registry(corpus, reportpath, selectionpath, *,
                                    expected_report_sha256=None, expected_selection_sha256=None):
    """Trusted, file-pinned source-only relations; never a user supplied object."""
    rb, sb = Path(reportpath).read_bytes(), Path(selectionpath).read_bytes()
    rsha, ssha = hashlib.sha256(rb).hexdigest(), hashlib.sha256(sb).hexdigest()
    if expected_report_sha256 is not None and expected_report_sha256 != rsha:
        raise ValueError("report_file_hash_mismatch")
    if expected_selection_sha256 is not None and expected_selection_sha256 != ssha:
        raise ValueError("selection_file_hash_mismatch")
    report, selection = json.loads(rb), json.loads(sb)
    rows = report.get("rows")
    if (report.get("gate") != "PASS_SOURCE_RELATIONS" or report.get("missing_jobs") != []
            or report.get("failed_jobs") != [] or not isinstance(selection, list) or not selection
            or not isinstance(rows, list) or len(rows) != len(selection)):
        raise ValueError("relation_review_gate_not_passed")
    reviews = {row.get("id"): row for row in rows}
    if len(reviews) != len(rows):
        raise ValueError("duplicate_relation_reviews")
    records, ids = [], set()
    for case in selection:
        meta, relation = case["source"], case["expected_relation"]
        sid = meta["chunk_id"]
        if sid in ids:
            raise ValueError("duplicate_relation_selection")
        ids.add(sid)
        source = corpus.get(sid)
        if not isinstance(source, dict) or not isinstance(source.get("text"), str):
            raise ValueError("missing_reviewed_relation_source")
        _reject_labels(source)
        body, digest = source["text"], hashlib.sha256(source["text"].encode()).hexdigest()
        if (meta.get("text") != body or meta.get("text_sha256") != digest
                or source.get("chunk_id") != sid or source.get("doc_id") != meta.get("doc_id")
                or source.get("official_symbol") != meta.get("official_symbol")):
            raise ValueError("relation_source_binding_mismatch")
        row, supporting = reviews.get(case["id"], {}), case.get("supporting_sources", [])
        review = row.get("review", {})
        reasons = review.get("reasons")
        if (row.get("approved") is not True or row.get("issues") != []
                or row.get("source_chunk_id") != sid or row.get("source_text_sha256") != digest
                or row.get("relations") != [relation] or row.get("supporting_sources") != supporting
                or review.get("verdict") != "pass" or review.get("source_text_sha256") != digest
                or review.get("relations") != [relation] or review.get("missing_conditions") != []
                or not isinstance(reasons, list) or not reasons
                or any(not isinstance(reason, str) or not reason.strip() for reason in reasons)):
            raise ValueError("relation_review_binding_mismatch")
        if (relation.get("kind") not in {"repeal", "amend", "replace", "transition"}
                or family(relation.get("source_doc")) != family(source.get("doc_id"))
                or relation.get("quote") != body
                or not isinstance(relation.get("target_doc"), str)
                or not isinstance(relation.get("conditions"), list)
                or any(not isinstance(c, str) or not c or c not in body for c in relation["conditions"])
                or relation.get("effective_date_from_source") is not None):
            raise ValueError("relation_scope_unproven")
        target = relation.get("target_provision")
        if target is not None and (not isinstance(target, str) or not target.startswith(relation["target_doc"] + "::")):
            raise ValueError("relation_target_unproven")
        if relation.get("transition_until") is not None:
            deadline = date.fromisoformat(relation["transition_until"])
            if not re.search(rf"ngày\s+0?{deadline.day}\s+tháng\s+0?{deadline.month}\s+năm\s+{deadline.year}(?!\d)", body, re.I):
                raise ValueError("transition_deadline_absent")
        witnesses = [(sid, source_record_hash(source))]
        for witness in supporting:
            actual = corpus.get(witness.get("chunk_id"))
            if (not actual or actual.get("doc_id") != source.get("doc_id")
                    or actual.get("official_symbol") != source.get("official_symbol")
                    or actual.get("text") != witness.get("text")
                    or hashlib.sha256(actual["text"].encode()).hexdigest() != witness.get("text_sha256")):
                raise ValueError("supporting_source_binding_mismatch")
            _reject_labels(actual)
            witnesses.append((actual["chunk_id"], source_record_hash(actual)))
        # Indirect amendment targets require the reviewed enclosing amendment heading.
        if relation["kind"] == "amend" and not supporting:
            raise ValueError("amendment_heading_required")
        target_match = re.fullmatch(r"(TT|NQ|ND)-(\d+)-(\d{4})-(.+)", relation["target_doc"])
        target_body = "\n".join(corpus[wid]["text"] for wid, _ in witnesses)
        if target_match and relation["target_doc"] != relation["source_doc"]:
            prefix, number, year, issuer = target_match.groups()
            target_symbol = (f"{number}/{year}/{prefix}-{issuer}" if prefix != "NQ"
                             else f"{number}/{year}/{issuer}")
            if _canonical_symbol(target_symbol) not in _canonical_symbol(target_body):
                raise ValueError("relation_target_symbol_absent")
        records.append((sid, json.dumps(relation, ensure_ascii=False, sort_keys=True), tuple(witnesses)))
    if set(report.get("approved_source_ids", [])) != ids or len(report.get("approved_source_ids", [])) != len(ids):
        raise ValueError("approved_relation_set_mismatch")
    return _ReviewedRelationRegistry(tuple(records), rsha, ssha, _REGISTRY_TOKEN)


def _structural_references(text):
    """Literal numeric references only, not semantic intent or inferred scope."""
    references, occupied = set(), []
    for match in re.finditer(r"(?:(?:điểm)\s+([a-zđ])\s+)?khoản\s+(\d+)\s+Điều\s+(\d+)", text, re.I):
        point, clause, article = match.groups()
        references.add((int(article), int(clause), point.casefold() if point else None))
        occupied.append(match.span())
    for match in re.finditer(r"Điều\s+(\d+)", text, re.I):
        if not any(start <= match.start() < end for start, end in occupied):
            references.add((int(match[1]), None, None))
    return references


def _path_reference(value):
    match = re.search(r"::dieu_(\d+)(?:::khoan_(\d+))?(?:::diem_([a-z]+))?", value or "")
    if not match:
        return set()
    article, clause, point = match.groups()
    return {(int(article), int(clause) if clause else None, "đ" if point == "dd" else point)}


def _relation_target_symbol(doc_id):
    match = re.fullmatch(r"(TT|NQ|ND)-(\d+)-(\d{4})-(.+)", doc_id)
    if not match:
        return None
    prefix, number, year, issuer = match.groups()
    return _canonical_symbol(f"{number}/{year}/{issuer}" if prefix == "NQ" else f"{number}/{year}/{prefix}-{issuer}")


def _answer_reviewed_relations(query, as_of, chunks, corpus, registry):
    context = build_temporal_context(query, as_of, [], corpus)
    context["relation_entries"] = []
    context["review_report_sha256"] = registry.review_report_sha256
    context["legal_current_assurance"] = False
    result = {"answer": None, "citations": [], "temporal_trace": context, "status": "unknown"}
    symbols = {_canonical_symbol(m.group()) for m in _SYMBOL.finditer(query)}
    selected = {c.get("chunk_id") for c in chunks if isinstance(c, dict) and c.get("chunk_id") in corpus
                and source_record_hash(c) == source_record_hash(corpus[c["chunk_id"]])}
    queried_refs = _structural_references(query)
    covered_symbols = set()
    if context.get("queried_date"):
        for sid, serialized, witnesses in registry.records:
            source = corpus.get(sid)
            if sid not in selected or not source or (symbols and _canonical_symbol(source.get("official_symbol")) not in symbols):
                continue
            if any(wid not in corpus or source_record_hash(corpus[wid]) != digest for wid, digest in witnesses):
                context["issues"].append({"reason": "reviewed_relation_source_changed", "source_id": sid})
                continue
            relation = json.loads(serialized)
            supported_refs = _path_reference(sid) | _path_reference(relation.get("target_provision"))
            for wid, _ in witnesses:
                witness = corpus[wid]
                supported_refs |= _structural_references(witness["text"])
                for heading in witness.get("heading_chain", []):
                    if isinstance(heading, str):
                        supported_refs |= _structural_references(heading)
            if any(not any(a == ra and (rc is None or c == rc) and (rp is None or p == rp)
                           for a, c, p in supported_refs) for ra, rc, rp in queried_refs):
                context["issues"].append({"reason": "explicit_relation_scope_unproven", "source_id": sid})
                continue
            context["relation_entries"].append(relation)
            covered_symbols.add(_canonical_symbol(source.get("official_symbol")))
            target_symbol = _relation_target_symbol(relation["target_doc"])
            if target_symbol:
                covered_symbols.add(target_symbol)
            for wid, _ in witnesses:
                original = corpus[wid]
                result["citations"].append({"chunk_id": wid, "title": original.get("title"),
                    "official_symbol": original.get("official_symbol"), "page_start": original.get("page_start"),
                    "page_end": original.get("page_end"), "quote": original["text"],
                    "source_body_sha256": hashlib.sha256(original["text"].encode()).hexdigest(),
                    "role": "reviewed_source_relation_only", "applicability_verified": False})
    if symbols - covered_symbols:
        context["issues"].append({"reason": "explicit_relation_document_unproven"})
        context["relation_entries"] = []
        result["citations"] = []
    if context["relation_entries"]:
        result["status"] = "source_relation_only"
        result["answer"] = "\n\n".join(["Nội dung điều khoản nguồn đầy đủ:"] +
            [c["quote"] for c in result["citations"]] +
            ["Đây là quan hệ được ghi trong nguồn đã rà soát; chưa đủ để kết luận tình trạng áp dụng hiện hành của văn bản hoặc điều khoản tại ngày hỏi."])
    else:
        result["answer"] = "Chưa xác minh được quan hệ sửa đổi, bãi bỏ hoặc chuyển tiếp từ nguồn của văn bản được hỏi; cần đối chiếu đầy đủ điều khoản và ngoại lệ."
    return result


def load_reviewed_date_registry(corpus, reportpath, selectionpath, *,
                                expected_report_sha256=None, expected_selection_sha256=None):
    """Load trusted configuration artifacts once, preserving exact file pins.

    Paths/pins must come from release configuration, never user/model payloads.
    A loaded registry cannot be substituted by an LLM-produced dict. Exact
    reviewed roles/targets remain attached to full operative source clauses.
    """
    rb, sb = Path(reportpath).read_bytes(), Path(selectionpath).read_bytes()
    rsha, ssha = hashlib.sha256(rb).hexdigest(), hashlib.sha256(sb).hexdigest()
    if expected_report_sha256 is not None and expected_report_sha256 != rsha:
        raise ValueError("report_file_hash_mismatch")
    if expected_selection_sha256 is not None and expected_selection_sha256 != ssha:
        raise ValueError("selection_file_hash_mismatch")
    report, selection = json.loads(rb), json.loads(sb)
    if (report.get("gate") != "PASS_SOURCE_DATES" or report.get("missing_jobs") != []
            or report.get("job_errors") != [] or not isinstance(selection, list) or not selection
            or report.get("source_count") != len(selection)):
        raise ValueError("source_review_gate_not_passed")
    rows = report.get("rows")
    if not isinstance(rows, list) or len(rows) != len(selection):
        raise ValueError("incomplete_source_reviews")
    reviews = {row.get("id"): row for row in rows}
    if len(reviews) != len(rows):
        raise ValueError("duplicate_source_reviews")
    records, ids = [], set()
    for case in selection:
        source_meta = case["source"]
        sid = source_meta["chunk_id"]
        if sid in ids:
            raise ValueError("duplicate_source_selection")
        ids.add(sid)
        source = corpus.get(sid)
        if not isinstance(source, dict) or not isinstance(source.get("text"), str):
            raise ValueError("missing_reviewed_source")
        _reject_labels(source)
        text = source["text"]
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if (source_meta.get("text") != text or source_meta.get("text_sha256") != digest
                or source.get("chunk_id") != sid or source.get("doc_id") != case.get("document_id")
                or source.get("official_symbol") != case.get("official_symbol")):
            raise ValueError("source_binding_mismatch")
        headings = source.get("heading_chain")
        if (not isinstance(headings, list) or not any(isinstance(h, str) and re.search(
                r"hiệu\s+lực|điều\s+khoản\s+thi\s+hành|tổ\s+chức\s+thực\s+hiện", h, re.I) for h in headings)
                or document_kind(source.get("official_symbol")) is None):
            raise ValueError("own_source_scope_unproven")
        if any(c in text for c in ('"', '“', '”', '«', '»')):
            raise ValueError("quoted_source_scope")
        row = reviews.get(case["id"], {})
        review = row.get("review", {})
        reasons = review.get("reasons")
        expected = case.get("expected_dates")
        if (row.get("approved") is not True or row.get("issues") != []
                or row.get("source_chunk_id") != sid or row.get("source_text_sha256") != digest
                or review.get("id") != case["id"] or review.get("verdict") != "pass"
                or review.get("source_text_sha256") != digest or review.get("missing_conditions") != []
                or not isinstance(reasons, list) or not reasons or any(not isinstance(r, str) or not r.strip() for r in reasons)
                or not isinstance(expected, list) or not expected or review.get("dates") != expected):
            raise ValueError("review_binding_mismatch")
        dates = []
        for item in expected:
            iso, role, target = item.get("date"), item.get("role"), item.get("target")
            if not isinstance(iso, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso) or date.fromisoformat(iso).isoformat() != iso:
                raise ValueError("invalid_reviewed_date")
            if role not in {"general_start", "provision_start"} or not isinstance(target, str):
                raise ValueError("invalid_reviewed_scope")
            if family(target.split("::")[0]) != family(source["doc_id"]):
                raise ValueError("foreign_reviewed_scope")
            if (role == "general_start" and "::" in target) or (role == "provision_start" and "::dieu_" not in target):
                raise ValueError("invalid_reviewed_scope")
            d = date.fromisoformat(iso)
            if not re.search(rf"ngày\s+0?{d.day}\s+tháng\s+0?{d.month}\s+năm\s+{d.year}(?!\d)", text, re.I):
                raise ValueError("reviewed_date_absent_from_source")
            dates.append((iso, role, target))
        if len(set(dates)) != len(dates):
            raise ValueError("duplicate_reviewed_dates")
        path = source.get("article_path", {})
        governing_scope = None
        if isinstance(path, dict):
            article = re.fullmatch(r"Điều\s+(\d+)", str(path.get("article", "")), re.I)
            if article:
                governing_scope = f"::dieu_{int(article[1])}"
                if path.get("clause") is not None:
                    if re.fullmatch(r"\d+", str(path["clause"])):
                        governing_scope += f"::khoan_{int(path['clause'])}"
                    else:
                        governing_scope = None
                if governing_scope and path.get("point") is not None:
                    point = str(path["point"]).casefold().strip()
                    if re.fullmatch(r"[a-zđ]", point):
                        governing_scope += "::diem_" + ("dd" if point == "đ" else point)
                    else:
                        governing_scope = None
        records.append(_ReviewedDateSource(sid, digest, text, source["doc_id"], source["official_symbol"],
                                          tuple(dates), source_record_hash(source), governing_scope))
    if set(report.get("approved_source_ids", [])) != ids or len(report.get("approved_source_ids", [])) != len(ids):
        raise ValueError("approved_source_set_mismatch")
    return _ReviewedDateRegistry(tuple(records), rsha, ssha, _REGISTRY_TOKEN)


def _query_scope(query, explicit_target):
    if explicit_target:
        return explicit_target
    # Pure structural reference parsing, not intent/meaning inference.
    matches = list(re.finditer(r"(?:(?:điểm)\s+([a-zđ])\s+)?khoản\s+(\d+)\s+Điều\s+(\d+)", query, re.I))
    if len(matches) == 1:
        point, paragraph, article = matches[0].groups()
        suffix = f"::dieu_{int(article)}::khoan_{int(paragraph)}"
        if point:
            suffix += "::diem_" + ("dd" if point.casefold() == "đ" else point.casefold())
        return suffix
    article_matches = list(re.finditer(r"Điều\s+(\d+)", query, re.I))
    if not matches and len(article_matches) == 1 and not re.search(r"khoản\s+\d+|điểm\s+[a-zđ]\b", query, re.I):
        return f"::dieu_{int(article_matches[0][1])}"
    if matches or article_matches or re.search(r"khoản\s+\d+|điểm\s+[a-zđ]\b", query, re.I):
        return "ambiguous_explicit_scope"
    return None


def _reviewed_entries(query, context, selected, corpus, registry, explicit_target):
    if not context["queried_date"]:
        return []
    entries, seen = [], set()
    scope = _query_scope(query, explicit_target)
    for seed in selected:
        sid = seed.get("chunk_id")
        if sid not in corpus or source_record_hash(seed) != source_record_hash(corpus[sid]):
            context["issues"].append({"seed_id": sid, "reason": "seed_not_exact_corpus_record"})
            continue
        refs = []
        validity = seed.get("validity")
        if isinstance(validity, dict) and validity.get("effective_date_verified") is True:
            refs = validity.get("source_chunk_ids", [])
            if not isinstance(refs, list):
                refs = []
        overlay = seed.get("temporal_overlay")
        if isinstance(overlay, dict) and overlay.get("pdf_source_date_reviewed") is True:
            if overlay.get("review_report_sha256") != registry.review_report_sha256:
                context["issues"].append({"seed_id": sid, "reason": "overlay_review_hash_mismatch"})
                continue
            if isinstance(overlay.get("source_chunk_id"), str):
                refs = [overlay["source_chunk_id"]]
        for record in registry.records:
            if record.source_id != sid and record.source_id not in refs:
                continue
            if (family(seed.get("doc_id")) != family(record.document_id)
                    or seed.get("official_symbol") != record.official_symbol):
                continue
            source = corpus.get(record.source_id)
            if (not source or source.get("text") != record.full_quote
                    or source.get("chunk_id") != record.source_id
                    or source.get("doc_id") != record.document_id
                    or source.get("official_symbol") != record.official_symbol
                    or source_record_hash(source) != record.source_record_sha256
                    or hashlib.sha256(source["text"].encode()).hexdigest() != record.body_sha256):
                context["issues"].append({"seed_id": sid, "reason": "reviewed_source_body_changed"})
                continue
            chosen = []
            if scope:
                chosen = [item for item in record.dates if item[1] == "provision_start" and (
                    item[2] == scope or (scope.startswith("::") and item[2].endswith(scope)))]
                if (scope == "ambiguous_explicit_scope" and explicit_target is None
                        and record.source_id == sid and record.governing_scope):
                    # A question can name both the effectiveness witness and its
                    # delayed target. Accept only that exact pair of reviewed
                    # structural references, without dropping any extra target.
                    references = _structural_references(query)
                    governing = _path_reference(record.governing_scope)
                    candidates = [item for item in record.dates if item[1] == "provision_start"
                                  and _path_reference(item[2])
                                  and _path_reference(item[2]) != governing
                                  and references == governing | _path_reference(item[2])]
                    if len(candidates) == 1:
                        chosen = candidates
                if (not chosen and explicit_target is None and scope == record.governing_scope
                        and record.source_id == sid):
                    # An exact reference to the reviewed effectiveness clause
                    # locates its document-level date regardless of lead-in wording.
                    # It does not establish that provision's current applicability.
                    chosen = [item for item in record.dates if item[1] == "general_start"]
            else:
                chosen = [item for item in record.dates if item[1] == "general_start"]
            if len(chosen) != 1:
                continue
            begins, role, target = chosen[0]
            key = (record.source_id, begins, target)
            if key in seen:
                continue
            seen.add(key)
            before = context["queried_date"] < begins
            entries.append({"seed_id": sid, "begins_on": begins, "date_role": role, "date_target": target,
                "seed_operative_legal_content": overlay.get("operative_legal_content") if isinstance(overlay, dict) else None,
                "queried_before_start": before, "date_relation": "not_yet_started" if before else "started_by_querydate_date_only",
                "exception_text_flagged": bool(re.search(r"\btrừ\b|chuyển\s+tiếp|ngoại\s+lệ", record.full_quote, re.I)),
                "exception_scope": "unknown", "relation_scope": "unknown", "current_applicability": "unknown",
                "sources": [{"source_id": record.source_id, "title": source.get("title"),
                    "doc_id": record.document_id, "official_symbol": record.official_symbol,
                    "full_text": record.full_quote, "quote": record.full_quote, "start": 0, "end": len(record.full_quote),
                    "page_start": source.get("page_start"), "page_end": source.get("page_end"),
                    "source_body_sha256": record.body_sha256, "review_report_sha256": registry.review_report_sha256,
                    "role": "reviewed_source_start_date_only", "applicability_verified": False}]})
    return entries


def answer_temporal_query(
    query: str, as_of: str, chunks: list, corpus: dict,
    events: list[dict] | None = None, coverage_complete: bool = False,
    *, provision_id: str | None = None, reviewed_dates=None, reviewed_relations=None,
) -> dict:
    """Answer strict general-date questions from admitted original witnesses.

    Ordinary messages return not_handled for the caller's normal chat flow.
    Result citations identify source chunks; they do not invent a production
    source_verdict. Event resolution requires an explicit caller-supplied exact
    provision ID and remains in trace; this wrapper never maps intent to law.
    """
    result = {"answer": None, "citations": [], "temporal_trace": {}, "status": "not_handled"}
    if reviewed_relations is not None and (not isinstance(reviewed_relations, _ReviewedRelationRegistry) or reviewed_relations.token is not _REGISTRY_TOKEN):
        raise ValueError("trusted_relation_registry_required")
    if isinstance(query, str) and _RELATION_QUESTION.search(query) and _SYMBOL.search(query):
        if reviewed_relations is not None:
            return _answer_reviewed_relations(query, as_of, chunks, corpus, reviewed_relations)
    if not isinstance(query, str) or not _QUESTION.search(query):
        return result
    if reviewed_dates is not None and (not isinstance(reviewed_dates, _ReviewedDateRegistry) or reviewed_dates.token is not _REGISTRY_TOKEN):
        raise ValueError("trusted_registry_required")
    symbols = {_canonical_symbol(m.group()) for m in _SYMBOL.finditer(query)}
    selected = [chunk for chunk in chunks if isinstance(chunk, dict) and (
        not symbols or _canonical_symbol(chunk.get("official_symbol", "")) in symbols)]
    available = {_canonical_symbol(chunk.get("official_symbol", "")) for chunk in selected}
    missing_document = bool(symbols - available)
    context = build_temporal_context(query, as_of, [] if missing_document else selected, corpus)
    if missing_document:
        context["issues"].append({"reason": "explicit_document_has_no_matching_source"})
    if reviewed_dates is not None and not missing_document:
        context["entries"] = _reviewed_entries(query, context, selected, corpus, reviewed_dates, provision_id)
        context["review_report_sha256"] = reviewed_dates.review_report_sha256
    if events:
        if provision_id and context["queried_date"]:
            context["event_resolution"] = resolve_temporal_validity(
                provision_id, context["queried_date"], events, corpus,
                coverage_complete=coverage_complete)
        else:
            context["event_resolution"] = {"status": "unknown", "reason": "exact_provision_target_required"}
    result["temporal_trace"] = context
    if not context["entries"]:
        result["status"] = "unknown"
        result["answer"] = (
            "Chưa xác minh được mốc hiệu lực từ nguồn của văn bản được hỏi. "
            "Cần đối chiếu điều khoản hiệu lực, ngoại lệ và các văn bản sửa đổi hoặc bãi bỏ liên quan."
        )
        return result
    paragraphs = []
    cited = set()
    for entry in context["entries"]:
        for source in entry["sources"]:
            sid = source["source_id"]
            if sid in cited:
                continue
            cited.add(sid)
            label = source["official_symbol"] or source["doc_id"]
            scope_label = "mốc cho điều, khoản được hỏi" if entry.get("date_role") == "provision_start" else "mốc chung"
            paragraphs.append(f"Theo điều khoản hiệu lực của {label}, {scope_label} bắt đầu là {entry['begins_on']}.")
            paragraphs.append("Nội dung nguồn đầy đủ:\n" + source["full_text"])
            if entry["queried_before_start"]:
                paragraphs.append(
                    f"Ngày hỏi {context['queried_date']} nằm trước mốc hiệu lực chung này; "
                    "ngoại lệ của từng điều, khoản cần được đối chiếu riêng."
                )
            result["citations"].append({
                "chunk_id": sid, "title": source["title"],
                "official_symbol": source["official_symbol"],
                "page_start": source["page_start"], "page_end": source["page_end"],
                "quote": source["full_text"], "role": "general_effective_date_provenance_only",
                "source_body_sha256": source["source_body_sha256"],
                "applicability_verified": False,
            })
    paragraphs.append(
        "Mốc chung này chưa đủ để kết luận điều, khoản cụ thể đang áp dụng tại ngày hỏi. "
        "Cần xác minh các ngoại lệ, điều khoản chuyển tiếp và những sửa đổi hoặc bãi bỏ có hiệu lực sau đó."
    )
    result["answer"] = "\n\n".join(paragraphs)
    result["status"] = "date_only"
    return result
