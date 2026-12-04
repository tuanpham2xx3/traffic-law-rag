from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def read_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def read_jsonl(rel: str):
    return [json.loads(line) for line in (ROOT / rel).read_text(encoding="utf-8").splitlines() if line.strip()]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def dump_jsonl(path: Path, rows) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows), encoding="utf-8", newline="\n")


def main() -> None:
    manifest_rel = "data/laws/unified37/v1/source-manifest.json"
    registry_rel = "data/laws/unified37/v1/documents.jsonl"
    sources_rel = "data/laws/unified37/v1/sources.jsonl"
    discovery_rel = "reports/corpus-unification37-v1/relation-discovery.json"
    closure_rel = "reports/question-pool-train-v1-split-v4/source-relation-closure.json"
    protection_rel = "reports/question-pool-train-v1-split-v4/protected-scope-audit.json"
    gold_map_rel = "reports/question-pool-train-v1-relation-map-v2/gold-family-mappings.json"
    candidate_map_rel = "reports/question-pool-train-v1-relation-map-v2/candidate-family-mappings.json"
    v72_rel = "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl"
    v72_summary_rel = "reports/question-pool-label-token-split-v72/summary-v72.json"
    source_universe_rel = "reports/question-pool-source-universe-reconciliation-v1/summary.json"
    final_queue_rel = "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/final-acceptance-v13/queue-dispositions.json"

    source_manifest = read_json(manifest_rel)
    registry = read_jsonl(registry_rel)
    sources = read_jsonl(sources_rel)
    discovery = read_json(discovery_rel)
    closure = read_json(closure_rel)
    protection = read_json(protection_rel)
    gold_map = read_json(gold_map_rel)
    candidate_map = read_json(candidate_map_rel)
    v72 = read_jsonl(v72_rel)
    v72_summary = read_json(v72_summary_rel)
    source_universe = read_json(source_universe_rel)
    final_queue = read_json(final_queue_rel)

    manifest_files = {x["path"]: x for x in source_manifest["files"]}
    source_hash_results = []
    for item in source_manifest["files"]:
        if item["kind"] not in {"markdown_source", "pdf_source"}:
            continue
        path = ROOT / "data/laws/unified37/v1" / item["path"]
        actual = sha(path) if path.is_file() else None
        source_hash_results.append({
            "kind": item["kind"], "path": item["path"],
            "expected_sha256": item["sha256"], "actual_sha256": actual,
            "hash_match": actual == item["sha256"],
        })

    docs = {x["instrument_id"]: x for x in registry}
    discovery_docs = {x["canonical_doc_id"]: x for x in discovery["canonical_documents"]}
    source_by_instrument: dict[str, list[dict]] = defaultdict(list)
    for item in sources:
        source_by_instrument[item["canonical_instrument_id"]].append(item)

    edges = discovery["edges"]
    edge_by_instrument = defaultdict(list)
    for edge in edges:
        edge_by_instrument[edge["source_doc"]].append(("outgoing", edge))
        edge_by_instrument[edge["target_doc"]].append(("incoming", edge))

    protected_families = set(closure.get("protected_gold_families", []))
    gold_families = {x["source_family_claim"] for x in gold_map if x.get("source_family_claim")}
    candidate_families = {x["canonical_family"] for x in candidate_map if x.get("canonical_family")}
    decisions = Counter(x.get("decision") for x in v72)

    instrument_rows = []
    for instrument_id in sorted(docs):
        doc_edges = edge_by_instrument.get(instrument_id, [])
        outgoing = [e for direction, e in doc_edges if direction == "outgoing"]
        incoming = [e for direction, e in doc_edges if direction == "incoming"]
        op_counts = Counter(e.get("operation") for _, e in doc_edges)
        source_records = []
        for source in sorted(source_by_instrument.get(instrument_id, []), key=lambda x: x["doc_id"]):
            md_rel = source["markdown_path"]
            md_pin = manifest_files.get(md_rel)
            pdf_pins = [
                {"path": b["path"], "sha256": b["sha256"], "manifest_match": manifest_files.get(b["path"], {}).get("sha256") == b["sha256"]}
                for b in source.get("pdf_bindings", [])
            ]
            source_records.append({
                "doc_id": source["doc_id"], "part_id": source.get("part_id"),
                "markdown_path": md_rel, "markdown_sha256": source.get("markdown_sha256"),
                "markdown_manifest_match": bool(md_pin and md_pin["sha256"] == source.get("markdown_sha256")),
                "pdf_bindings": pdf_pins,
                "pdf_binding_status": source.get("pdf_binding_status"),
            })
        instrument_rows.append({
            "canonical_instrument_id": instrument_id,
            "source_file_count": len(source_records),
            "sources": source_records,
            "integrated_relation_edges": {
                "outgoing": len(outgoing), "incoming": len(incoming),
                "outgoing_target_outside_37": sum(not e.get("target_in_37", False) for e in outgoing),
                "incoming_source_outside_37": sum(not e.get("source_in_37", False) for e in incoming),
                "operations_incident": dict(sorted(op_counts.items())),
                "all_discovery_edges_blocked_from_promotion": all(
                    e.get("final_acceptance_v13", {}).get("disposition") == "blocked_no_source_promotion"
                    for _, e in doc_edges
                ),
            },
            "gold_mapping": {
                "family_reference_count": sum(1 for x in gold_map if x.get("source_family_claim", "").startswith(instrument_id + "::")),
                "unique_families": sum(1 for x in gold_families if x.startswith(instrument_id + "::")),
                "protected_families_in_split_v4": sum(1 for x in protected_families if x.startswith(instrument_id + "::")),
            },
            "prior_candidate_map_v2_family_count": sum(1 for x in candidate_families if x.startswith(instrument_id + "::")),
            "relation_closure_status": "NOT_COMPLETE_GLOBAL_CLOSURE_UNVERIFIED",
            "split_for_new_questions": "NOT_ISSUED",
            "question_authoring_for_new_wave": "HELD_UNTIL_RELATION_AND_PROTECTED_SCOPE_GATES",
            "current_law_certified": False,
        })

    edge_rows = []
    for edge in edges:
        h = edge.get("historical_edge", {})
        v = edge.get("final_acceptance_v13", {})
        edge_rows.append({
            "edge_id": edge["edge_id"],
            "source_doc": edge["source_doc"], "source_in_37": edge.get("source_in_37"),
            "source_provision": h.get("source_provision"),
            "source_edition": h.get("source_edition"),
            "target_doc": edge["target_doc"], "target_in_37": edge.get("target_in_37"),
            "target_provisions": h.get("target_provisions"),
            "target_edition": h.get("target_edition"),
            "operation": edge.get("operation"), "scope_kind": h.get("scope_kind"),
            "operative_quote_sha256": h.get("operative_quote_sha256"),
            "evidence_snapshot_sha256": h.get("evidence", {}).get("snapshot_sha256"),
            "target_canonical_verified": v.get("target_canonical_verified"),
            "closure_complete": v.get("closure_complete"),
            "final_disposition": v.get("disposition", "not_reviewed_in_v13"),
            "admitted": v.get("admitted", False),
            "import_disposition": edge.get("import_disposition"),
        })

    queue_rows = [{
        "index": x.get("index"), "item": x.get("item"), "status": x.get("status"),
        "disposition": x.get("disposition"), "source_artifact": x.get("source"),
    } for x in final_queue]
    queue_counts = Counter(x["status"] for x in queue_rows)
    source_hash_counts = Counter((x["kind"], x["hash_match"]) for x in source_hash_results)
    edge_dispositions = Counter(x["final_disposition"] for x in edge_rows)
    out_counts = Counter(x["source_doc"] for x in edges)
    in_counts = Counter(x["target_doc"] for x in edges)
    docs_in_corpus = set(docs)
    missing_source = sorted(set(out_counts) - docs_in_corpus)
    missing_target = sorted(set(in_counts) - docs_in_corpus)
    gold_train = decisions.get("gold_reserved", 0)
    active_train = decisions.get("train", 0)

    summary = {
        "schema": "unified37-33-relation-closure-audit-v2",
        "as_of": "2026-11-02",
        "reviewer": "Codex /root; read-only reconciliation of pinned artifacts",
        "provider_calls": 0,
        "source_inventory": {
            "canonical_instruments": len(docs),
            "markdown_files": sum(x["kind"] == "markdown_source" for x in source_hash_results),
            "pdf_files": sum(x["kind"] == "pdf_source" for x in source_hash_results),
            "hash_match_counts": {f"{kind}:{'pass' if ok else 'fail'}": count for (kind, ok), count in sorted(source_hash_counts.items())},
            "all_source_hashes_match": bool(source_hash_results) and all(x["hash_match"] for x in source_hash_results),
        },
        "relation_discovery": {
            "integrated_edges": len(edges),
            "operations": discovery.get("integrated_summary", {}).get("operations", {}),
            "source_documents_missing_from_corpus": missing_source,
            "target_documents_missing_from_corpus": missing_target,
            "global_incoming_outgoing_closure_complete": discovery.get("integrated_summary", {}).get("coverage_complete", False),
            "edge_dispositions": dict(sorted(edge_dispositions.items())),
            "final_acceptance_obligations": len(queue_rows),
            "obligation_statuses": dict(sorted(queue_counts.items())),
        },
        "protected_scope": {
            "gold_family_mapping_rows": len(gold_map),
            "gold_unique_family_count_v2": len(gold_families),
            "protected_family_count_split_v4": len(protected_families),
            "current_v72_gold_reserved_rows": gold_train,
            "current_v72_train_rows": active_train,
            "v72_controller_train_ready": v72_summary.get("controller_train_ready"),
            "candidate_map_v2_family_count": len(candidate_families),
            "candidate_map_v2_gold_component_overlap": read_json("reports/question-pool-train-v1-relation-map-v2/summary.json").get("candidate_gold_component_overlap_count"),
            "new_question_split_issued": False,
        },
        "source_universe": {
            "structural_inventory_bodies": source_universe.get("inventory_records"),
            "semantic_answer_unit_denominator_verified": source_universe.get("semantic_answer_unit_denominator_verified"),
            "whole_corpus_normative_coverage_verified": source_universe.get("whole_corpus_normative_coverage_verified"),
            "source_relative_authoring_eligible_count_from_discovery": discovery.get("later_scope_summaries", {}).get("authoring", {}).get("eligible_count"),
            "eligible_is_not_split_or_train_admission": True,
        },
        "gate": "BLOCKED_RELATION_CLOSURE_AND_NEW_SPLIT_NOT_ISSUED",
        "question_authoring_for_requested_new_wave": "NOT_STARTED; source gate requires closed relation/protected-scope evidence",
        "train_admitted_new_questions": 0,
        "limitations": [
            "Existing 533 edges are historical discovery/integrated edges, not proof that all incoming/outgoing relations across 33 instruments and external targets were searched.",
            "The 5 source instruments and 2 target instruments missing from the 37-file corpus keep the graph open; empty incident-edge counts do not prove a document has no legal relations.",
            "Split v4 and relation-map v2 are prior scoped artifacts; neither assigns an exact current split witness to a new question batch.",
            "A prior broad-search command may have exposed a question-like field in tool output; Gold/heldout membership was not established. The observed content is excluded from all decisions. V2 uses only source/family/split metadata and makes no nonexposure claim.",
            "This audit does not certify current legal validity or whole-corpus semantic coverage.",
        ],
        "next_locked_actions": [
            "Resolve the 11 blocked final-acceptance-v13 obligations with source-backed payload and reverse-search evidence, preserving the 4 scoped resolutions as scoped only.",
            "Add or bind the 5 missing source and 2 missing target instruments in a new pinned source revision; then run bidirectional closure over all 33 plus external targets.",
            "Recompute protected Gold/heldout/source-group components against the exact new mapping; do not infer safety from missing registry rows.",
            "Issue exact split witnesses only for source units whose closure and protected-scope gates pass; then draft questions from those units and run the existing evidence/label/token gates.",
        ],
    }

    report_lines = [
        "# Unified37 — 33-instrument relation closure audit v2",
        "",
        "As of 2026-11-02. Codex local reconciliation; provider calls = 0. This is a new report revision and does not mutate OCR, corpus, Gold, heldout, or TRAIN artifacts.",
        "",
        "## Verified now",
        "",
        f"- Registry: {len(docs)} canonical instruments; source manifest contains {summary['source_inventory']['markdown_files']} Markdown and {summary['source_inventory']['pdf_files']} PDF files.",
        f"- File hash check: all selected source bytes match manifest = **{summary['source_inventory']['all_source_hashes_match']}**.",
        f"- Existing relation inventory: {len(edges)} integrated edges; {len(missing_source)} source instruments and {len(missing_target)} target instruments are outside the 37-file corpus.",
        f"- Final acceptance queue: {len(queue_rows)} obligations; statuses: `{dict(queue_counts)}`. The four resolved items remain scoped resolutions, not whole-graph closure.",
        f"- Protected scope metadata: {len(protected_families)} protected families in split-v4 audit; V72 records {gold_train} Gold-reserved and {active_train} current train decisions. New batch split issued: **no**.",
        "",
        "## Gate result",
        "",
        "**BLOCKED — relation closure is not complete, so no new split was issued and no new questions were drafted.** The old discovery manifest explicitly says incoming/outgoing closure for all 33 instruments and external targets is unverified; the 533 existing edges are not exhaustive closure proof.",
        "",
        "The 37/37 Markdown and 37/37 PDF source hashes match the unified37 source manifest. This proves byte identity for the selected files only; it does not prove their legal relations are exhaustive or current.",
        "",
        "## Per-instrument mapping",
        "",
        "See `instrument-map.jsonl` for every canonical instrument, source file/hash bindings, known inbound/outbound edge counts, missing endpoint counts, Gold/protected-family counts, and the explicit not-closed disposition. A zero edge count is labeled not closed, never ‘no amendments’.",
        "",
        "## Exact blockers and next actions",
        "",
        "See `closure-obligations.jsonl` for the 15 existing obligations and their source-backed dispositions. The unresolved work includes ND236 exact target/payload and reverse closure; all-marker closure for BCA and BXD; TT17/TT19 appendix payload verification; reverse searches for ND218/ND220; and ND135 target edition plus its incoming/outgoing chain. See `summary.json` for the full locked action list.",
        "",
        "## Gold/heldout and split handling",
        "",
        "Protected question wording exposure is uncertain because a prior broad search printed a question-like field. The previous audit revision is invalidated for its nonexposure claim; see the v1 disposition receipt. V2 excludes that observed content from decisions. Existing relation-map-v2 is `PASS_FAMILY_MAP_ONLY`, not an admission gate; split-v4 is scoped to its earlier 120-unit candidate set. Neither is reused as a witness for the next batch. No candidate is admitted by this audit.",
        "",
        "## Reproducibility",
        "",
        "Run `py -3 reports/unified37-33-relation-closure-audit-v2/build_audit.py` from the repository root. Then verify the hashes in `manifest.json`. This command only reads pinned inputs and writes this new report directory.",
        "",
    ]

    OUT.mkdir(parents=True, exist_ok=True)
    dump_jsonl(OUT / "instrument-map.jsonl", instrument_rows)
    dump_jsonl(OUT / "edge-map.jsonl", edge_rows)
    dump_jsonl(OUT / "closure-obligations.jsonl", queue_rows)
    dump_json(OUT / "source-hash-checks.json", source_hash_results)
    dump_json(OUT / "summary.json", summary)
    (OUT / "report.md").write_text("\n".join(report_lines), encoding="utf-8", newline="\n")

    input_paths = [manifest_rel, registry_rel, sources_rel, discovery_rel, closure_rel, protection_rel,
                   gold_map_rel, candidate_map_rel, v72_rel, v72_summary_rel, source_universe_rel,
                   final_queue_rel, "reports/question-pool-train-v1-relation-map-v2/summary.json",
                   "reports/unified37-33-relation-closure-audit-v1/disposition.json"]
    outputs = ["instrument-map.jsonl", "edge-map.jsonl", "closure-obligations.jsonl", "source-hash-checks.json", "summary.json", "report.md"]
    artifact_manifest = {
        "schema": "unified37-33-relation-closure-audit-manifest-v2",
        "inputs": {rel: sha(ROOT / rel) for rel in input_paths},
        "builder": {"path": str(Path(__file__).relative_to(ROOT)).replace("\\", "/"), "sha256": sha(Path(__file__))},
        "outputs": {name: sha(OUT / name) for name in outputs},
        "provider_calls": 0,
        "source_corpus_mutated": False,
        "protected_text_exposure_uncertain": True,
        "question_wording_used_for_decisions": False,
        "new_split_issued": False,
        "train_admitted": 0,
    }
    dump_json(OUT / "manifest.json", artifact_manifest)
    print(json.dumps({
        "output": str(OUT.relative_to(ROOT)),
        "instruments": len(instrument_rows), "edges": len(edge_rows),
        "source_file_hashes_pass": sum(x["hash_match"] for x in source_hash_results),
        "source_file_hashes_total": len(source_hash_results),
        "queue": dict(queue_counts), "gate": summary["gate"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
