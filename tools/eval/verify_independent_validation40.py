"""Read-only revalidation of frozen cases; write a separate preflight receipt."""
from __future__ import annotations

import hashlib
import json
import os
import math
from collections import Counter
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from tools.data.build_independent_validation40 import CORPUS, OUT, ROOT, UNIVERSE, readjl, sha
from tools.data.question_pool_train_v1_independent_validation import validate_independent_validation_cases
from tools.data.question_pool_train_v1_split_v4 import build_relation_components
from traffic_rag.runtime.onnx_reranker import _candidate_text

BASELINE = ROOT / "reports/question-pool-train-v1-independent-validation40-baseline-v2"
RECEIPT = ROOT / "reports/question-pool-train-v1-independent-validation40-preflight-v2"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")


def verify() -> dict:
    um = json.loads((UNIVERSE / "manifest.json").read_text(encoding="utf-8"))
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    baseline_manifest = json.loads((BASELINE / "manifest.json").read_text(encoding="utf-8"))
    for folder, doc in ((UNIVERSE, um), (OUT, manifest), (BASELINE, baseline_manifest)):
        for name, expected in doc["outputs"].items():
            if sha(folder / name) != expected:
                raise ValueError(f"output_hash_mismatch:{folder.name}/{name}")
    lineage = Path(os.environ["TEMP"]) / "gp-train-v1-v2-lineage"
    pins = {
        "split-v4-manifest": ROOT / "reports/question-pool-train-v1-split-v4/manifest.json",
        "split-v4-component-registry": ROOT / "reports/question-pool-train-v1-split-v4/component-registry.json",
        "split-v4-source-relation-closure": ROOT / "reports/question-pool-train-v1-split-v4/source-relation-closure.json",
        "relation-family-decisions": ROOT / "reports/reranker-source-correction-20261027/relations-v2/family-decisions.json",
        "relation-edges": ROOT / "reports/reranker-source-correction-20261027/relations-v2/relation-edges.json",
        "corpus-v1-chunks": CORPUS,
        "old-v2-bundle-manifest": lineage / "manifest.json",
        "old-v2-train-jsonl": lineage / "train.jsonl",
        "old-v2-validation-jsonl": lineage / "validation.jsonl",
        "v72-decisions": ROOT / "reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl",
        "reconciliation-registry": ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl",
        "prior-split-manifest": ROOT / "reports/synthetic-500-20261025/split-manifest.json",
    }
    for name, path in pins.items():
        if sha(path) != um["inputs"][name]:
            raise ValueError(f"upstream_pin_mismatch:{name}")
    for name, expected in manifest["inputs"].items():
        path = {"corpus": CORPUS, "universe_manifest": UNIVERSE / "manifest.json",
            "old_v2_train": lineage / "train.jsonl", "old_v2_validation": lineage / "validation.jsonl",
            "prior_case_manifest": ROOT / "reports/question-pool-train-v1-independent-validation40-v1/manifest.json"}.get(name)
        if path is None and name.startswith("current_"):
            path = ROOT / "reports/question-pool-train-v1-dataset-v1" / name.removeprefix("current_")
        if path is None or sha(path) != expected:
            raise ValueError(f"case_input_hash_mismatch:{name}")
    cases = readjl(OUT / "validation.jsonl")
    source_rows = readjl(CORPUS)
    chunks = {r["chunk_id"]: r for r in source_rows}
    decisions = json.loads(pins["relation-family-decisions"].read_text(encoding="utf-8"))
    edges = json.loads(pins["relation-edges"].read_text(encoding="utf-8"))
    components, _ = build_relation_components(source_rows, decisions, edges)
    universe = {r["canonical_family"]: r for r in readjl(UNIVERSE / "candidate-families.jsonl")}
    closure = json.loads(pins["split-v4-source-relation-closure"].read_text(encoding="utf-8"))
    forbidden = set(closure["protected_gold_families"])
    query_set = set()
    def family(cid: str) -> str:
        return "::".join(cid.split("::")[:2]).replace("-P1::", "::").replace("-P2::", "::")
    for split in ("train", "validation"):
        for row in readjl(lineage / f"{split}.jsonl"):
            query_set.add(row.get("query", ""))
            # All candidate exposures count, including negatives.
            passages = [row.get("positive", {})]
            for key in ("additional_positives", "hard_negatives", "candidates"):
                passages.extend(row.get(key, []))
            for passage in passages:
                if isinstance(passage, dict) and passage.get("chunk_id"):
                    forbidden.add(family(passage["chunk_id"]))
    for component in json.loads(pins["split-v4-component-registry"].read_text(encoding="utf-8")):
        forbidden.update(component["canonical_families"])
    prior = json.loads(pins["prior-split-manifest"].read_text(encoding="utf-8"))
    for group in prior["groups"]:
        if group["split"] in ("validation", "test"):
            forbidden.update(group["families"])
    for name in ("train.jsonl", "validation.jsonl"):
        path = ROOT / "reports/question-pool-train-v1-dataset-v1" / name
        if path.exists():
            query_set.update(r.get("query", "") for r in readjl(path))
    for case in cases:
        bound = case["source_bindings"][0]
        original = universe[bound["canonical_family"]]
        if original["component_families"] != components[bound["canonical_family"]]:
            raise ValueError("relation_universe_changed")
    gate = validate_independent_validation_cases(cases, chunks_by_id=chunks,
        component_by_family=components, forbidden_families=forbidden, forbidden_queries=query_set)
    if gate["gate"] != "PASS_INDEPENDENT_VALIDATION_CASESET":
        raise ValueError(gate["gate"])
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    token_rows = []
    for case in cases:
        cid = case["relevant_chunk_ids"][0]
        passage = _candidate_text(chunks[cid])
        quote = case["required_facts"][0]["source_quote"]
        if quote not in passage:
            raise ValueError(f"quote_not_in_actual_runtime_passage:{cid}")
        encoding = tokenizer.encode(case["query"], passage)
        if len(encoding.ids) > 384:
            raise ValueError(f"runtime_positive_truncated:{cid}")
        token_rows.append({"case_id": case["case_id"], "chunk_id": cid,
            "pair_tokens": len(encoding.ids), "quote_visible": True,
            "runtime_passage_sha256": hashlib.sha256(passage.encode("utf-8")).hexdigest()})
    if baseline_manifest["inputs"]["validation_sha256"] != sha(OUT / "validation.jsonl"):
        raise ValueError("baseline_case_hash_mismatch")
    if baseline_manifest["inputs"]["corpus_sha256"] != sha(CORPUS):
        raise ValueError("baseline_corpus_hash_mismatch")
    results = readjl(BASELINE / "per-query.jsonl")
    by_case = {r["case_id"]: r for r in results}
    if len(by_case) != len(cases) or set(by_case) != {c["case_id"] for c in cases}:
        raise ValueError("baseline_case_set_mismatch")
    pools = []
    for case in cases:
        row = by_case[case["case_id"]]
        pool = row["candidate_pool_ids"]
        if row["query"] != case["query"] or len(pool) != 50 or len(set(pool)) != 50 or any(cid not in chunks for cid in pool):
            raise ValueError("candidate_pool_identity_or_size_mismatch")
        pools.append({"case_id": case["case_id"], "query": case["query"],
            "candidate_pool_ids": pool,
            "candidate_text_hashes": {cid: hashlib.sha256(_candidate_text(chunks[cid]).encode("utf-8")).hexdigest() for cid in pool},
            "labels": {cid: "positive" for cid in case["relevant_chunk_ids"]},
            "unlisted_candidate_labels": "unlabeled"})
    # Paired retrieval-versus-reranking diagnostic on the same frozen cases;
    # this is not a newly trained candidate-versus-baseline comparison.
    rng = np.random.default_rng(20261101)
    indices = rng.integers(0, len(results), size=(10000, len(results)))
    paired = {}
    for metric in ("mrr", "ndcg"):
        def gain(rank):
            if rank is None or rank > 10:
                return 0.0
            return 1 / rank if metric == "mrr" else 1 / math.log2(rank + 1)
        deltas = np.array([gain(row["reranked_first_relevant_rank"]) - gain(row["candidate_first_relevant_rank"]) for row in results])
        means = deltas[indices].mean(axis=1)
        paired[metric] = {"mean_delta": float(deltas.mean()),
            "ci95_percentile": [float(v) for v in np.quantile(means, [0.025, 0.975])],
            "resamples": 10000, "seed": 20261101}
    contract = json.loads((BASELINE / "selection-contract.json").read_text(encoding="utf-8"))
    summary = {**gate, "gate": "PASS_INDEPENDENT_VALIDATION40_PREFLIGHT",
        "candidate_pools_frozen": True, "candidate_count": sum(len(p["candidate_pool_ids"]) for p in pools),
        "runtime_pair_token_max": max(r["pair_tokens"] for r in token_rows),
        "runtime_quote_visible_count": len(token_rows), "tokenizer_sha256": sha(TOKENIZER),
        "document_distribution": dict(Counter(c["expected_doc_ids"][0].removesuffix("-P1").removesuffix("-P2") for c in cases)),
        "source_independence": "Pinned source-relation closure recomputed; old model-v2 all-candidate train/validation exposure and protected/prior evaluation/current train components excluded",
        "limits": ["40 direct single-intent cases; not a full-domain or conversational benchmark", "One verified positive per case; unjudged alternatives are unlabeled", "No whole-PDF fidelity recertification or current-law validity certification"],
        "reviewer": "Codex /root", "test_contents_opened": False, "train_promoted": False,
        "paired_bootstrap_retrieval_vs_reranking": paired,
        "model_selection_feasibility_gate": contract["feasibility_gate"],
        "candidate_selection_allowed": contract["candidate_selection_allowed"],
        "headroom_disposition": "Do not lower the locked +0.02 nDCG target after observing the baseline; preserve this easy validation as a regression anchor. No new model selected."}
    if RECEIPT.exists():
        raise ValueError("immutable_receipt_exists_use_new_revision")
    RECEIPT.mkdir(parents=True)
    outputs = {"summary.json": summary, "token-visibility.json": token_rows, "candidate-pools.json": pools}
    for name, value in outputs.items():
        (RECEIPT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt_manifest = {"schema": "independent-validation40-preflight-manifest-v1",
        "inputs": {"case_manifest": sha(OUT / "manifest.json"), "baseline_manifest": sha(BASELINE / "manifest.json"),
            "tokenizer": sha(TOKENIZER), "verifier": sha(Path(__file__))},
        "outputs": {name: sha(RECEIPT / name) for name in outputs}, "provider_calls": 0}
    (RECEIPT / "manifest.json").write_text(json.dumps(receipt_manifest, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
