"""Semantic proposition/answer-unit inventory for amendment source editions."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any, Iterable


TOPIC_RULES = (
    ("sanctions", ("xử phạt", "phạt tiền", "trừ điểm", "tước quyền")),
    ("fees_finance", ("lệ phí", "mức thu", "phí ", "ngân sách")),
    ("inspection_technical", ("kiểm định", "đăng kiểm", "khí thải", "an toàn kỹ thuật")),
    ("licensing_training", ("giấy phép lái xe", "sát hạch", "đào tạo lái xe")),
    ("procedures_documents", ("hồ sơ", "thủ tục", "cấp đổi", "đăng ký xe", "chứng nhận")),
    ("transport_business", ("kinh doanh vận tải", "phù hiệu", "vận tải hành khách", "vận tải hàng")),
    ("infrastructure_safety", ("đường bộ", "kết cấu hạ tầng", "tổ chức giao thông", "an toàn giao thông")),
    ("validity_amendment", ("sửa đổi", "bổ sung", "bãi bỏ", "hiệu lực", "chuyển tiếp")),
    ("state_management", ("quản lý nhà nước", "trách nhiệm", "thẩm quyền", "cơ quan")),
)


def allocate_article_first(articles: Iterable[dict[str, Any]], budget: int) -> list[dict[str, Any]]:
    """Give every useful article one query, then spend extras by complexity."""
    rows = [dict(row, allocated_queries=0, allocation_reason=[]) for row in articles]
    if budget < len(rows):
        return rows
    for row in rows:
        row["allocated_queries"] = 1
        row["allocation_reason"].append("article_first")
    remaining = budget - len(rows)
    ranked = sorted(rows, key=lambda x: (-x.get("complexity_total", 0),
                                         -x.get("answer_units", 0), x["article_family"]))
    cursor = 0
    while remaining and ranked:
        row = ranked[cursor % len(ranked)]
        row["allocated_queries"] += 1
        row["allocation_reason"].append("complexity_priority")
        remaining -= 1
        cursor += 1
    return sorted(rows, key=lambda x: x["article_family"])


def _instrument(doc_id: str) -> str:
    return re.sub(r"-PART\d+$", "", doc_id, flags=re.I)


def _locator(chunk_id: str) -> str:
    return re.sub(r"::\d+$", "", chunk_id)


def _article_family(chunk_id: str) -> str | None:
    match = re.match(r"^(.*?)::dieu_([^:]+)", chunk_id)
    return f"{match.group(1)}::dieu_{match.group(2)}" if match else None


def _is_form(chunk: dict[str, Any]) -> bool:
    heading = " ".join(chunk.get("heading_chain") or []).lower()
    text = str(chunk.get("text") or "").lower()
    path = chunk.get("article_path") or {}
    return bool(path.get("appendix") or "phụ lục" in heading or "mẫu số" in heading
                or "[cần điền thông tin]" in text or "::phu_luc" in chunk.get("chunk_id", ""))


def _topic(text: str) -> str:
    lowered = text.lower()
    scores = [(sum(lowered.count(term) for term in terms), topic) for topic, terms in TOPIC_RULES]
    score, topic = max(scores, key=lambda x: x[0])
    return topic if score else "other_normative"


def _complexity(text: str) -> tuple[int, list[str]]:
    lowered = text.lower()
    flags = []
    rules = {
        "condition_or_exception": ("nếu ", "trừ trường hợp", "trường hợp", "khi "),
        "numeric_threshold": ("%", " đồng", " ngày", " tháng", " năm"),
        "cross_reference": ("theo quy định tại", "điều này", "khoản ", "điểm "),
        "amendment_or_validity": ("sửa đổi", "bổ sung", "bãi bỏ", "hiệu lực", "chuyển tiếp"),
        "enumeration": ("bao gồm", "gồm:", ";"),
    }
    for name, markers in rules.items():
        if any(marker in lowered for marker in markers):
            flags.append(name)
    return len(flags), flags


def inventory_coverage(chunks: Iterable[dict[str, Any]]) -> dict[str, Any]:
    rows = list(chunks)
    # One unit per legal locator, irrespective of how many chunks repeat it.
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[_locator(row["chunk_id"])].append(row)
    units = []
    appendix_units = []
    article_units: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for locator, members in sorted(grouped.items()):
        row = members[0]
        text = max((str(x.get("text") or "") for x in members), key=len, default="")
        record = {
            "unit_id": locator, "instrument": _instrument(row["doc_id"]),
            "source_files": sorted({x["doc_id"] for x in members}),
            "article_family": _article_family(row["chunk_id"]), "text": text,
            "duplicate_chunk_members": len(members),
        }
        if _is_form(row):
            record["disposition"] = "appendix_or_form_excluded_from_normative_quota"
            appendix_units.append(record)
            continue
        if not record["article_family"]:
            record["disposition"] = "non_article_context_not_a_normative_answer_unit"
            appendix_units.append(record)
            continue
        score, flags = _complexity(text)
        record.update(topic=_topic(" ".join(row.get("heading_chain") or []) + " " + text),
                      complexity_score=score, complexity_flags=flags,
                      disposition="normative_answer_unit")
        units.append(record)
        article_units[record["article_family"]].append(record)

    article_rows = []
    for family, members in sorted(article_units.items()):
        topics = Counter(x["topic"] for x in members)
        complexity = sum(x["complexity_score"] for x in members)
        article_rows.append({
            "article_family": family, "instrument": members[0]["instrument"],
            "answer_units": len(members), "primary_topic": topics.most_common(1)[0][0],
            "topic_counts": dict(topics), "complexity_total": complexity,
            "article_first_minimum": 1,
            "recommended_query_variants": len(members) + sum(x["complexity_score"] >= 2 for x in members),
        })
    summary = {
        "source_files": len({x["doc_id"] for x in rows}),
        "instruments": len({_instrument(x["doc_id"]) for x in rows}),
        "normative_answer_units": len(units),
        "appendix_form_units": sum(x["disposition"].startswith("appendix") for x in appendix_units),
        "non_article_context_units": sum(x["disposition"].startswith("non_article") for x in appendix_units),
        "useful_articles": len(article_rows),
        "article_first_minimum_queries": len(article_rows),
        "recommended_query_variants": sum(x["recommended_query_variants"] for x in article_rows),
        "topic_answer_units": dict(Counter(x["topic"] for x in units)),
    }
    return {"summary": summary, "units": units, "articles": article_rows,
            "excluded_units": appendix_units}
