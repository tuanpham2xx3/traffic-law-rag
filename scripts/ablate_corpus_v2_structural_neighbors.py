"""Offline E2 pilot: budgeted same-article neighbors, no Gold-informed ranking."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from scripts.diagnose_corpus_v2_evidence import read_jsonl


ARTICLE_QUERY = re.compile(r"\b(?:điều|dieu)\s+\d+\b", re.IGNORECASE)


def load_chunks(path: Path) -> tuple[dict[str, dict], dict[tuple[str, str], list[str]]]:
    by_id: dict[str, dict] = {}
    articles: dict[tuple[str, str], list[str]] = defaultdict(list)
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            chunk = json.loads(line)
            chunk_id = str(chunk["chunk_id"])
            by_id[chunk_id] = chunk
            article = str((chunk.get("article_path") or {}).get("article") or "")
            doc = str(chunk.get("doc_id") or "")
            if doc and article:
                articles[(doc, article)].append(chunk_id)
    return by_id, dict(articles)


def expand(question: str, initial: list[str], by_id: dict[str, dict], articles: dict[tuple[str, str], list[str]], *, budget: int = 2) -> list[str]:
    """Use only query text and corpus structure; never inspect Gold support IDs."""
    if not ARTICLE_QUERY.search(question) or budget <= 0:
        return list(initial)
    result = list(dict.fromkeys(initial))
    for anchor in initial[:3]:
        row = by_id.get(anchor) or {}
        key = (str(row.get("doc_id") or ""), str((row.get("article_path") or {}).get("article") or ""))
        siblings = articles.get(key) or []
        if not all(key) or anchor not in siblings:
            continue
        position = siblings.index(anchor)
        for neighbor in (position - 1, position + 1):
            if 0 <= neighbor < len(siblings) and siblings[neighbor] not in result:
                result.append(siblings[neighbor])
                if len(result) >= len(set(initial)) + budget:
                    return result
    return result


def score(cases: list[dict], responses: dict[str, dict], by_id: dict[str, dict], articles: dict[tuple[str, str], list[str]]) -> dict:
    totals = Counter()
    for case in cases:
        response = responses.get(str(case["id"]))
        if response is None:
            continue
        initial = list(map(str, (response.get("meta") or {}).get("initial_retrieved_chunk_ids") or []))
        candidate = expand(str(case.get("question") or ""), initial, by_id, articles)
        base_ids, candidate_ids = set(initial), set(candidate)
        for fact in case.get("required_facts") or []:
            if not isinstance(fact, dict):
                continue
            support = set(map(str, fact.get("supported_by") or []))
            if not support:
                continue
            totals["fact_count"] += 1
            totals["base_supported"] += bool(support & base_ids)
            totals["candidate_supported"] += bool(support & candidate_ids)
        totals["added_chunks"] += len(candidate_ids - base_ids)
        totals["expanded_cases"] += bool(candidate_ids - base_ids)
        totals["cases"] += 1
    return {
        "schema_version": "corpus-v2-structural-neighbor-ablation-v1",
        "scope": "dev_only_gold_support_coverage_not_answer_quality",
        "variant": "explicit_article_query_same_doc_article_neighbor_budget2",
        "totals": dict(totals),
        "baseline_fact_support_coverage": totals["base_supported"] / totals["fact_count"] if totals["fact_count"] else None,
        "candidate_fact_support_coverage": totals["candidate_supported"] / totals["fact_count"] if totals["fact_count"] else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", required=True, type=Path)
    parser.add_argument("--responses", required=True, type=Path)
    parser.add_argument("--chunks", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if "holdout" in args.gold.as_posix().casefold():
        parser.error("sealed holdout is not permitted for E2 tuning")
    payload = yaml.safe_load(args.gold.read_text(encoding="utf-8")) or {}
    if payload.get("sealed"):
        parser.error("sealed Gold is not permitted for E2 tuning")
    by_id, articles = load_chunks(args.chunks)
    report = score(list(payload.get("cases") or []), read_jsonl(args.responses), by_id, articles)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
