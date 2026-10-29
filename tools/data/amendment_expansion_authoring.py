"""Fail-closed authoring contract for a bounded reranker expansion pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from tools.data.amendment_train_labels import audit_pair_rows, fact_revision


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
LABELS = {"positive", "partial", "negative", "unlabeled"}
SAFE_PILOT_CAP = 12
MIN_MEANINGFUL_PILOT = 8


def recommend_pilot_slots(taxonomy: dict[str, Any]) -> dict[str, Any]:
    """Select at most twelve distinct taxonomy cells; never author before freeze."""
    if taxonomy.get("status") != "frozen":
        return {
            "gate": "STOP_NOT_MET_TAXONOMY_FREEZE", "passed": False,
            "safe_pilot_size": 0, "post_freeze_safe_cap": SAFE_PILOT_CAP,
            "selected_cells": [], "reason": "taxonomy_not_frozen",
        }
    cells = taxonomy.get("cells") or []
    unique: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for cell in cells:
        key = tuple(str(cell.get(field) or "") for field in ("topic", "intent", "style", "split"))
        if all(key) and cell.get("eligible_source_groups"):
            unique.setdefault(key, cell)
    # Round-robin topics prevents a large topic from consuming a small pilot.
    ordered = sorted(unique.values(), key=lambda row: (
        row["style"], row["intent"], row["topic"], row["split"]))
    by_topic: dict[str, list[dict[str, Any]]] = {}
    for cell in ordered:
        by_topic.setdefault(cell["topic"], []).append(cell)
    selected = []
    while len(selected) < SAFE_PILOT_CAP and any(by_topic.values()):
        for topic in sorted(by_topic):
            if by_topic[topic] and len(selected) < SAFE_PILOT_CAP:
                selected.append(by_topic[topic].pop(0))
    passed = len(selected) >= MIN_MEANINGFUL_PILOT
    return {
        "gate": "PASS_PILOT_PLAN" if passed else "STOP_NOT_MET_PILOT_DIVERSITY",
        "passed": passed, "safe_pilot_size": len(selected) if passed else 0,
        "post_freeze_safe_cap": SAFE_PILOT_CAP,
        "selected_cells": selected if passed else [],
        "available_distinct_cells": len(unique),
        "selection_policy": "topic-round-robin over unique topic/intent/style/split cells; cap12",
    }


def _provenance_complete(value: Any, required: tuple[str, ...]) -> bool:
    return isinstance(value, dict) and all(isinstance(value.get(key), str) and value[key].strip()
                                           for key in required)


def validate_authoring_samples(
    rows: list[dict[str, Any]], taxonomy: dict[str, Any], tokenizer: Any, *,
    tokenizer_sha256: str, expected_tokenizer_sha256: str,
) -> dict[str, Any]:
    plan = recommend_pilot_slots(taxonomy)
    global_issues = []
    if not plan["passed"]:
        global_issues.append("taxonomy_not_ready")
    if not SHA256_RE.fullmatch(str(tokenizer_sha256)) or tokenizer_sha256 != expected_tokenizer_sha256:
        global_issues.append("tokenizer_hash_mismatch")
    cells = {(cell.get("topic"), cell.get("intent"), cell.get("style"), cell.get("split")):
             set(cell.get("eligible_source_groups") or []) for cell in taxonomy.get("cells") or []}
    row_issues = []
    seen = set()
    for row in rows:
        issues = []
        query_id = row.get("id")
        if not isinstance(query_id, str) or not query_id.strip() or query_id in seen:
            issues.append("sample_id_missing_or_duplicate")
        seen.add(query_id)
        if not isinstance(row.get("query"), str) or not row["query"].strip():
            issues.append("natural_query_missing")
        cell_key = tuple(row.get(field) for field in ("topic", "intent", "style", "split"))
        allowed_groups = cells.get(cell_key)
        if allowed_groups is None:
            issues.append("taxonomy_cell_not_frozen")
        facts = row.get("required_facts")
        if not isinstance(facts, list) or not facts:
            facts = []
            issues.append("required_facts_missing")
        elif any(not isinstance(fact, dict) or not isinstance(fact.get("fact"), str)
                 or not fact["fact"].strip() or not isinstance(fact.get("quote"), str)
                 or not fact["quote"] for fact in facts):
            issues.append("required_fact_contract_invalid")
        revision = fact_revision(facts)
        if row.get("fact_revision_sha256") != revision:
            issues.append("fact_revision_mismatch")
        if not _provenance_complete(row.get("authoring_provenance"),
                                    ("author", "method", "taxonomy_version")):
            issues.append("authoring_provenance_incomplete")
        if row.get("train_admitted") is not False:
            issues.append("pilot_must_not_be_train_admitted")

        supported_positive = set()
        visible_positive_quotes = set()
        negative_content = set()
        for candidate in row.get("candidates") or []:
            label = candidate.get("label")
            supported = candidate.get("supported_fact_indexes")
            if label not in LABELS:
                issues.append("candidate_label_invalid")
                continue
            if not isinstance(supported, list) or any(type(index) is not int or index < 0 or index >= len(facts)
                                                      for index in supported):
                issues.append("supported_fact_indexes_invalid")
                supported = []
            passage = candidate.get("passage")
            if not isinstance(passage, str) or not passage.strip():
                issues.append("candidate_passage_missing")
                passage = ""
            locator = candidate.get("canonical_locator")
            if not isinstance(locator, dict) or not all(locator.get(key) not in (None, "")
                                                        for key in ("doc_id", "article", "page", "source_url")):
                issues.append("canonical_locator_incomplete")
            source = candidate.get("source")
            if (not isinstance(source, dict) or not SHA256_RE.fullmatch(str(source.get("source_sha256")))
                    or not all(isinstance(source.get(key), str) and source[key].strip()
                               for key in ("source_group", "split", "edition"))):
                issues.append("source_provenance_incomplete")
            else:
                if source["split"] != row.get("split"):
                    issues.append("candidate_split_mismatch")
                if allowed_groups is not None and source["source_group"] not in allowed_groups:
                    issues.append("source_group_outside_taxonomy_cell")
            if not _provenance_complete(candidate.get("review_provenance"), ("reviewer", "method")):
                issues.append("candidate_review_provenance_incomplete")
            uncertain = candidate.get("uncertain")
            verified = candidate.get("verified")
            if label == "positive":
                if verified is not True or uncertain is not False or not supported:
                    issues.append("positive_semantics_invalid")
                supported_positive.update(supported)
                for quote in candidate.get("quotes") or []:
                    if isinstance(quote, str) and quote in passage:
                        visible_positive_quotes.add(quote)
            elif label == "partial":
                if verified is not True or uncertain is not False or not supported or len(set(supported)) >= len(facts):
                    issues.append("partial_semantics_invalid")
            elif label == "negative":
                if (verified is not True or uncertain is not False or supported != []
                        or not isinstance(candidate.get("reason"), str) or not candidate["reason"].strip()):
                    issues.append("negative_semantics_invalid")
                else:
                    negative_content.add(" ".join(passage.casefold().split()))
            elif verified is not False or uncertain is not True:
                issues.append("unlabeled_semantics_invalid")
        if set(range(len(facts))) - supported_positive:
            issues.append("required_fact_without_positive")
        if any(fact.get("quote") not in visible_positive_quotes for fact in facts if isinstance(fact, dict)):
            issues.append("required_fact_quote_not_visible_in_positive")
        if len(negative_content) < 2:
            issues.append("fewer_than_two_distinct_verified_negatives")
        if issues:
            row_issues.append({"id": query_id, "issues": sorted(set(issues))})

    pair_input = [{"query_id": row.get("id"), "query": row.get("query"),
                   "required_facts": row.get("required_facts"), "candidates": row.get("candidates")}
                  for row in rows]
    pair = audit_pair_rows(pair_input, tokenizer, tokenizer_sha256=tokenizer_sha256,
                           expected_tokenizer_sha256=expected_tokenizer_sha256)
    if not pair["passed"]:
        global_issues.append("pair384_visibility_failed")
    passed = bool(rows) and not global_issues and not row_issues
    return {
        "schema": "amendment-expansion-authoring-audit-v1",
        "gate": "PASS_AUTHORING_PILOT" if passed else "STOP_NOT_MET_AUTHORING_PILOT",
        "passed": passed, "rows_total": len(rows), "rows_valid": len(rows) - len(row_issues),
        "row_issues": row_issues, "global_issues": sorted(set(global_issues)),
        "label_counts": dict(Counter(candidate.get("label") for row in rows
                                     for candidate in row.get("candidates") or [])),
        "pair384": pair, "pilot_plan": plan, "train_admitted": False,
    }


def export_template(*, root: Path, taxonomy_path: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"create_only_output_exists:{output}")
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    plan = recommend_pilot_slots(taxonomy)
    contract = {
        "schema": "amendment-expansion-authoring-contract-v1",
        "precondition": "taxonomy.status must equal frozen; no batch generation before this gate",
        "safe_pilot_cap": SAFE_PILOT_CAP, "minimum_meaningful_pilot": MIN_MEANINGFUL_PILOT,
        "required_sample_fields": ["id", "query", "intent", "topic", "style", "split",
                                   "required_facts", "fact_revision_sha256", "candidates",
                                   "authoring_provenance", "train_admitted"],
        "candidate_labels": sorted(LABELS),
        "candidate_contract": ["canonical_locator", "source hash/group/split/edition",
                               "review provenance", "exact supported fact indexes",
                               "exact positive quotes", "pair query+passage <=384"],
        "negative_gate": "at least 2 content-distinct verified zero-fact negatives per query",
        "admission": "pilot remains train_admitted=false after PASS; separate review/freeze required",
    }
    template = {
        "id": "FILL_AFTER_TAXONOMY_FREEZE", "query": "", "intent": "", "topic": "",
        "style": "", "split": "train",
        "required_facts": [{"fact": "", "quote": ""}], "fact_revision_sha256": "",
        "candidates": [{"chunk_id": "", "label": "positive|partial|negative|unlabeled",
                        "passage": "", "supported_fact_indexes": [], "quotes": [],
                        "verified": False, "uncertain": True, "reason": "",
                        "canonical_locator": {"doc_id": "", "article": "", "clause": None,
                                              "point": None, "page": None, "source_url": ""},
                        "source": {"source_sha256": "", "source_group": "", "split": "train",
                                   "edition": ""},
                        "review_provenance": {"reviewer": "", "method": ""}}],
        "authoring_provenance": {"author": "", "method": "source_relative_pilot",
                                  "taxonomy_version": taxonomy.get("version", "")},
        "train_admitted": False,
    }
    output.mkdir(parents=True)
    files = {"authoring-contract.json": contract, "sample-template.json": template,
             "pilot-plan.json": {**plan, "taxonomy_path": str(taxonomy_path.resolve()),
                                  "taxonomy_sha256": hashlib.sha256(taxonomy_path.read_bytes()).hexdigest(),
                                  "bulk_generation_authorized": False,
                                  "current_safe_pilot_size": plan["safe_pilot_size"]}}
    for name, value in files.items():
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {"schema": "amendment-expansion-authoring-template-manifest-v1",
                "create_only": True,
                "outputs": {name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in files},
                "source": {"path": str(taxonomy_path.resolve()),
                           "sha256": hashlib.sha256(taxonomy_path.read_bytes()).hexdigest()},
                "gate": plan["gate"], "train_admitted": False}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return files["pilot-plan.json"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--taxonomy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export_template(root=args.root.resolve(), taxonomy_path=args.taxonomy.resolve(),
                             output=args.output.resolve())
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
