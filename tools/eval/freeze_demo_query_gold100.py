"""Create-only demo query Gold envelope; never certify legal production/holdout."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

import yaml

NEW_IDS = {f"pg100_{n:03}" for n in (41, 42, 43, 45, 46, 47, 55, 56)}
CATEGORIES = {"multi_intent": 20, "slang_missing_details": 20, "procedure": 20,
              "single_fact": 20, "source_gap": 10, "out_of_scope": 10}
PIN_FILES = {"assembled-gold100.json", "gold100-review-report.json", "draft-manifest.json",
             "review-combined-results.json", "question-lexical-novelty.json",
             "question-semantic-review.json", "carry-review-results.json",
             "parent-review-report.json", "pdf-source-audit.json"}
IGNORED = {"parent_dir", "provider_attempts_reserved", "provider_attempts_completed"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def need(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def indexed(rows, key="id"):
    need(isinstance(rows, list), "invalid_rows")
    need(all(isinstance(r, dict) and isinstance(r.get(key), str) for r in rows), "invalid_row_id")
    result = {r[key]: r for r in rows}
    need(len(result) == len(rows), "duplicate_id")
    return result


def validate(root: Path) -> tuple[dict, dict]:
    control = load(root / "control-manifest.json")
    need(control.get("split") == "query_disjoint_not_source_disjoint", "wrong_split")
    need(control.get("gate") == "DEMO_QUERY_GOLD_PREP_PASS", "wrong_demo_gate")
    need(control.get("human_certified") is False and control.get("production_sealed") is False
         and control.get("unseen_source_p4") == "NOT_RUN", "false_certification")
    need(set(control.get("ignored_inherited_manifest_fields", [])) == IGNORED, "stale_metadata_not_declared")
    pins = control.get("pins", {})
    need(set(pins) == PIN_FILES, "missing_or_unknown_pin")
    for name, expected in pins.items():
        need(sha(root / name) == expected, "input_hash_drift:" + name)
    cases = load(root / "assembled-gold100.json")
    by = indexed(cases)
    need(set(by) == {f"pg100_{i:03}" for i in range(1, 101)}, "case_inventory")
    need(dict(Counter(c.get("category") for c in cases)) == CATEGORIES, "category_inventory")
    report = load(root / "gold100-review-report.json")
    rr = indexed(report.get("rows"), "case_id") if report.get("rows") and "case_id" in report["rows"][0] else indexed([{**r, "id": r["case"]["id"]} for r in report.get("rows", [])])
    need(set(rr) == set(by) and report.get("denominator") == 100
         and report.get("source_relative_ai_review_complete") is True
         and report.get("counts") == {"AI-reviewed source-relative": 100}
         and report.get("gold_preparation_gate") == "PASS_SOURCE_RELATIVE_AI"
         and report.get("human_certified") is False and report.get("production_sealed") is False
         and not report.get("review_failures") and report.get("missing_reviews") == 0, "review_incomplete")
    for cid, row in rr.items():
        need(row.get("case") == by[cid] and row.get("status") == "AI-reviewed source-relative"
             and not row.get("issues"), "review_case_drift")
        review = row.get("review", {})
        need(review.get("verdict") == "pass" and review.get("reasons")
             and all(isinstance(x, str) and x.strip() for x in review["reasons"])
             and not review.get("missing_conditions"), "invalid_review")
    manifest = load(root / "draft-manifest.json")
    need(manifest.get("split") == control["split"] and manifest.get("source_independence_claimed") is False,
         "manifest_source_independence")
    for name, h in manifest.get("parent_artifact_hashes", {}).items():
        need(sha(Path(name)) == h, "parent_hash_drift")
    need(bool(manifest.get("exclusion_inputs")), "historical_pins_missing")
    for name, h in manifest["exclusion_inputs"].items():
        need(sha(Path(name)) == h, "historical_hash_drift")
    corpus_pin = control.get("source_corpus", {})
    corpus_path = Path(corpus_pin.get("path", ""))
    need(sha(corpus_path) == corpus_pin.get("sha256") == manifest.get("corpus_sha256"), "corpus_pin_drift")
    corpus = indexed([json.loads(line) for line in corpus_path.read_text(encoding="utf-8").splitlines() if line.strip()], "chunk_id")
    audit = indexed(load(root / "pdf-source-audit.json").get("rows"))
    source_ids = {c["id"] for c in cases if c.get("source")}
    need(len(source_ids) == 80 and set(audit) == source_ids, "pdf_audit_inventory")
    pdf_pins = control.get("pdf_files", {})
    need(set(pdf_pins) == {r["pdf_file"] for r in audit.values()}, "pdf_pin_inventory")
    import fitz
    page_counts = {}
    for filename, h in pdf_pins.items():
        need(sha(Path(filename)) == h, "pdf_file_hash_drift")
        with fitz.open(filename) as pdf:
            page_counts[filename] = len(pdf)
    for cid in source_ids:
        case = by[cid]; source = case["source"]; chunk = corpus.get(source.get("chunk_id"))
        need(chunk is not None and source.get("text") == chunk.get("text")
             and source.get("text_sha256") == hashlib.sha256(source["text"].encode()).hexdigest(), "source_binding")
        need(case.get("expected_citation_ids") == [source["chunk_id"]] and not case.get("issues"), "citation_binding")
        facts = case.get("required_facts")
        need(isinstance(facts, list) and 2 <= len(facts) <= 8, "invalid_fact_count")
        for fact in facts:
            quote = fact.get("source_quote", ""); start = fact.get("source_start"); end = fact.get("source_end")
            need(isinstance(quote, str) and quote and len(quote) <= 1200 and isinstance(start, int)
                 and isinstance(end, int) and source["text"][start:end] == quote
                 and end - start == len(quote) and isinstance(fact.get("text"), str) and fact["text"].strip()
                 and fact.get("supported_by") == [source["chunk_id"]], "fact_binding")
        pdf = audit[cid]; evidence = case.get("pdf_evidence", {})
        need(not pdf.get("errors") and pdf.get("citation_id") == source["chunk_id"]
             and pdf.get("source_text_sha256") == source["text_sha256"]
             and pdf_pins.get(pdf["pdf_file"]) == pdf.get("pdf_sha256"), "pdf_source_binding")
        for key in ("pdf_url", "pdf_page_url", "pdf_sha256", "page_start", "page_end", "page_count", "errors"):
            need(evidence.get(key) == pdf.get(key), "pdf_evidence_drift")
        need(pdf["page_count"] == page_counts[pdf["pdf_file"]]
             and 1 <= pdf["page_start"] <= pdf["page_end"] <= pdf["page_count"]
             and pdf["page_start"] == source.get("page_start") == chunk.get("page_start")
             and pdf["page_end"] == source.get("page_end") == chunk.get("page_end")
             and pdf["pdf_page_url"] == pdf["pdf_url"].split("#")[0] + "#page=" + str(pdf["page_start"]), "pdf_page_bounds")
    novelty = load(root / "question-lexical-novelty.json")
    nr = indexed(novelty.get("rows"))
    need(set(nr) == set(by) and novelty.get("semantic_novelty_certified") is False, "novelty_inventory")
    for cid, row in nr.items():
        need(row.get("question") == by[cid].get("question") and row.get("exact_historical_collision") is False
             and row.get("high_lexical_similarity_review_required") is False
             and row.get("within_batch_near_duplicate_ids") == [], "lexical_novelty_failed")
    semantic = load(root / "question-semantic-review.json")
    sr = indexed(semantic.get("reviews"))
    need(semantic.get("status") == "bounded_advisory_not_global_semantic_certification"
         and set(semantic.get("scope_case_ids", [])) == set(control.get("semantic_review_case_ids", [])) == set(sr) == NEW_IDS,
         "semantic_scope")
    for cid, row in sr.items():
        need(row.get("verdict") == "distinct" and row.get("reasons")
             and all(isinstance(s, str) and s.strip() for s in row["reasons"]), "semantic_advisory_reject")
    parent = indexed([{**r["case"]} for r in load(root / "parent-review-report.json")["rows"]])
    carried = load(root / "carry-review-results.json").get("results", [])
    need(len(carried) == 91, "carry_count")
    carried_ids = set()
    for record in carried:
        reviews = record.get("response", {}).get("reviews", [])
        need(record.get("ok") is True and record.get("carry_forward") is True and len(reviews) == 1, "carry_invalid")
        cid = reviews[0]["id"]
        need(cid not in carried_ids and cid in by and parent.get(cid) == by[cid]
             and digest(by[cid]) == record.get("original_case_sha256"), "carry_case_hash_drift")
        carried_ids.add(cid)
    need(set(by) - carried_ids == NEW_IDS | {"pg100_072"}, "carry_scope")
    combined = load(root / "review-combined-results.json")
    need(not combined.get("missing_fresh_jobs") and combined.get("carry_review_file_sha256") == pins["carry-review-results.json"],
         "combined_review_pin")
    adapter = []
    for case in cases:
        row = copy.deepcopy(case)
        row["answerable"] = case["id"] in source_ids
        row["relevant_chunk_ids"] = list(case.get("expected_citation_ids", []))
        row["expected_citations"] = list(case.get("expected_citation_ids", []))
        adapter.append(row)
    envelope = {"gate": "DEMO_QUERY_GOLD_PREP_PASS", "split": control["split"],
                "human_certified": False, "production_sealed": False, "unseen_source_p4": "NOT_RUN",
                "semantic_novelty_certified": False, "bounded_semantic_advisory_case_count": 8,
                "counts": CATEGORIES, "case_count": 100, "answerable_count": 80, "carried_cases": 91,
                "control_manifest_sha256": sha(root / "control-manifest.json"), "pins": pins,
                "source_corpus": corpus_pin, "pdf_files": pdf_pins,
                "ignored_inherited_manifest_fields": sorted(IGNORED),
                "warning": "AI-reviewed source-relative demo questions; historical provisions reused. No production legal certification or unseen-source P4 acceptance."}
    return envelope, {"cases": adapter}


def freeze(root: Path, output: Path) -> dict:
    need(not output.exists(), "immutable_freeze_output_exists")
    envelope, adapter = validate(root)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "adapter-gold.yaml").open("x", encoding="utf-8") as stream:
        yaml.safe_dump(adapter, stream, allow_unicode=True, sort_keys=False)
    envelope["adapter_gold_sha256"] = sha(output / "adapter-gold.yaml")
    with (output / "freeze-envelope.json").open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, ensure_ascii=False, indent=2)
    return envelope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = freeze(args.draft_dir, args.output_dir)
    print(json.dumps({"gate": result["gate"], "cases": result["case_count"], "human_certified": False}))


if __name__ == "__main__":
    main()
