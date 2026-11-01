"""Deterministically select and bind the next source-grounded question wave."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from typing import Any


class Next50Error(ValueError):
    pass


RUNTIME_QUERY_REVISIONS = {
    "train_v1_0003": "Trước ngày 15 tháng 01 hằng năm, báo cáo danh sách xe hết niên hạn được gửi cho những cơ quan nào, theo hình thức nào?",
    "train_v1_0004": "Khi bị tạm đình chỉ hoặc thu hồi giấy chứng nhận, hoạt động kiểm định nào phải ngừng và giấy tờ nào phải nộp lại?",
    "train_v1_0005": "Ở địa phương, những hoạt động nào về kiểm định thuộc nội dung quản lý, thanh tra, kiểm tra và xử lý theo thẩm quyền?",
    "train_v1_0007": "Việc phối hợp với cơ quan quản lý nhà nước có thẩm quyền được thực hiện để làm gì trong hoạt động kiểm định?",
    "train_v1_0011": "Các khoản thu và nghĩa vụ với ngân sách nhà nước được quy định ra sao đối với hoạt động kiểm định?",
    "train_v1_0012": "Những quy định nào cần được tuyên truyền, phổ biến cho các tổ chức, cá nhân có liên quan tại địa phương?",
    "train_v1_0019": "Danh sách nào phải được công bố trên trang thông tin điện tử của Cục Đăng kiểm Việt Nam?",
    "train_v1_0023": "Khi tiếp nhận hồ sơ đề nghị cấp mới hoặc cấp lại giấy chứng nhận, việc kiểm tra, đánh giá cơ sở đăng kiểm có thể được hỗ trợ theo cách nào?",
    "train_v1_0024": "Các chương trình và hoạt động chuyên môn nào cần được thực hiện theo kế hoạch?",
    "train_v1_0026": "Trong thời gian cơ sở đăng kiểm tạm ngừng hoặc tạm đình chỉ hoạt động kiểm định, bộ phận công việc nào cần được duy trì và ngoại lệ là gì?",
    "train_v1_0029": "Danh sách xe hết niên hạn và kết quả kiểm định khí thải nào được tập hợp định kỳ, rồi thông báo cho những cơ quan nào?",
    "train_v1_0034": "Theo khoản 10 Điều 22, việc đánh giá sự phù hợp áp dụng cho cơ sở nào, theo quy chuẩn nào và thông tin được công bố ở đâu?",
    "train_v1_0036": "Kết quả kiểm tra, đánh giá sự phù hợp được sử dụng để thực hiện thủ tục nào?",
    "train_v1_0037": "Quy trình và hướng dẫn nội bộ cần được ban hành nhằm thực hiện đầy đủ những nội dung kiểm tra nào?",
    "train_v1_0040": "Nội dung nào được nêu về việc tham dự tập huấn nghiệp vụ quản lý hoạt động kiểm định?",
    "train_v1_0043": "Khi giấy chứng nhận kiểm định hoặc tem kiểm định không có hiệu lực, thông báo thu hồi phải gửi cho ai và cảnh báo được cập nhật ở đâu?",
    "train_v1_0049": "Các hoạt động đầu tư, kinh doanh, nghiên cứu và đào tạo nào được khuyến khích trong lĩnh vực đường bộ?",
    "train_v1_0061": "Khi nhận đề nghị của Sở Giao thông vận tải, việc kiểm tra, đánh giá cơ sở đăng kiểm căn cứ vào yêu cầu kỹ thuật nào?",
    "train_v1_0078": "Các loại hình vận tải và giải pháp giao thông nào được ưu tiên phát triển?",
}


def make_parent_row(author_row: dict[str, Any], question_id: str,
                    author_manifest_sha256: str) -> dict[str, Any]:
    """Create a derived parent without losing the immutable author-row identity."""
    if not isinstance(author_row.get("id"), str) or not author_row["id"].strip():
        raise Next50Error("author_question_id_missing")
    if (not isinstance(author_manifest_sha256, str) or len(author_manifest_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in author_manifest_sha256)):
        raise Next50Error("author_manifest_hash_invalid")
    result = json.loads(json.dumps(author_row, ensure_ascii=False))
    result["id"] = question_id
    result["source_author_question_id"] = author_row["id"]
    result["source_author_manifest_sha256"] = author_manifest_sha256
    result["dataset_status"] = "source_checked_next50_candidate; train eligibility is assigned only by controller gates"
    return result


def revise_query_for_runtime(author_row: dict[str, Any]) -> dict[str, Any]:
    """Return the authored query or a narrowly scoped subject-safe derivative."""
    author_id = author_row.get("source_author_question_id", author_row.get("id"))
    original = author_row.get("query")
    if not isinstance(original, str):
        raise Next50Error("author_query_missing")
    revised = RUNTIME_QUERY_REVISIONS.get(str(author_id))
    if revised is None or revised == original:
        return {"query": original, "revision": None}
    return {
        "query": revised,
        "revision": {
            "kind": "runtime_visible_scope_rewrite-v1",
            "original_query": original,
            "reason": "The source passage is a list item with an implied heading subject; the question is rewritten to ask only what the runtime-visible passage states.",
            "reviewer": "Codex /root",
        },
    }


def _hash(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _normalized_source_text(text: str) -> str:
    text = re.sub(r"<!--\s*tc_page:[\s\S]*?-->", " ", text, flags=re.IGNORECASE)
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def match_source_fragments(source_text: str, unit_text: str) -> dict[str, Any] | None:
    """Match exact normalized unit blocks in order, allowing omitted sibling points.

    Corpus chunks may prepend a legal clause heading to a single point. In the
    source Markdown, sibling points sit between that heading and the selected
    point. The exact serialized chunk is therefore not contiguous, although
    each component remains source-verifiable.
    """
    source = _normalized_source_text(source_text)
    blocks = [_normalized_source_text(block) for block in re.split(r"\n\s*\n", unit_text)]
    blocks = [block for block in blocks if block]
    if not blocks:
        return None
    cursor = 0
    positions = []
    for block in blocks:
        offset = source.find(block, cursor)
        if offset < 0:
            return None
        positions.append({"start": offset, "end": offset + len(block),
                          "sha256": hashlib.sha256(block.encode("utf-8")).hexdigest()})
        cursor = offset + len(block)
    if len(blocks) == 1 and positions[0]["start"] == 0:
        return {"mode": "exact_normalized", "fragments": positions}
    return {"mode": "ordered_fragments", "fragments": positions}


def ensure_positive_source_disjoint(current_rows: list[dict[str, Any]],
                                    new_rows: list[dict[str, Any]]) -> dict[str, int]:
    """Reject repeated positive source units or normalized passage content."""
    def positives(rows: list[dict[str, Any]]) -> tuple[set[str], set[str]]:
        ids: set[str] = set()
        passages: set[str] = set()
        for row in rows:
            for candidate in row.get("candidates", []):
                if not isinstance(candidate, dict) or candidate.get("label") != "positive":
                    continue
                unit_id = candidate.get("source_unit_id")
                passage = candidate.get("passage")
                if isinstance(unit_id, str) and unit_id:
                    ids.add(unit_id)
                if isinstance(passage, str) and passage.strip():
                    passages.add(_normalized_source_text(passage))
        return ids, passages

    old_ids, old_passages = positives(current_rows)
    new_ids, new_passages = positives(new_rows)
    id_overlap = old_ids & new_ids
    passage_overlap = old_passages & new_passages
    if id_overlap or passage_overlap:
        raise Next50Error(
            f"positive_source_reused:unit_ids={len(id_overlap)}:passages={len(passage_overlap)}"
        )
    return {"source_unit_overlap_count": 0, "positive_passage_overlap_count": 0}


def _single_fact(row: dict[str, Any]) -> bool:
    facts = row.get("required_facts")
    return isinstance(facts, list) and len(facts) == 1


def _doc(row: dict[str, Any]) -> str:
    candidates = [c for c in row.get("candidates", []) if c.get("label") == "positive"]
    return str(candidates[0].get("doc_id", "")) if candidates else ""


def _article(row: dict[str, Any]) -> int | None:
    families = row.get("canonical_families") or []
    if len(families) != 1:
        return None
    tail = str(families[0]).rsplit("::dieu_", 1)
    return int(tail[1]) if len(tail) == 2 and tail[1].isdigit() else None


def select_next50(author_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Select a source-balanced 50: all non-ND166 eligible rows plus 32 ND166 rows.

    The selection is deterministic and covers all four admitted instruments.
    ND-166 rows are spread over seven distinct articles rather than sampled by
    question-file order. Point d/đ is deliberately excluded for separate manual
    review; the next50 authoring wave must not silently decide legal locators.
    """
    eligible: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in author_rows:
        if not isinstance(row, dict) or not _single_fact(row):
            continue
        positive = [c for c in row.get("candidates", []) if c.get("label") == "positive"]
        if len(positive) != 1:
            continue
        loc = str(positive[0].get("chunk_id", "")).split("::")
        if any(part in {"diem_d", "diem_dd"} for part in loc):
            continue
        eligible[_doc(row)].append(row)

    quotas = {
        "LAW-TTATGTDB-2024-P2": 12,
        "TT-11-2024-BGTVT": 4,
        "LAW-DUONGBO-2024": 2,
    }
    selected: list[dict[str, Any]] = []
    for doc, quota in quotas.items():
        rows = sorted(eligible.get(doc, []), key=lambda r: r["id"])
        if len(rows) < quota:
            raise Next50Error(f"eligible_source_rows_below_quota:{doc}:{len(rows)}:{quota}")
        selected.extend(rows[:quota])

    article_quotas = {3: 5, 11: 5, 13: 2, 22: 5, 24: 4, 26: 6, 27: 5}
    nd_rows = [row for row in eligible.get("ND-166-2024", [])
               if _article(row) in article_quotas]
    by_article: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in nd_rows:
        by_article[_article(row)].append(row)  # type: ignore[index]
    for article, quota in article_quotas.items():
        rows = sorted(by_article.get(article, []), key=lambda r: r["id"])
        if len(rows) < quota:
            raise Next50Error(f"eligible_article_rows_below_quota:{article}:{len(rows)}:{quota}")
        selected.extend(rows[:quota])

    if len(selected) != 50 or len({row["id"] for row in selected}) != 50:
        raise Next50Error("selection_not_exactly_50_unique_questions")
    source_unit_ids = [
        fact.get("source_unit_ids", [None])[0]
        for row in selected for fact in row["required_facts"]
    ]
    if any(not isinstance(item, str) for item in source_unit_ids) or len(set(source_unit_ids)) != 50:
        raise Next50Error("selected_source_units_missing_or_reused")
    return selected


def build_exact_split_witnesses(
    source_units: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    components: list[dict[str, Any]],
    protected: dict[str, Any],
    *,
    parent_hashes: dict[str, str],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Create new, exact per-chunk TRAIN witnesses from pinned source records.

    Admission booleans alone are not witnesses. Every row must agree across the
    source unit, split decision, relation component and protected-scope audit.
    """
    for name, digest in parent_hashes.items():
        if (not isinstance(name, str) or not name
                or not isinstance(digest, str) or len(digest) != 64
                or any(ch not in "0123456789abcdef" for ch in digest)):
            raise Next50Error("parent_hash_invalid")
    decision_by_unit = {r.get("source_unit_id"): r for r in decisions}
    component_by_group = {r.get("source_group_id"): r for r in components}
    if len(decision_by_unit) != len(decisions) or len(component_by_group) != len(components):
        raise Next50Error("split_parent_identity_duplicate")
    if (protected.get("admitted_component_gold_overlap_count") != 0
            or protected.get("all_train_components_have_no_validation_or_test_conflict") is not True):
        raise Next50Error("protected_scope_or_holdout_conflict")

    witness_rows = []
    group_splits: dict[str, str] = {}
    for unit in source_units:
        unit_id = unit.get("source_unit_id")
        decision = decision_by_unit.get(unit_id)
        if not isinstance(decision, dict):
            raise Next50Error(f"exact_split_decision_missing:{unit_id}")
        group = decision.get("new_source_group_id")
        component = component_by_group.get(group)
        exact = (
            unit.get("train_admitted") is True
            and unit.get("source_review_state") == "verified"
            and decision.get("train_admitted") is True
            and decision.get("decision") == "train_admitted"
            and decision.get("proposed_split") == "train"
            and decision.get("blockers") == []
            and decision.get("body_sha256") == unit.get("body_sha256")
            and decision.get("canonical_family") == unit.get("canonical_family")
            and unit.get("chunk_id") in decision.get("chunk_ids", [])
            and isinstance(component, dict)
            and component.get("train_admitted") is True
            and component.get("protected_family_overlap_count") == 0
            and "train" in component.get("prior_split_history", [])
            and unit_id in component.get("source_unit_ids", [])
            and unit.get("chunk_id") in component.get("chunk_ids", [])
        )
        if not exact:
            raise Next50Error(f"source_split_component_identity_mismatch:{unit_id}")
        if not isinstance(group, str) or not group:
            raise Next50Error(f"train_source_group_missing:{unit_id}")
        group_splits[group] = "train"
        witness = {
            "schema": "question-pool-next50-exact-split-witness-v1",
            "source_unit_id": unit_id,
            "body_sha256": unit["body_sha256"],
            "chunk_id": unit["chunk_id"],
            "source_content_hash": unit["source_content_hash"],
            "canonical_family": unit["canonical_family"],
            "source_group_id": group,
            "component_id": group,
            "split": "train",
            "train_admitted": True,
            "parent_decision_sha256": _hash(decision),
            "parent_component_sha256": _hash(component),
            "parent_hashes": dict(sorted(parent_hashes.items())),
        }
        witness["witness_sha256"] = _hash(witness)
        witness_rows.append(witness)
    assignment = {
        "schema": "question-pool-next50-source-group-split-v1",
        "source_groups": [{"source_group_id": group, "split": split,
                           "component_sha256": _hash(component_by_group[group])}
                          for group, split in sorted(group_splits.items())],
        "parent_hashes": dict(sorted(parent_hashes.items())),
        "protected_scope": "PASS_ZERO_GOLD_OVERLAP_AND_NO_VAL_TEST_CONFLICT",
    }
    assignment["assignment_sha256"] = _hash(assignment)
    return assignment, witness_rows
