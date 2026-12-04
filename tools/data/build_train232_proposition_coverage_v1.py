"""Build a read-only, hash-pinned map from TRAIN facts to coverage answer units."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1"
TRAIN = HARNESS / "source-relative-question-train232-topic-audit-v1/train.jsonl"
TOPIC_MANIFEST = HARNESS / "source-relative-question-train232-topic-audit-v1/manifest.json"
INVENTORY = HARNESS / "coverage-inventory-v2"
SOURCE_MANIFEST = HARNESS / "train-source-edition-v3/source-edition-manifest.json"
OUT = HARNESS / "source-relative-question-train232-proposition-coverage-v1"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def norm_family(value: str) -> str:
    doc, sep, article = value.partition("::")
    doc = re.sub(r"-(?:PART\d+|P[12])$", "", doc)
    return doc + sep + article


def norm_ws(value: str) -> str:
    return " ".join(str(value).split())


def jsonl_bytes(rows: list[dict]) -> bytes:
    return b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8") for row in rows)


def derive() -> tuple[dict, dict[str, bytes]]:
    raw_train = TRAIN.read_bytes()
    rows = [json.loads(line) for line in raw_train.decode("utf-8").splitlines() if line.strip()]
    answer_units = [json.loads(line) for line in (INVENTORY / "answer-units.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    articles = [json.loads(line) for line in (INVENTORY / "article-inventory.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    taxonomy = json.loads((INVENTORY / "taxonomy.json").read_text(encoding="utf-8"))
    unit_by_family: dict[str, list[dict]] = defaultdict(list)
    for unit in answer_units:
        unit_by_family[norm_family(unit["article_family"])].append(unit)
    article_by_family = {norm_family(article["article_family"]): article for article in articles}
    if len(rows) != 232 or len({r["id"] for r in rows}) != 232:
        raise ValueError("unexpected TRAIN row count or duplicate ID")
    if len(answer_units) != 3754 or len(articles) != 486 or len(article_by_family) != len(articles):
        raise ValueError("coverage inventory counts or article-family uniqueness changed")
    if len({unit["unit_id"] for unit in answer_units}) != len(answer_units):
        raise ValueError("duplicate answer-unit ID")

    source_manifest = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))
    source_docs = {Path(name).name: digest for name, digest in source_manifest["outputs"].items() if name.startswith("documents/")}
    topic_manifest = json.loads(TOPIC_MANIFEST.read_text(encoding="utf-8"))
    topic_train_pin = topic_manifest["outputs"].get("train.jsonl")
    if topic_train_pin != sha(raw_train):
        raise ValueError("topic audit manifest does not pin input TRAIN")

    fact_rows: list[dict] = []
    exact_unit_refs: dict[str, list[str]] = defaultdict(list)
    ambiguous_unit_refs: dict[str, list[str]] = defaultdict(list)
    seen_families: set[str] = set()
    disposition_counts = Counter()
    fact_topic_counts = Counter()
    question_family_by_id: dict[str, str] = {}
    source_hash_verified_rows = 0

    for row in rows:
        ident = row["id"]
        family = norm_family(row["canonical_family"])
        question_family_by_id[ident] = family
        candidates = unit_by_family.get(family, [])
        if candidates:
            seen_families.add(family)
        positive = row["positive"]
        passage = norm_ws(positive.get("passage", ""))
        in_scope = bool(candidates)
        source_file = Path(str(positive.get("source_md") or "").replace("\\", "/")).name
        source_hash = positive.get("source_revision_sha256")
        source_hash_verified = bool(
            in_scope
            and positive.get("source_edition") == "train-source-edition-v3"
            and source_file in source_docs
            and source_docs[source_file] == source_hash
        )
        if in_scope and not source_hash_verified:
            raise ValueError(f"source hash mismatch for inventory-linked row: {ident}")
        if source_hash_verified:
            source_hash_verified_rows += 1

        for index, fact in enumerate(row.get("required_facts") or []):
            quote = norm_ws(fact.get("quote", ""))
            fact_ref = f"{ident}#{index}"
            quote_visible = bool(quote and quote in passage)
            if not quote_visible:
                raise ValueError(f"required-fact quote not visible in exact positive passage: {fact_ref}")
            matches = [unit for unit in candidates if quote in norm_ws(unit.get("text", ""))]
            deepest: list[dict] = []
            if matches:
                depth = max(unit["unit_id"].count("::") for unit in matches)
                deepest = [unit for unit in matches if unit["unit_id"].count("::") == depth]
            if not candidates:
                status = "source_family_not_in_inventory"
            elif not matches:
                status = "quote_not_found_in_inventory_family"
            elif len(deepest) == 1:
                status = "exact_unique_answer_unit"
                exact_unit_refs[deepest[0]["unit_id"]].append(fact_ref)
            else:
                status = "exact_multiple_answer_units"
                for unit in deepest:
                    ambiguous_unit_refs[unit["unit_id"]].append(fact_ref)
            if status == "quote_not_found_in_inventory_family":
                raise ValueError(f"quote absent from matched inventory article family: {fact_ref}")
            disposition_counts[status] += 1
            fact_topic_counts[row["topic"]] += 1
            fact_rows.append({
                "fact_ref": fact_ref,
                "question_id": ident,
                "fact_index_0_based": index,
                "canonical_family": row["canonical_family"],
                "normalized_article_family": family,
                "query_topic_revision": row["topic"],
                "query_sha256": sha(str(row.get("query", "")).encode("utf-8")),
                "required_facts_sha256": sha(json.dumps(row.get("required_facts", []), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")),
                "quote_sha256": sha(quote.encode("utf-8")),
                "positive_passage_sha256": sha(str(positive.get("passage", "")).encode("utf-8")),
                "source_revision_sha256": source_hash,
                "source_hash_verified_against_source_edition_v3": source_hash_verified,
                "runtime_positive_quote_exact": quote_visible,
                "inventory_article_family_match_count": len(candidates),
                "inventory_units_with_exact_quote_count": len(matches),
                "mapping_status": status,
                "exact_deepest_unit_ids": [unit["unit_id"] for unit in deepest],
                "exact_deepest_unit_text_sha256": [sha(str(unit["text"]).encode("utf-8")) for unit in deepest],
            })

    unique_unit_ids = set(exact_unit_refs)
    ambiguous_unit_ids = set(ambiguous_unit_refs)
    covered_article_count = len(seen_families)
    if len(fact_rows) != 333:
        raise ValueError(f"unexpected required fact count: {len(fact_rows)}")
    if disposition_counts != Counter({
        "source_family_not_in_inventory": 66,
        "exact_unique_answer_unit": 257,
        "exact_multiple_answer_units": 10,
    }):
        raise ValueError(f"unexpected exact fact mapping dispositions: {disposition_counts}")
    if covered_article_count != 174:
        raise ValueError(f"unexpected covered article family count: {covered_article_count}")

    units_by_family: dict[str, list[dict]] = defaultdict(list)
    for unit in answer_units:
        units_by_family[norm_family(unit["article_family"])].append(unit)
    unit_rows: list[dict] = []
    unit_status_by_topic: dict[str, Counter] = defaultdict(Counter)
    for unit in answer_units:
        family = norm_family(unit["article_family"])
        uid = unit["unit_id"]
        exact_refs = exact_unit_refs.get(uid, [])
        ambiguous_refs = ambiguous_unit_refs.get(uid, [])
        if family not in seen_families:
            status = "candidate_unseen_article_family"
        elif exact_refs:
            status = "exact_quote_covered_unit"
        elif ambiguous_refs:
            status = "ambiguous_exact_quote_candidate_unit"
        else:
            status = "other_unit_in_seen_family_unmapped_by_exact_fact_quote"
        unit_status_by_topic[unit["topic"]][status] += 1
        unit_rows.append({
            "unit_id": uid,
            "article_family": unit["article_family"],
            "normalized_article_family": family,
            "instrument": unit["instrument"],
            "source_files": unit.get("source_files", []),
            "topic": unit["topic"],
            "complexity_score": unit.get("complexity_score"),
            "complexity_flags": unit.get("complexity_flags", []),
            "unit_text_sha256": sha(str(unit.get("text", "")).encode("utf-8")),
            "article_family_seen_by_232": family in seen_families,
            "coverage_status": status,
            "exact_fact_refs": sorted(exact_refs),
            "ambiguous_fact_refs": sorted(ambiguous_refs),
        })

    topic_candidates: dict[str, Counter] = defaultdict(Counter)
    for topic in taxonomy["topics"]:
        topic_candidates[topic]  # retain zero-coverage topics in the summary
    uncovered_articles: list[dict] = []
    for article in articles:
        family = norm_family(article["article_family"])
        if family in seen_families:
            continue
        topic = article["primary_topic"]
        topic_candidates[topic]["uncovered_article_families"] += 1
        topic_candidates[topic]["uncovered_answer_units"] += article.get("answer_units", 0)
        topic_candidates[topic]["recommended_query_variants"] += article.get("recommended_query_variants", 0)
        uncovered_articles.append({
            "article_family": article["article_family"],
            "instrument": article["instrument"],
            "primary_topic": topic,
            "answer_units": article.get("answer_units", 0),
            "recommended_query_variants": article.get("recommended_query_variants", 0),
            "complexity_total": article.get("complexity_total", 0),
            "article_first_minimum": article.get("article_first_minimum"),
        })

    summary = {
        "schema": "train232-proposition-coverage-v1",
        "gate": "PASS_EXACT_MAPPING_WITH_EXPLICIT_OUT_OF_SCOPE_AND_AMBIGUITY",
        "questions": len(rows),
        "distinct_question_families": len({row["canonical_family"] for row in rows}),
        "questions_with_inventory_family": sum(bool(unit_by_family.get(question_family_by_id[row["id"]])) for row in rows),
        "questions_outside_inventory_scope": sum(not unit_by_family.get(question_family_by_id[row["id"]]) for row in rows),
        "inventory_article_families": len(articles),
        "inventory_article_families_covered": covered_article_count,
        "inventory_article_families_uncovered": len(articles) - covered_article_count,
        "required_facts": len(fact_rows),
        "required_fact_quotes_exact_in_runtime_positive": len(fact_rows),
        "fact_mapping_dispositions": dict(sorted(disposition_counts.items())),
        "unique_exact_unit_ids_covered": len(unique_unit_ids),
        "ambiguous_exact_unit_ids_candidates": len(ambiguous_unit_ids),
        "ambiguous_candidates_also_unique_covered": len(ambiguous_unit_ids & unique_unit_ids),
        "inventory_answer_units": len(answer_units),
        "unit_status_by_frozen_topic": {topic: dict(sorted(counts.items())) for topic, counts in sorted(unit_status_by_topic.items())},
        "uncovered_article_candidates_by_frozen_topic": {topic: dict(sorted(counts.items())) for topic, counts in sorted(topic_candidates.items())},
        "uncovered_article_candidates": len(uncovered_articles),
        "uncovered_answer_units_in_unseen_article_families": sum(c["uncovered_answer_units"] for c in topic_candidates.values()),
        "uncovered_recommended_query_variants_in_unseen_article_families": sum(c["recommended_query_variants"] for c in topic_candidates.values()),
        "source_hash_verified_rows_in_inventory_scope": source_hash_verified_rows,
        "provider_calls": 0,
        "model_trained": False,
        "gold_heldout_validation_test_opened": False,
        "limitations": [
            "Canonical family joining removes only a terminal PARTn/Pn suffix from the document key; article identity and exact visible quote are still required.",
            "Exact text matching normalizes whitespace only; punctuation, spelling, digits, negation, and legal markers are not normalized.",
            "Multiple deepest exact units remain ambiguous and are recorded as candidates, not silently assigned.",
            "58 questions / 66 facts refer to families absent from this 15-instrument coverage inventory; they are out of this denominator, not failed source facts.",
            "Coverage is source-relative. It does not certify legal effect/current validity or positive quality beyond exact quote visibility.",
            "Uncovered article families are next-question candidates, not an instruction to generate paraphrases or admit questions automatically.",
        ],
    }
    files = {
        "fact-unit-mapping.jsonl": jsonl_bytes(fact_rows),
        "unit-coverage.jsonl": jsonl_bytes(unit_rows),
        "uncovered-article-families.jsonl": jsonl_bytes(uncovered_articles),
        "summary.json": (json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    }
    return summary, files


def input_pins() -> dict[str, str]:
    paths = [
        TRAIN,
        TOPIC_MANIFEST,
        INVENTORY / "manifest.json",
        INVENTORY / "answer-units.jsonl",
        INVENTORY / "article-inventory.jsonl",
        INVENTORY / "taxonomy.json",
        SOURCE_MANIFEST,
    ]
    return {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths}


def main() -> None:
    if OUT.exists():
        raise FileExistsError(OUT)
    summary, outputs = derive()
    OUT.mkdir(parents=True)
    for name, data in outputs.items():
        (OUT / name).write_bytes(data)
    manifest = {
        "schema": "train232-proposition-coverage-manifest-v1",
        "inputs": input_pins(),
        "outputs": {name: sha(data) for name, data in outputs.items()},
        "metadata_only_derivative": True,
        "parent_artifacts_immutable": True,
        "provider_calls": 0,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
