"""Create-only independent C/D rank/source verification; no provider or serving calls."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from traffic_eval.gold_v2.core import load_cases
from traffic_rag.runtime.aspect_evidence_reservation import reserve_evidence
from tools.eval.benchmark_reranker_ab import _summarize, legal_unit_id, score_ranking
from tools.eval.next_identity_retrieval import MODEL_SHA, RETRIEVER_SHA, validate_sources

ROOT = Path("reports/semantic-input-allocation-v1")
ARMS = ("baseline", "candidate_c", "candidate_d")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_selection(arms: dict, corpus: dict) -> dict:
    if set(arms) != set(ARMS):
        raise ValueError("wrong_arm_inventory")
    by_arm = {}
    for arm in ARMS:
        cases = arms[arm]["cases"]
        by_arm[arm] = {row["id"]: row for row in cases}
        if len(by_arm[arm]) != len(cases):
            raise ValueError("duplicate_pack_identity")
    if any(set(by_arm[arm]) != set(by_arm["baseline"]) for arm in ARMS):
        raise ValueError("arm_pack_case_mismatch")
    reservations = 0
    for cid in by_arm["baseline"]:
        c, d = by_arm["candidate_c"][cid], by_arm["candidate_d"][cid]
        for field in ("global_ranked_pool_ids", "per_channel_pool_ids"):
            if c[field] != d[field]:
                raise ValueError("C_D_scored_pool_or_channels_differ")
        if c["retrieval"]["candidate_pool_ids"] != d["retrieval"]["candidate_pool_ids"] or c["retrieval"]["reranker"] != d["retrieval"]["reranker"]:
            raise ValueError("C_D_pool_or_reranker_differ")
        for arm in ARMS:
            pack = by_arm[arm][cid]
            pool_ids = pack["retrieval"]["candidate_pool_ids"]
            if len(pool_ids) > 50 or len(set(pool_ids)) != len(pool_ids) or any(i not in corpus for i in pool_ids):
                raise ValueError("unattested_or_duplicate_pool")
            predicted = reserve_evidence([corpus[i] for i in pool_ids], pack["global_ranked_pool_ids"],
                pack["per_channel_pool_ids"], enabled=arm == "candidate_d")
            if [row["chunk_id"] for row in predicted] != pack["retrieval"]["retrieved_chunk_ids"]:
                raise ValueError("reservation_selection_mismatch")
            proofs = {r["chunk_id"]: r["evidence_reservation_provenance"] for r in predicted}
            if proofs != pack["reservation_provenance"]:
                raise ValueError("reservation_provenance_mismatch")
            if arm == "candidate_d":
                rank = pack["global_ranked_pool_ids"]
                if pack["retrieval"]["retrieved_chunk_ids"][:6] != rank[:6]:
                    raise ValueError("protected_global_prefix_changed")
                counts = {}
                for source_id, proof in proofs.items():
                    if proof["selection"] != "aspect_reserved":
                        continue
                    channel = proof["reserved_channel"]
                    if channel == "original" or source_id not in pack["per_channel_pool_ids"][channel] or source_id in rank[:6]:
                        raise ValueError("invalid_aspect_reservation")
                    counts[channel] = counts.get(channel, 0) + 1
                    reservations += 1
                if any(count > 2 for count in counts.values()):
                    raise ValueError("aspect_quota_exceeded")
    return {"shared_C_D_pool_global_rank_channel_pins": True, "protected_global_first6": True,
            "reservation_occurrences": reservations, "reservation_membership_not_semantic_coverage": True,
            "full_structural_allocation_reconstructed": False,
            "structural_allocation_limit": "Filtered per-channel pool IDs omit dropped candidates and seed provenance; full RRF/neighbor construction cannot be independently reconstructed from exported packs."}


def gates(summary: dict, baseline: dict) -> dict:
    return {"recall20_ge_99pct": summary["stable_recall_at_20"] >= .99,
            "allhit10_ge_90pct": summary["stable_all_hit_at_10"] >= .90,
            "mrr_no_drop": summary["stable_mrr_at_10"] >= baseline["stable_mrr_at_10"],
            "ndcg_no_drop": summary["stable_ndcg_at_10"] >= baseline["stable_ndcg_at_10"],
            "no_reranker_fallback": summary["reranker_fallbacks"] == 0}


def verify_usage(usage: dict, root: Path) -> dict:
    jobs = read(root / "review-jobs.json")
    expected = 24 + 90 + len(jobs)
    if len(jobs) > 90 or type(usage["attempts"]) is not int or usage["attempts"] != expected or expected > 204:
        raise ValueError("provider_budget_or_denominator")
    if sum(row["attempts"] for row in usage["runs"]) != expected:
        raise ValueError("usage_run_sum_mismatch")
    actual_paths = set()
    for row in usage["runs"]:
        path = Path(row["path"])
        if not path.resolve().is_relative_to(root.resolve()) or sha(path) != row["sha256"]:
            raise ValueError("provider_usage_source_drift")
        payload = read(path)
        records = payload["results"]
        if (row["attempts"] != len(records) or row["provider"] != "antigravity"
                or payload["provider"] != row["provider"] or payload["model"] != row["model"]
                or sum(r.get("ok") is True for r in records) != row["ok"]):
            raise ValueError("provider_usage_record_mismatch")
        if path.resolve() in actual_paths:
            raise ValueError("duplicate_provider_run")
        actual_paths.add(path.resolve())
    required = { (root / name).resolve() for name in ("control-results.json", "proposal-results.json", "review-results.json") }
    if actual_paths != required:
        raise ValueError("wrong_provider_campaign_runs")
    return {"attempts": expected, "budget": 204, "review_jobs": len(jobs),
            "successful_records": sum(row["ok"] for row in usage["runs"]), "usage_files_pinned": True}


def finalize(root: Path = ROOT) -> dict:
    if (root / "verification.json").exists() or (root / "RESULT.md").exists():
        raise ValueError("immutable_result_exists")
    result, sources, request, usage = (read(root / n) for n in ("result.json", "sources.json", "retrieval-request.json", "provider-usage.json"))
    paths = {"corpus.jsonl": Path("reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl"),
        "dev.yaml": Path("reports/final-acceptance-next-v1/gold/dev.yaml"),
        "validation.yaml": Path("reports/final-acceptance-next-v1/gold/validation.yaml"), "plans.json": root / "plans.json",
        "aspect_allocation.py": Path("traffic_rag/runtime/aspect_allocation.py"),
        "aspect_evidence_reservation.py": Path("traffic_rag/runtime/aspect_evidence_reservation.py"),
        "semantic_query_proposals.py": Path("traffic_rag/runtime/semantic_query_proposals.py"),
        "query_aspects.py": Path("traffic_rag/runtime/query_aspects.py"),
        "benchmark_reranker_ab.py": Path("tools/eval/benchmark_reranker_ab.py"),
        "semantic_retrieval_benchmark.py": Path("tools/eval/semantic_retrieval_benchmark.py")}
    if set(request["input_pins"]) != set(paths) or any(sha(p) != request["input_pins"][n] for n, p in paths.items()):
        raise ValueError("experiment_source_drift")
    if request["model_sha"] != MODEL_SHA or request["retriever_sha"] != RETRIEVER_SHA:
        raise ValueError("model_or_live_retriever_drift")
    if request.get("provider_calls_in_retrieval") != 0 or request.get("serving_mutations") != 0 or request.get("retries") != 0:
        raise ValueError("request_scope_violation")
    provenance = result["input_provenance"]
    remote = request["remote_root"]
    input_hashes = provenance["inputs"]
    for name in ("corpus.jsonl", "dev.yaml", "validation.yaml"):
        if input_hashes.get(remote + "/" + name) != request["input_pins"][name]:
            raise ValueError("remote_input_provenance_drift")
    if input_hashes.get("/home/daytona/traffic-rag/models/legal-reranker-v2-int8/model-int8.onnx") != MODEL_SHA:
        raise ValueError("remote_model_provenance_drift")
    for name in ("plans.json", "aspect_allocation.py", "aspect_evidence_reservation.py", "semantic_query_proposals.py", "semantic_retrieval_benchmark.py"):
        if result["extra_pins"].get(remote + "/" + name) != request["input_pins"][name]:
            raise ValueError("remote_code_or_plan_provenance_drift")
    for name in ("query_aspects.py", "benchmark_reranker_ab.py"):
        if provenance["code_pins"].get(remote + "/" + name) != request["input_pins"][name]:
            raise ValueError("remote_loaded_code_provenance_drift")
    if provenance["code_pins"].get("/home/daytona/traffic-rag/app/current/traffic_rag/runtime/retriever.py") != RETRIEVER_SHA:
        raise ValueError("remote_loaded_retriever_drift")
    if result.get("provider_calls_in_retrieval") != 0 or result.get("serving_mutations") != 0 or result.get("promoted") is not False:
        raise ValueError("result_scope_violation")
    cases = load_cases([paths["dev.yaml"], paths["validation.yaml"]])
    by_case = {case["id"]: case for case in cases}
    raw_corpus = [json.loads(line) for line in paths["corpus.jsonl"].read_text(encoding="utf-8").splitlines()]
    corpus = {r["chunk_id"]: r for r in raw_corpus}
    if len(corpus) != len(raw_corpus) or len(corpus) != 5613:
        raise ValueError("wrong_candidate_corpus")
    if set(result["rows"]) != set(ARMS) or set(result["summary"]) != set(ARMS):
        raise ValueError("wrong_arm_inventory")
    validations = {}
    for arm, rows in result["rows"].items():
        validations[arm] = validate_sources(result, sources["arms"][arm], cases, corpus)
        packs = {p["id"]: p for p in sources["arms"][arm]["cases"]}
        for pack in packs.values():
            date = str(by_case[pack["id"]].get("as_of_date") or "") or None
            if pack.get("as_of_date") != date or pack["retrieval"].get("query_date") != date:
                raise ValueError("query_date_provenance_drift")
        for row in rows:
            pack = packs[row["id"]]
            if row["post_rerank"] != pack["retrieval"]["retrieved_chunk_ids"] or row["pre_rerank_top50"] != pack["retrieval"]["candidate_pool_ids"]:
                raise ValueError("metric_rank_source_pack_mismatch")
            if row["reranker"] != pack["retrieval"]["reranker"] or row["latency_ms"] != pack["retrieval"]["latency_ms"]:
                raise ValueError("metric_runtime_meta_source_pack_mismatch")
            if row["metrics"] != score_ranking(row["expected"], row["post_rerank"]) or row["candidate_pool_metrics"] != score_ranking(row["expected"], row["pre_rerank_top50"], cutoffs=(10, 20, 50)):
                raise ValueError("metric_mismatch")
        if _summarize(rows) != result["summary"][arm]:
            raise ValueError("summary_mismatch")
    selection = verify_selection(sources["arms"], corpus)
    old_root = Path("reports/multi-intent-allocation-v1")
    old_result, old_sources = read(old_root / "result.json"), read(old_root / "sources.json")
    old = {row["id"]: row for row in old_result["rows"]["baseline"]}
    for row in result["rows"]["baseline"]:
        if any(row[k] != old[row["id"]][k] for k in ("expected", "post_rerank", "pre_rerank_top50", "metrics", "candidate_pool_metrics")):
            raise ValueError("baseline_rank_parity_failed")
    old_packs = {p["id"]: p for p in old_sources["arms"]["baseline"]["cases"]}
    for pack in sources["arms"]["baseline"]["cases"]:
        if any(pack["retrieval"][k] != old_packs[pack["id"]]["retrieval"][k] for k in ("retrieved_chunk_ids", "candidate_pool_ids")):
            raise ValueError("baseline_full90_source_parity_failed")
    usage_proof = verify_usage(usage, root)
    base = result["summary"]["baseline"]
    gate_results = {arm: gates(summary, base) for arm, summary in result["summary"].items()}
    units = {legal_unit_id(cid) for cid in corpus}
    misses = {}
    for arm, rows in result["rows"].items():
        misses[arm] = []
        for row in rows:
            if row["metrics"]["stable_all_hit_at_10"] == 1:
                continue
            expected = {legal_unit_id(cid) for cid in row["expected"]}
            misses[arm].append({"id": row["id"], "missing_corpus": sorted(expected - units),
                "missing_pool50": sorted(expected - {legal_unit_id(cid) for cid in row["pre_rerank_top50"]}),
                "missing_top10": sorted(expected - {legal_unit_id(cid) for cid in row["post_rerank"][:10]})})
    verification = {"version": "semantic-allocation-verification-v1", "promoted": False,
        "fresh_human_approval": False, "semantic_coverage_verified": False, "not_full_flow": True,
        "serving_changes": 0, "usage": usage_proof, "validations": validations, "selection": selection,
        "baseline_full90_rank_parity": True, "gates": gate_results, "misses": misses,
        "eligible_retrieval_candidates": [a for a in ("candidate_c", "candidate_d") if all(gate_results[a].values())],
        "artifact_pins": {str(p): sha(p) for p in [*(root / n for n in ("result.json", "sources.json", "retrieval-request.json", "provider-usage.json")), old_root / "result.json", old_root / "sources.json", Path(__file__)]}}
    lines = ["# Semantic input C/D allocation — shadow only", "",
        "90 original queries / 87 answerable per arm; source-attested candidate5613 edition.",
        f"Provider attempts: {usage_proof['attempts']}/204, including 24 controls, 90 proposals and {usage_proof['review_jobs']} reviews. Zero retrieval provider calls or serving changes.",
        "Query-proposal/review validity and reservation membership are NOT semantic/legal coverage.", "",
        "| Arm | Recall20 | All-hit10 | MRR10 | nDCG10 | P95 ms | Fallback |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for arm in ARMS:
        s = result["summary"][arm]
        lines.append(f"| {arm} | {s['stable_recall_at_20']:.2%} | {s['stable_all_hit_at_10']:.2%} | {s['stable_mrr_at_10']:.4f} | {s['stable_ndcg_at_10']:.4f} | {s['latency_ms_p95']:.0f} | {s['reranker_fallbacks']} |")
    lines += ["", "## Decision", "", "Eligible retrieval candidates: " + str(verification["eligible_retrieval_candidates"]) + ".",
        "Thresholds unchanged: Recall20≥99%, all-hit10≥90%, MRR/nDCG no baseline drop, zero reranker fallback.",
        "No promotion or full-flow/human acceptance is claimed.", "", "## Verification and limits", "",
        "Every raw rank metric, source body/metadata hash and summary was recomputed; all90 baseline ranks match the prior experiment.",
        "C/D share the same pool and original-query global ranking; D protected6/quota/channel membership and exact frozen-module selection were independently checked.",
        "Full structural RRF/neighbor pool construction is NOT independently reconstructed: filtered channel exports omit dropped candidates and structural seed provenance.",
        "Fixed warmed execution ordering confounds latency; times exclude provider intake and are not chat E2E latency.",
        "Inspected development/validation is not an unseen holdout; structural proximity is not applicability.",
        "Full-flow support/completeness, false refusal, dialogue, PDF and load gates remain separate."]
    with (root / "verification.json").open("x", encoding="utf-8") as stream:
        json.dump(verification, stream, ensure_ascii=False, indent=2)
    with (root / "RESULT.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")
    return verification


if __name__ == "__main__":
    print(json.dumps(finalize(), ensure_ascii=True))
