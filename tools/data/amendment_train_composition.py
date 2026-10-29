"""Create-only legal target composition and affected relation rejudge."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Iterable

from tools.data.amendment_train_labels import extract_article


def text_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _collapse(value: str) -> str:
    return " ".join(value.split())


def _extract_clauses(value: str, clauses: Iterable[int]) -> dict[str, str]:
    wanted = tuple(str(number) for number in clauses)
    positions = [(match.group(1), match.start()) for match in
                 re.finditer(r"(?m)^\s*[“\"]?(\d+)\.\s", value)
                 if match.group(1) in wanted]
    if tuple(number for number, _ in positions) != wanted:
        raise ValueError("source_clause_set_mismatch")
    result = {}
    for index, (number, start) in enumerate(positions):
        end = positions[index + 1][1] if index + 1 < len(positions) else len(value)
        text = _collapse(value[start:end]).strip().lstrip("“\"").rstrip()
        if index + 1 == len(positions):
            text = re.sub(r"[”\"]\.\s*$", "", text).strip()
        result[number] = text
    return result


def compose_target_edition(
    target_text: str,
    operative_quote: str,
    *,
    article: int = 12,
    clauses: tuple[int, ...] = (10, 11, 12),
) -> dict[str, Any]:
    article_text = extract_article(target_text, article)
    existing = {match.group(1) for match in re.finditer(r"(?m)^\s*(\d+)\.\s", article_text)}
    for clause in clauses:
        if str(clause) in existing:
            raise ValueError(f"target_clause_already_exists:{clause}")
    if str(clauses[0] - 1) not in existing:
        raise ValueError(f"target_predecessor_missing:{clauses[0] - 1}")
    expected_instruction = f"Bổ sung khoản {clauses[0]}, khoản {clauses[1]}, khoản {clauses[2]} vào sau khoản {clauses[0] - 1}"
    if _collapse(expected_instruction) not in _collapse(operative_quote):
        raise ValueError("source_insertion_instruction_mismatch")
    extracted = _extract_clauses(operative_quote, clauses)
    next_heading = re.search(rf"(?m)^Điều\s+{article + 1}\.\s", target_text)
    if not next_heading:
        raise ValueError(f"next_article_missing:{article + 1}")
    insertion = "\n".join(extracted[str(number)] for number in clauses) + "\n\n"
    composed = target_text[:next_heading.start()].rstrip() + "\n" + insertion + target_text[next_heading.start():]
    for number in clauses:
        if len(re.findall(rf"(?m)^\s*{number}\.\s", extract_article(composed, article))) != 1:
            raise ValueError(f"composed_clause_not_unique:{number}")
    return {
        "gate": "PASS_TARGET_COMPOSITION",
        "passed": True,
        "article": article,
        "insert_after_clause": clauses[0] - 1,
        "clauses": extracted,
        "operative_quote_sha256": text_sha256(operative_quote),
        "original_target_sha256": text_sha256(target_text),
        "composed_target_sha256": text_sha256(composed),
        "composed_text": composed,
    }


def rejudge_relation_edges(
    edges: list[dict[str, Any]],
    *,
    composed_text: str,
    target_revision_sha256: str,
    target_revision_text_sha256: str | None = None,
    source_pdf_sha256: str,
    source_image_sha256: str,
) -> dict[str, Any]:
    issues: list[str] = []
    expected_targets = {"Điều12/khoản10", "Điều12/khoản11", "Điều12/khoản12"}
    found_targets = set()
    quotes = set()
    article = extract_article(composed_text, 12)
    clause_texts = _extract_clauses(article, (10, 11, 12))
    relations = []
    for edge in edges:
        edge_id = str(edge.get("edge_id"))
        targets = edge.get("target_provisions") or []
        if len(targets) == 1:
            found_targets.add(targets[0])
        else:
            issues.append(f"target_not_atomic:{edge_id}")
        quote = edge.get("operative_quote")
        if not isinstance(quote, str) or text_sha256(quote) != edge.get("operative_quote_sha256"):
            issues.append(f"operative_quote_hash_mismatch:{edge_id}")
        else:
            quotes.add(edge["operative_quote_sha256"])
        evidence = edge.get("evidence") or {}
        if evidence.get("snapshot_sha256") != source_pdf_sha256:
            issues.append(f"source_pdf_hash_mismatch:{edge_id}")
        images = evidence.get("reviewed_images") or []
        if not any(image.get("physical_page") == 5 and image.get("sha256") == source_image_sha256 for image in images):
            issues.append(f"source_image_binding_mismatch:{edge_id}")
        if edge.get("source_binding_status") != "verified":
            issues.append(f"source_binding_not_verified:{edge_id}")
        if edge.get("split") != "quarantine" or edge.get("admitted") is not False:
            issues.append(f"edge_not_quarantined:{edge_id}")
        clause_match = re.search(r"khoản(10|11|12)$", targets[0] if len(targets) == 1 else "")
        clause = clause_match.group(1) if clause_match else None
        target_quote = clause_texts.get(clause, "")
        relations.append({
            "edge_id": edge_id,
            "target_doc": "ND-151-2024",
            "target_provision": targets[0] if len(targets) == 1 else None,
            "target_edition_sha256": target_revision_sha256,
            "target_quote": target_quote,
            "target_quote_sha256": text_sha256(target_quote) if target_quote else None,
            "target_canonical_verified": bool(target_quote),
            "prior_verdict_invalidated": True,
            "reviewer": "Codex deterministic source-bound composition",
            "review_provenance": "ND236 official PDF page5 plus accepted ND151 revision",
            "split": "quarantine",
            "admitted": False,
        })
    if len(edges) != 3:
        issues.append("affected_relation_count_mismatch")
    if found_targets != expected_targets:
        issues.append("affected_target_set_mismatch")
    if len(quotes) != 1:
        issues.append("operative_quotes_not_identical")
    expected_text_hash = target_revision_text_sha256 or target_revision_sha256
    if text_sha256(composed_text) != expected_text_hash:
        issues.append("target_revision_hash_mismatch")
    gate = "PASS_AFFECTED_RELATION_REJUDGE" if not issues else "STOP_NOT_MET_RELATION_TARGET_COMPOSITION"
    return {
        "schema": "amendment-target-composition-rejudge-v1",
        "gate": gate,
        "passed": not issues,
        "relations_rejudged": len(relations) if not issues else 0,
        "issues": sorted(set(issues)),
        "target_revision_sha256": target_revision_sha256,
        "target_revision_text_sha256": expected_text_hash,
        "source_pdf_sha256": source_pdf_sha256,
        "source_image_sha256": source_image_sha256,
        "relations": relations,
        "train_admitted": 0,
    }
