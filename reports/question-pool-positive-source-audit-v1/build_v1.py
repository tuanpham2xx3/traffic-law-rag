from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from tools.data.amendment_train_labels import fact_revision
from tools.data.question_pool_admission_guard import load_source_gate

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CORPUS = Path(r"C:\PROJECT\GP-corpus-clean-v2")
ELIGIBLE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl"
V66 = ROOT / "reports/question-pool-negative-fact-rebind-v1/negative-ledger-v66-codex.jsonl"
V66_MANIFEST = ROOT / "reports/question-pool-negative-fact-rebind-v1/manifest-v66.json"
LABELS = ROOT / "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl"
REBIND = ROOT / "reports/question-pool-source-rebind-v4/source-rebind.jsonl"
RAW = ROOT / "reports/question-pool-reconciliation-v2/raw-rows.jsonl"
REGISTRY = ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl"
V5_DIR = ROOT / "reports/reranker-source-correction-20261027/candidate-v5"
SPLIT_V6 = ROOT / "reports/question-pool-split-resolution-v6"
TOKENIZER_PATH = CORPUS / "models/legal-reranker-v2-int8/tokenizer.json"
OUT = HERE / "positive-source-audit-v1.jsonl"
SUMMARY = HERE / "summary-v1.json"
MANIFEST = HERE / "manifest-v1.json"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def normalized_whitespace(value: str) -> str:
    without_page_markers = re.sub(r"<!--\s*tc_page:[^>]*-->", " ", value)
    return re.sub(r"\s+", " ", without_page_markers).strip()


def source_excerpt_relation(body: str, source_text: str) -> str:
    normalized_body = normalized_whitespace(body)
    normalized_source = normalized_whitespace(source_text)
    if normalized_body and normalized_body in normalized_source:
        return "exact_contiguous_text"
    cursor = 0
    segments = [normalized_whitespace(part) for part in re.split(r"\n+", body) if normalized_whitespace(part)]
    for segment in segments:
        found = normalized_source.find(segment, cursor)
        if found < 0:
            return "not_found_in_order"
        cursor = found + len(segment)
    return "ordered_source_segments_with_gaps" if segments else "empty_excerpt"


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_manifest(folder: Path) -> dict:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    for raw, expected in manifest.get("inputs", {}).items():
        path = Path(raw)
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"upstream_input_hash_mismatch:{path}")
    for name, expected in manifest.get("outputs", {}).items():
        path = folder / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"upstream_output_hash_mismatch:{path}")
    return manifest


def derive() -> tuple[list[dict], dict, dict]:
    source_gate = load_source_gate(ROOT)
    v5_manifest = verify_manifest(V5_DIR)
    verify_manifest(SPLIT_V6)
    eligible = jl(ELIGIBLE)
    v66 = {r["question_id"]: r for r in jl(V66)}
    labels = {r["id"]: r for r in jl(LABELS)}
    rebind = {r["id"]: r for r in jl(REBIND)}
    registry = {r["id"]: r for r in jl(REGISTRY)}
    split_rows = {r["id"]: r for r in jl(SPLIT_V6 / "split-ledger.jsonl")}
    raw = {r["row"]["id"]: r for r in jl(RAW) if r.get("row", {}).get("id")}
    if len(eligible) != 138 or len(v66) != 138 or len(labels) != 138:
        raise ValueError("eligible_or_v66_inventory_mismatch")
    candidates = {}
    candidate_lines = {}
    for line in (V5_DIR / "source-corpus.candidate.jsonl").read_bytes().splitlines():
        if line.strip():
            row = json.loads(line)
            candidates[row["chunk_id"]] = row
            candidate_lines[row["chunk_id"]] = sha_bytes(line)
    tokenizer = Tokenizer.from_file(str(TOKENIZER_PATH))
    tokenizer.no_padding()
    tokenizer.enable_truncation(max_length=384)
    tokenizer_hash = sha(TOKENIZER_PATH)
    records = []
    for proof in eligible:
        qid = proof["id"]
        raw_record = raw[qid]
        row = raw_record["row"]
        reg = registry[qid]
        source = rebind[qid]
        floor = v66[qid]
        if raw_record["raw_row_sha256"] != reg["selected_revision"]["raw_row_sha256"] or proof["row_sha256"] != reg["row_sha256"] or source["row_sha256"] != reg["row_sha256"]:
            raise ValueError(f"selected_question_revision_mismatch:{qid}")
        facts = source["required_facts"]
        string_facts = [fact.get("fact") if isinstance(fact, dict) else fact for fact in facts]
        raw_facts_value = row.get("required_facts")
        raw_facts = [x.get("fact") if isinstance(x, dict) else x for x in raw_facts_value] if isinstance(raw_facts_value, list) else None
        if (row.get("query") and row.get("query") != source.get("query")) or source.get("query") != labels[qid].get("query") or (raw_facts is not None and raw_facts != string_facts):
            raise ValueError(f"query_or_facts_mismatch:{qid}")
        if string_facts != labels[qid].get("required_facts"):
            raise ValueError(f"canonical_fact_content_mismatch:{qid}")
        current_fact_hash = fact_revision(string_facts)
        if current_fact_hash != labels[qid].get("required_facts_sha256") or current_fact_hash != floor["fact_revision_sha256"]:
            raise ValueError(f"fact_revision_mismatch:{qid}")
        if floor["candidate_count_at_least_two"] is not True or floor["negative_count_after_rebind"] < 2 or floor["train_admitted"] is not False:
            raise ValueError(f"v66_floor_or_admission_mismatch:{qid}")
        destinations = source.get("destinations") or []
        if len(destinations) != 1:
            raise ValueError(f"positive_destination_ambiguous:{qid}")
        destination = destinations[0]
        chunk_id = destination.get("chunk_id")
        family = proof["canonical_family"]
        if destination.get("canonical_family") != family:
            raise ValueError(f"positive_family_mismatch:{qid}")
        verified_path = destination.get("source_md_verified_path")
        source_path = Path(verified_path) if verified_path else ROOT / destination["source_md"]
        if not source_path.is_file():
            source_path = ROOT / destination["source_md"]
        if not source_path.is_file():
            raise ValueError(f"positive_source_markdown_missing:{qid}")
        source_revision_hash_match = sha(source_path) == destination["source_revision_sha256"]
        body = destination.get("source_body") or destination.get("passage") or ""
        if not body:
            raise ValueError(f"positive_body_missing:{qid}")
        source_relation = (
            source_excerpt_relation(body, source_path.read_text(encoding="utf-8"))
            if source_revision_hash_match
            else "source_revision_hash_mismatch"
        )
        body_hash = sha_bytes(body.encode("utf-8"))
        if body_hash != destination.get("source_body_sha256") or body_hash != destination.get("passage_sha256"):
            raise ValueError(f"positive_body_hash_mismatch:{qid}")
        missing_quotes = [fact.get("quote") for fact in facts if not fact.get("quote") or fact["quote"] not in body]
        if missing_quotes:
            raise ValueError(f"positive_required_quote_missing:{qid}")

        encoded = tokenizer.encode(source["query"], body)
        ends = {
            seq: max((end for got, (_, end) in zip(encoded.sequence_ids, encoded.offsets) if got == seq), default=0)
            for seq in (0, 1)
        }
        visible_body = body[:ends[1]]
        if ends[0] != len(source["query"]) or any(f["quote"] not in visible_body for f in facts):
            raise ValueError(f"positive_quote_not_visible_at_runtime384:{qid}")
        if len(encoded.ids) != proof["positive_pair_tokens"] or len(encoded.ids) > 384:
            raise ValueError(f"positive_pair384_mismatch:{qid}")

        split_row = split_rows.get(qid)
        if not split_row or split_row.get("row_sha256") != proof["row_sha256"]:
            raise ValueError(f"split_ledger_row_hash_mismatch:{qid}")
        if split_row.get("witnesses") != proof.get("split_witnesses"):
            raise ValueError(f"split_witness_revision_mismatch:{qid}")
        witnesses = proof.get("split_witnesses", [])
        witness_ids = {w["chunk_id"] for w in witnesses}
        exact_decisions = [d for d in proof.get("latest_admission_family_decisions", []) if d.get("chunk_id") in witness_ids]
        exact_train_decision = bool(exact_decisions) and all(d.get("train_admitted") is True and d.get("split") == "train" for d in exact_decisions)
        components = [component for witness in witnesses for component in witness.get("matching_components", [])]
        component_ids = {component.get("component_id") for component in components if component.get("component_id")}
        unique_component = len(components) == len(witnesses) and len(component_ids) == 1
        exact_component = components[0] if unique_component else None
        component_clear = bool(
            exact_component
            and exact_component.get("split") == "train"
            and exact_component.get("gold_members", []) == []
            and all(w.get("status") in {"reconciled_inherited_train_component", "verified_inherited_train_component"} for w in witnesses)
            and proof.get("direct_gold_registry_match") is False
            and proof.get("protected_component_matches") == []
        )
        if exact_component and any(
            not ({d.get("component_id"), d.get("source_group_id")} & component_ids)
            for d in exact_decisions
        ):
            component_clear = False
        candidate = candidates.get(chunk_id)
        v5_candidate_match = bool(candidate and candidate.get("text") == body and candidate.get("canonical_family") == family)
        status = (
            "exact_source_and_existing_train_decision_candidate_not_in_v5"
            if exact_train_decision and not candidate
            else "candidate_present_but_exact_train_admission_false"
            if candidate and not exact_train_decision
            else "candidate_and_exact_train_admission_verified"
            if candidate and exact_train_decision and v5_candidate_match
            else "source_candidate_revision_mismatch"
            if candidate
            else "source_candidate_absent_needs_edition_review"
        )
        group_status = "verified_source_group_train_no_protected_match" if component_clear else "source_group_protected_or_unverified"
        if not source_gate._train_proof(proof):
            exact_train_decision = False
        records.append({
            "question_id": qid,
            "question_row_sha256": reg["row_sha256"],
            "fact_revision_sha256": current_fact_hash,
            "canonical_family": family,
            "positive_chunk_id": chunk_id,
            "positive_body_sha256": body_hash,
            "positive_source_excerpt_relation": source_relation,
            "source_markdown": destination["source_md"],
            "source_markdown_sha256": sha(source_path),
            "source_revision_hash_match": source_revision_hash_match,
            "source_edition": destination.get("source_edition"),
            "page_start": destination.get("page_start"),
            "page_end": destination.get("page_end"),
            "page_provenance": destination.get("page_provenance"),
            "required_fact_count": len(facts),
            "required_quotes_visible_runtime384": True,
            "positive_pair_tokens": len(encoded.ids),
            "tokenizer_sha256": tokenizer_hash,
            "v66_negative_floor": floor["negative_count_after_rebind"],
            "v66_negative_ids": sorted([x["candidate_id"] for x in floor["verified_historical_negative_reviews"] + floor["codex_rejudgments_and_replacements"]]),
            "source_group_status": group_status,
            "p1_component_id": exact_component.get("component_id") if exact_component else None,
            "p1_component_split": exact_component.get("split") if exact_component else None,
            "direct_gold_match": proof["direct_gold_registry_match"],
            "protected_component_matches": proof["protected_component_matches"],
            "source_group_component_ids": sorted(component_ids),
            "positive_candidate_in_candidate_v5": bool(candidate),
            "candidate_v5_row_sha256": candidate_lines.get(chunk_id),
            "candidate_v5_text_match": v5_candidate_match if candidate else None,
            "exact_positive_train_decision": exact_train_decision,
            "exact_admission_decision_reasons": sorted({d.get("reason", "") for d in exact_decisions}),
            "disposition": (
                "positive_source_revision_hash_mismatch"
                if not source_revision_hash_match
                else status if source_relation != "not_found_in_order" else "positive_excerpt_not_reconciled_to_source"
            ),
            "controller_admission": False,
            "train_admitted": False,
        })

    counts = Counter(row["disposition"] for row in records)
    summary = {
        "schema": "question-pool-positive-source-audit-v1",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root; deterministic source/token reconciliation; no provider calls",
        "eligible_rows": len(records),
        "disposition_counts": dict(counts),
        "distinct_source_families": len({r["canonical_family"] for r in records}),
        "distinct_source_groups": len({r["p1_component_id"] for r in records if r["p1_component_id"]}),
        "positive_quotes_visible_runtime384": sum(r["required_quotes_visible_runtime384"] for r in records),
        "positive_source_excerpt_relation_counts": dict(Counter(r["positive_source_excerpt_relation"] for r in records)),
        "positive_source_revision_hash_matches": sum(r["source_revision_hash_match"] for r in records),
        "source_group_checks_clear": sum(r["source_group_status"] == "verified_source_group_train_no_protected_match" for r in records),
        "train_admitted_exact_positive_count": sum(r["exact_positive_train_decision"] for r in records),
        "train_admitted": False,
        "controller_admission": False,
        "limitations": [
            "This is a source and token preflight, not a semantic relabel, new source-admission edition, controller receipt or TRAIN admission.",
            "The v5 candidate corpus and exact source edition are reported separately; a text match does not itself authorize split membership.",
            "PDF page metadata retains the source rebind's stated provenance; this audit does not certify page-to-PDF alignment or current legal effect.",
        ],
    }
    input_paths = [
        ELIGIBLE, V66, V66_MANIFEST, LABELS, REBIND, RAW, REGISTRY, V5_DIR / "manifest.json", V5_DIR / "source-corpus.candidate.jsonl",
        SPLIT_V6 / "manifest.json", SPLIT_V6 / "split-ledger.jsonl",
        ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl",
        ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-input-verification.json",
        ROOT / "reports/question-pool-source-coverage-risk-closure-v1/dataset-source-eligible138.jsonl",
        ROOT / "tools/data/question_pool_admission_guard.py", ROOT / "tools/data/amendment_train_labels.py",
        TOKENIZER_PATH, HERE / "build_v1.py", HERE / "verify_v1.py",
    ]
    return records, summary, {str(path.resolve()): sha(path) for path in input_paths}


def build() -> None:
    records, summary, inputs = derive()
    OUT.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in records), encoding="utf-8")
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    MANIFEST.write_text(json.dumps({
        "schema": "question-pool-positive-source-audit-v1-manifest",
        "inputs": inputs,
        "outputs": {OUT.name: sha(OUT), SUMMARY.name: sha(SUMMARY)},
        "provider_calls": 0,
        "controller_admission": False,
        "train_admitted": False,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    build()
