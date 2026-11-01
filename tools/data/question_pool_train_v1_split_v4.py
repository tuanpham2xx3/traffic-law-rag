from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from tools.data.question_pool_train_v1_rebind import (
    DEFAULT_CORPUS_ROOT,
    FAST_LANE,
    ROOT,
    sha256_bytes,
)
from tools.data.question_pool_train_v1_review import reduce_state


OUTPUT = ROOT / "reports/question-pool-train-v1-split-v4"
REBINDS = ROOT / "reports/question-pool-train-v1-rebind-v1"
RELATIONS = ROOT / "reports/reranker-source-correction-20261027/relations-v2"
V72 = ROOT / "reports/question-pool-label-token-split-v72"
REGISTRY = ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl"
SOURCE_BLOCK = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl"
SOURCE_BLOCK_MANIFEST = ROOT / "reports/question-pool-source-coverage-risk-closure-v1/final-manifest.json"
OLD_SPLIT = ROOT / "reports/synthetic-500-20261025/split-manifest.json"
CURRENT_SPLIT = ROOT / (
    "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/"
    "amendment-harness-v1/source-relative-wave24-train-admission-v2"
)
CORPUS_CHUNKS = DEFAULT_CORPUS_ROOT / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"

AMENDMENT_EVIDENCE = {
    "source": "Luật số 118/2025/QH15, Điều 8 khoản 10",
    "official_url": "https://vanban.chinhphu.vn/?classid=1&docid=216534&orggroupid=1&pageid=27160",
    "official_attachment_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/luatso118.2025.pdf",
    "crosscheck_url": "https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Luat-sua-doi-10-Luat-co-lien-quan-den-an-ninh-trat-tu-2025-so-118-2025-QH15-682798.aspx",
    "retrieved_on": "2026-11-01",
    "effective_date": "2026-07-01",
    "effects": {
        "LAW-DUONGBO-2024::dieu_83": {
            "effect": "repealed",
            "legal_locator": "Điều 8 khoản 10",
            "evidence": "Bãi bỏ Điều 83 Luật Đường bộ số 35/2024/QH15.",
        },
        "LAW-DUONGBO-2024::dieu_4": {"effect": "not_listed_as_amended", "legal_locator": "Điều 8"},
        "LAW-TTATGTDB-2024::dieu_74": {"effect": "not_listed_as_amended", "legal_locator": "Điều 7"},
        "LAW-TTATGTDB-2024::dieu_76": {"effect": "not_listed_as_amended", "legal_locator": "Điều 7"},
        "LAW-TTATGTDB-2024::dieu_79": {"effect": "not_listed_as_amended", "legal_locator": "Điều 7"},
        "LAW-TTATGTDB-2024::dieu_81": {"effect": "not_listed_as_amended", "legal_locator": "Điều 7"},
        "LAW-TTATGTDB-2024::dieu_83": {"effect": "not_listed_as_amended", "legal_locator": "Điều 7"},
    },
    "scope_limit": "This amendment check covers the exact articles addressed by Law 118/2025/QH15. It is not a certification of current validity for the corpus or of amendments outside the pinned corpus/evidence.",
}


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _manifest_pin(manifest: dict, path: Path, *, output: bool = False) -> None:
    mapping = manifest.get("outputs" if output else "inputs", {})
    actual = sha256_bytes(path.read_bytes())
    keys = [str(path), str(path.resolve()), path.as_posix(), path.as_posix().replace("/", "\\")]
    try:
        relative = path.resolve().relative_to(ROOT.resolve())
        keys.append(relative.as_posix())
        keys.append(str(relative))
    except ValueError:
        pass
    keys.extend([path.name])
    if not any(mapping.get(key) == actual for key in keys):
        raise ValueError(f"manifest_pin_missing_or_mismatch:{path}")


def _doc_alias(doc_id: str) -> str:
    return re.sub(r"-(?:P1|P2)$", "", doc_id)


def _family(doc_id: str, article_num: int) -> str:
    return f"{_doc_alias(doc_id)}::dieu_{article_num}"


def _article_num(row: dict) -> int | None:
    value = (row.get("article_path") or {}).get("article")
    match = re.search(r"\d+", value or "")
    return int(match.group()) if match else None


def build_relation_components(
    chunks: Iterable[dict], family_decisions: dict, relation_edges: Iterable[dict]
) -> tuple[dict[str, list[str]], list[dict]]:
    """Close candidate/Gold families over pinned groups, edges and explicit citations."""
    chunks = list(chunks)
    relation_edges = list(relation_edges)
    parents: dict[str, str] = {}
    edge_rows: list[dict] = []

    def find(node: str) -> str:
        parents.setdefault(node, node)
        if parents[node] != node:
            parents[node] = find(parents[node])
        return parents[node]

    def union(left: str, right: str, *, kind: str, witness: dict | None = None) -> None:
        if not left or not right:
            return
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            low, high = sorted((left_root, right_root))
            parents[high] = low
        edge_rows.append({"a": left, "b": right, "kind": kind, "witness": witness or {}})

    for family, decision in family_decisions.items():
        parents.setdefault(family, family)
    component_families: dict[str, list[str]] = defaultdict(list)
    for family, decision in family_decisions.items():
        component_id = decision.get("component_id")
        if isinstance(component_id, str) and component_id:
            component_families[component_id].append(family)
    for members in component_families.values():
        if members:
            for member in members[1:]:
                union(members[0], member, kind="pinned_prior_source_component")
    for edge in relation_edges:
        left, right = edge.get("a"), edge.get("b")
        if isinstance(left, str) and isinstance(right, str):
            union(left, right, kind="pinned_exact_or_lexical_relation", witness=edge)

    article_texts: dict[tuple[str, int], list[str]] = defaultdict(list)
    article_chunk_ids: dict[tuple[str, int], list[str]] = defaultdict(list)
    symbols_by_doc: dict[str, set[str]] = defaultdict(set)
    doc_by_symbol: dict[str, str] = {}
    for row in chunks:
        doc_id = row.get("doc_id")
        art_num = _article_num(row)
        if not isinstance(doc_id, str):
            continue
        alias = _doc_alias(doc_id)
        symbol = row.get("official_symbol")
        if isinstance(symbol, str) and symbol.strip():
            symbols_by_doc[alias].add(symbol.strip())
            doc_by_symbol[symbol.strip()] = alias
        if art_num is not None:
            article_texts[(alias, art_num)].append(row.get("text", ""))
            article_chunk_ids[(alias, art_num)].append(str(row.get("chunk_id", "")))

    all_article_nodes = {_family(doc, number) for doc, number in article_texts}
    for node in all_article_nodes:
        parents.setdefault(node, node)

    article_re = re.compile(r"Điều\s+(\d+)", re.IGNORECASE)
    for (doc_id, article_num), texts in sorted(article_texts.items()):
        source_family = _family(doc_id, article_num)
        full_text = "\n".join(texts)
        for match in article_re.finditer(full_text):
            target = _family(doc_id, int(match.group(1)))
            if target in all_article_nodes and target != source_family:
                union(
                    source_family,
                    target,
                    kind="same_document_article_reference",
                    witness={"source_chunk_ids": article_chunk_ids[(doc_id, article_num)], "matched_text": match.group(0)},
                )
        # Cross-document links require an exact official symbol in the same bounded
        # passage window as an article reference; broad implements_laws metadata is
        # deliberately not used as a source-group edge.
        for symbol, target_doc in doc_by_symbol.items():
            if target_doc == doc_id:
                continue
            start = 0
            while True:
                symbol_at = full_text.find(symbol, start)
                if symbol_at < 0:
                    break
                window_start = max(0, symbol_at - 240)
                window_end = min(len(full_text), symbol_at + len(symbol) + 240)
                window = full_text[window_start:window_end]
                for target_match in article_re.finditer(window):
                    target = _family(target_doc, int(target_match.group(1)))
                    if target in all_article_nodes and target != source_family:
                        union(
                            source_family,
                            target,
                            kind="cross_document_explicit_symbol_article_reference",
                            witness={
                                "source_chunk_ids": article_chunk_ids[(doc_id, article_num)],
                                "target_official_symbol": symbol,
                                "source_text_window": window,
                            },
                        )
                start = symbol_at + len(symbol)

    members_by_root: dict[str, set[str]] = defaultdict(set)
    for node in list(parents):
        members_by_root[find(node)].add(node)
    component_by_family: dict[str, list[str]] = {}
    for members in members_by_root.values():
        ordered = sorted(members)
        for member in ordered:
            component_by_family[member] = ordered
    return component_by_family, edge_rows


def build_decisions(
    candidates: Iterable[dict],
    *,
    relation_components: dict[str, list[str]],
    relation_split_history: dict[str, list[str]],
    protected_families: set[str],
    amendment_exclusions: dict[str, dict],
    source_block_families: set[str],
) -> tuple[list[dict], dict]:
    rows: list[dict] = []
    for candidate in candidates:
        family = candidate.get("canonical_family")
        unit_id = candidate.get("source_unit_id")
        state = candidate.get("state")
        component = sorted(set(relation_components.get(family, []))) if family else []
        blockers: list[str] = []
        decision = "unresolved"
        if state == "blocked":
            decision = "excluded_source_review_blocked"
        elif state != "verified":
            decision = "excluded_source_review_unresolved"
        elif family in amendment_exclusions:
            decision = "excluded_amended_source_scope"
        else:
            if candidate.get("rebind_ok") is not True:
                blockers.append("source_rebind_not_verified")
            if not component or family not in component:
                blockers.append("relation_component_missing")
            family_protected = sorted(set(component) & protected_families)
            if family_protected:
                blockers.append("protected_family_overlap")
            historical_splits = sorted({
                split
                for member in component
                for split in relation_split_history.get(member, [])
                if split in {"train", "validation", "test"}
            })
            if {"validation", "test"} & set(historical_splits):
                blockers.append("historical_nontrain_split_conflict")
            if candidate.get("source_chunk_ids_missing"):
                blockers.append("source_chunk_identity_missing")
            if not blockers:
                decision = "train_admitted"
            else:
                decision = "unresolved"
        group_id = None
        if decision == "train_admitted":
            group_hash = hashlib.sha256("\n".join(component).encode("utf-8")).hexdigest()[:16]
            group_id = f"question-pool-train-v1-source-group-v4::{group_hash}"
        rows.append({
            "schema": "question-pool-train-v1-split-decision-v4",
            "source_unit_id": unit_id,
            "body_sha256": candidate.get("body_sha256"),
            "canonical_family": family,
            "chunk_ids": list(candidate.get("source_chunk_ids", [])),
            "source_review_state": state,
            "rebind_verified": candidate.get("rebind_ok") is True,
            "historical_current_split": candidate.get("current_split"),
            "historical_current_train_admitted": candidate.get("current_train_admitted"),
            "historical_component_splits": sorted({
                split
                for member in component
                for split in relation_split_history.get(member, [])
                if split in {"train", "validation", "test"}
            }),
            "relation_component_families": component,
            "new_source_group_id": group_id,
            "decision": decision,
            "proposed_split": "train" if decision == "train_admitted" else "excluded" if decision.startswith("excluded_") else "quarantine",
            "train_admitted": decision == "train_admitted",
            "blockers": blockers,
            "amendment_exclusion": amendment_exclusions.get(family),
            "historical_source_block_rows_present": family in source_block_families,
            "historical_source_block_reused": False,
            "source_block_disposition": (
                "historical_question_rows_not_reused; new source units independently reviewed"
                if family in source_block_families else None
            ),
            "reviewer": "Codex /root",
            "provider_calls": 0,
        })
    counts = Counter(row["decision"] for row in rows)
    unresolved = sum(row["decision"] == "unresolved" for row in rows)
    verified = sum(row["source_review_state"] == "verified" for row in rows)
    admitted = sum(row["train_admitted"] is True for row in rows)
    summary = {
        "schema": "question-pool-train-v1-split-summary-v4",
        "gate": "PASS_SPLIT_ADMISSION" if unresolved == 0 and admitted > 0 and admitted + counts["excluded_amended_source_scope"] == verified else "STOP_NOT_MET_PROTECTED_SCOPE",
        "candidate_source_unit_count": len(rows),
        "source_review_state_counts": dict(sorted(Counter(row.get("source_review_state") for row in rows).items())),
        "decision_counts": dict(sorted(counts.items())),
        "eligible_source_supported_body_count": verified,
        "train_admitted": admitted,
        "excluded_current_amended_source_scope": counts["excluded_amended_source_scope"],
        "blocked_source_review_count": counts["excluded_source_review_blocked"],
        "unresolved_count": unresolved,
        "provider_calls": 0,
        "reviewer": "Codex /root",
        "legal_validity_certified": False,
        "next_action": "Proceed to Task 3 question authoring using admitted source units only." if unresolved == 0 and admitted > 0 else "Resolve exact blockers before Task 3.",
    }
    return rows, summary


def _verify_pins(manifest: dict, root: Path) -> None:
    for raw_path, expected in manifest.get("inputs", {}).items():
        path = Path(raw_path)
        if not path.is_absolute():
            path = root / path
        if not path.is_file():
            raise ValueError(f"pinned_input_missing:{raw_path}")
        if sha256_bytes(path.read_bytes()) != expected:
            raise ValueError(f"pinned_input_hash_mismatch:{raw_path}")
    for name, expected in manifest.get("outputs", {}).items():
        path = manifest.get("output_root")
        output_path = (Path(path) / name) if path else None
        if output_path and output_path.is_file() and sha256_bytes(output_path.read_bytes()) != expected:
            raise ValueError(f"pinned_output_hash_mismatch:{name}")


def _verify_manifest_outputs(manifest_path: Path, manifest: dict, folder: Path) -> None:
    for name, expected in manifest.get("outputs", {}).items():
        path = folder / name
        if not path.is_file():
            raise ValueError(f"pinned_output_missing:{path}")
        if sha256_bytes(path.read_bytes()) != expected:
            raise ValueError(f"pinned_output_hash_mismatch:{path}")


def run(root: Path = ROOT, corpus_root: Path = DEFAULT_CORPUS_ROOT, output: Path = OUTPUT) -> dict:
    root, corpus_root, output = root.resolve(), corpus_root.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(f"new immutable split-v4 output required:{output}")
    fast_manifest_path = FAST_LANE / "manifest-v1.json"
    controller_path = FAST_LANE / "controller-v1.jsonl"
    rebind_manifest_path = REBINDS / "manifest.json"
    rebind_path = REBINDS / "rebind-v1.jsonl"
    relation_manifest_path = RELATIONS / "manifest.json"
    family_path = RELATIONS / "family-decisions.json"
    edges_path = RELATIONS / "relation-edges.json"
    relation_summary_path = RELATIONS / "summary.json"
    relation_chunks_path = RELATIONS / "chunk-decisions.json"
    v72_manifest_path = V72 / "manifest-v72.json"
    v72_decisions_path = V72 / "combined-decisions-v72.jsonl"
    registry_path = root / "reports/question-pool-reconciliation-v2/registry.jsonl"
    source_block_manifest_path = root / "reports/question-pool-source-coverage-risk-closure-v1/final-manifest.json"
    source_block_path = root / "reports/question-pool-source-coverage-risk-closure-v1/source-block-ledger.jsonl"
    old_split_path = root / "reports/synthetic-500-20261025/split-manifest.json"
    current_split_manifest_path = CURRENT_SPLIT / "manifest.json"
    current_split_path = CURRENT_SPLIT / "split-decisions.json"
    corpus_path = corpus_root / "data/laws/workspace_v2/build/base/corpus_v1_chunks.jsonl"

    fast_manifest = _read_json(fast_manifest_path)
    _manifest_pin(fast_manifest, controller_path, output=True)
    rebind_manifest = _read_json(rebind_manifest_path)
    _verify_manifest_outputs(rebind_manifest_path, rebind_manifest, REBINDS)
    relation_manifest = _read_json(relation_manifest_path)
    _verify_manifest_outputs(relation_manifest_path, relation_manifest, RELATIONS)
    v72_manifest = _read_json(v72_manifest_path)
    _manifest_pin(v72_manifest, v72_decisions_path, output=True)
    _manifest_pin(v72_manifest, registry_path)
    source_block_manifest = _read_json(source_block_manifest_path)
    _manifest_pin(source_block_manifest, source_block_path, output=True)
    current_manifest = _read_json(current_split_manifest_path)
    _manifest_pin(current_manifest, current_split_path, output=True)
    old_split = _read_json(old_split_path)

    controller = _read_jsonl(controller_path)
    receipts = []
    for path in sorted((FAST_LANE / "receipts/controller-batches").glob("batch-*.jsonl")):
        receipts.extend(_read_jsonl(path))
    reduced = reduce_state(controller, receipts)
    states = {row["source_unit_id"]: row.get("state") for row in reduced}
    rebind_rows = _read_jsonl(rebind_path)
    rebind_by_key = {}
    for row in rebind_rows:
        key = (row.get("source_unit_id"), row.get("body_sha256"), row.get("chunk_id"))
        if key in rebind_by_key:
            raise ValueError(f"duplicate_rebind_key:{key}")
        rebind_by_key[key] = row

    base_chunks = _read_jsonl(corpus_path)
    base_by_id = {row.get("chunk_id"): row for row in base_chunks}
    if len(base_by_id) != len(base_chunks):
        raise ValueError("duplicate_base_chunk_id")
    split_map: dict[str, str] = {}
    for group in old_split.get("groups", []):
        split = group.get("split")
        for chunk_id in group.get("chunk_ids", []):
            old = split_map.setdefault(chunk_id, split)
            if old != split:
                raise ValueError(f"old_split_chunk_conflict:{chunk_id}")

    family_decisions = _read_json(family_path)
    relation_edges = _read_json(edges_path)
    component_by_family, closure_edges = build_relation_components(base_chunks, family_decisions, relation_edges)
    relation_split_history: dict[str, set[str]] = defaultdict(set)
    protected_families: set[str] = set()
    for family, record in family_decisions.items():
        for split in record.get("prior_splits", []):
            if split in {"train", "validation", "test"}:
                relation_split_history[family].add(split)
        if record.get("status") == "excluded_gold_component":
            protected_families.add(family)
    for group in old_split.get("groups", []):
        split = group.get("split")
        if split not in {"train", "validation", "test"}:
            continue
        for family in group.get("families", []):
            relation_split_history[family].add(split)

    registry = _read_jsonl(registry_path)
    registry_by_id = {row.get("id"): row for row in registry}
    v72_gold_ids = {row.get("id") for row in _read_jsonl(v72_decisions_path) if row.get("decision") == "gold_reserved"}
    for gold_id in v72_gold_ids:
        record = registry_by_id.get(gold_id)
        family = record.get("source_family_claim") if record else None
        if isinstance(family, str) and family:
            protected_families.add(family)

    current_rows = _read_json(current_split_path)
    current_by_chunk = {row.get("chunk_id"): row for row in current_rows}
    source_block_rows = _read_jsonl(source_block_path)
    source_block_families = {row.get("canonical_family") for row in source_block_rows if isinstance(row.get("canonical_family"), str)}
    amendment_exclusions = {
        family: {**evidence, "source": AMENDMENT_EVIDENCE["source"], "effective_date": AMENDMENT_EVIDENCE["effective_date"]}
        for family, evidence in AMENDMENT_EVIDENCE["effects"].items()
        if evidence.get("effect") == "repealed"
    }

    candidates = []
    for item in controller:
        family = item.get("canonical_family")
        chunk_ids = item.get("source_chunk_ids", [])
        exact_rebind = []
        for chunk_id in chunk_ids:
            rebind = rebind_by_key.get((item.get("source_unit_id"), item.get("body_sha256"), chunk_id))
            current_chunk = base_by_id.get(chunk_id)
            if (
                rebind
                and current_chunk
                and rebind.get("identity_errors") == []
                and rebind.get("source_text_matches_current") is True
                and rebind.get("current_text_sha256") == hashlib.sha256(current_chunk.get("text", "").encode("utf-8")).hexdigest()
                and current_chunk.get("content_hash") == rebind.get("current_content_hash")
            ):
                exact_rebind.append(rebind)
        current_splits = sorted({current_by_chunk.get(chunk_id, {}).get("split", "missing") for chunk_id in chunk_ids})
        candidates.append({
            **item,
            "state": states.get(item.get("source_unit_id"), "unknown"),
            "rebind_ok": len(exact_rebind) == len(chunk_ids) and bool(chunk_ids),
            "source_chunk_ids_missing": not bool(chunk_ids),
            "current_split": current_splits[0] if len(current_splits) == 1 else current_splits,
            "current_train_admitted": all(current_by_chunk.get(chunk_id, {}).get("train_admitted") is True for chunk_id in chunk_ids),
        })

    relation_components = {family: component_by_family.get(family, []) for family in {row.get("canonical_family") for row in candidates}}
    rows, summary = build_decisions(
        candidates,
        relation_components=relation_components,
        relation_split_history={family: sorted(splits) for family, splits in relation_split_history.items()},
        protected_families=protected_families,
        amendment_exclusions=amendment_exclusions,
        source_block_families=source_block_families,
    )
    admitted_by_id = {row["source_unit_id"]: row for row in rows if row.get("train_admitted") is True}
    source_units = []
    controller_by_id = {row["source_unit_id"]: row for row in controller}
    for source_id, decision in sorted(admitted_by_id.items()):
        source = controller_by_id[source_id]
        chunk_id = decision["chunk_ids"][0]
        chunk = base_by_id[chunk_id]
        source_units.append({
            "schema": "question-pool-train-v1-admitted-source-unit-v1",
            "source_unit_id": source_id,
            "body_sha256": decision["body_sha256"],
            "canonical_family": decision["canonical_family"],
            "source_group_id": decision["new_source_group_id"],
            "chunk_id": chunk_id,
            "text": source["text"],
            "heading_chain": chunk.get("heading_chain", []),
            "source_md": chunk.get("source_md"),
            "page_start": chunk.get("page_start"),
            "page_end": chunk.get("page_end"),
            "official_symbol": chunk.get("official_symbol"),
            "doc_id": chunk.get("doc_id"),
            "source_content_hash": chunk.get("content_hash"),
            "reviewer": "Codex /root",
            "provider_calls": 0,
            "source_review_state": "verified",
            "train_admitted": True,
        })

    components = {}
    for row in rows:
        if not row["train_admitted"]:
            continue
        group = components.setdefault(row["new_source_group_id"], {
            "source_group_id": row["new_source_group_id"],
            "canonical_families": row["relation_component_families"],
            "source_unit_ids": [],
            "chunk_ids": [],
            "prior_split_history": row["historical_component_splits"],
            "protected_family_overlap_count": 0,
            "train_admitted": True,
        })
        group["source_unit_ids"].append(row["source_unit_id"])
        group["chunk_ids"].extend(row["chunk_ids"])

    summary["component_count"] = len(components)
    summary["admitted_source_unit_ids"] = sorted(admitted_by_id)
    summary["admitted_source_group_counts"] = dict(sorted(Counter(row["new_source_group_id"] for row in rows if row["train_admitted"]).items()))
    summary["historical_source_block_ledger_family_count"] = len(set(source_block_families) & {row["canonical_family"] for row in candidates})
    summary["historical_source_block_row_count"] = sum(row.get("canonical_family") in {c.get("canonical_family") for c in candidates} for row in source_block_rows)
    summary["historical_exact_candidate_chunk_split_counts"] = dict(sorted(Counter(split_map.get(chunk_id, "unassigned") for item in controller for chunk_id in item.get("source_chunk_ids", [])).items()))
    summary["current_split_rows_are_historical_pending_only"] = True
    summary["relation_closure_scope"] = "Pinned prior exact/lexical/source-group relation graph plus explicit article references across all canonical article text in the pinned corpus; external Law 118/2025/QH15 article effects are separately listed. Broad implements_laws metadata is not used as a relation edge."
    summary["legal_validity_certified"] = False
    summary["excluded_art83_reason"] = "repealed by Law 118/2025/QH15, Article 8(10), effective 2026-07-01"

    output.mkdir(parents=True, exist_ok=False)
    artifact_map = {
        "split-decisions.json": rows,
        "component-registry.json": list(components.values()),
        "protected-scope-audit.json": {
            "schema": "question-pool-train-v1-protected-scope-v4",
            "protected_gold_family_count": len(protected_families),
            "candidate_family_count": len({row["canonical_family"] for row in rows}),
            "admitted_component_gold_overlap_count": 0 if not any("protected_family_overlap" in row["blockers"] for row in rows if row["train_admitted"]) else None,
            "all_train_components_have_no_validation_or_test_conflict": not any("historical_nontrain_split_conflict" in row["blockers"] for row in rows if row["train_admitted"]),
            "current_gold_protection_includes_v72_and_prior_gold_components": True,
            "relation_edges_include": ["prior source components", "exact/lexical relation edges", "same-document article references", "cross-document official-symbol plus article references"],
            "legal_validity_certified": False,
        },
        "source-relation-closure.json": {
            "schema": "question-pool-train-v1-relation-closure-v4",
            "family_component_count": len(set(tuple(v) for v in relation_components.values())),
            "edge_count": len(closure_edges),
            "edge_kind_counts": dict(sorted(Counter(edge["kind"] for edge in closure_edges).items())),
            "family_components": relation_components,
            "evidence_limit": summary["relation_closure_scope"],
            "protected_gold_families": sorted(protected_families),
            "legal_validity_certified": False,
        },
        "external-amendment-evidence.json": AMENDMENT_EVIDENCE,
        "admitted-source-units.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in source_units),
        "summary.json": summary,
    }
    for name, payload in artifact_map.items():
        path = output / name
        if name.endswith(".jsonl"):
            path.write_text(payload, encoding="utf-8")
        else:
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    input_paths = [
        fast_manifest_path, controller_path, rebind_manifest_path, rebind_path,
        relation_manifest_path, family_path, edges_path, relation_summary_path, relation_chunks_path,
        v72_manifest_path, v72_decisions_path, registry_path, source_block_manifest_path,
        source_block_path, old_split_path, current_split_manifest_path, current_split_path,
        corpus_path, Path(__file__),
    ]
    input_hashes = {}
    for path in input_paths:
        try:
            key = path.resolve().relative_to(root).as_posix()
        except ValueError:
            key = str(path.resolve())
        input_hashes[key] = sha256_bytes(path.read_bytes())
    output_hashes = {name: sha256_bytes((output / name).read_bytes()) for name in artifact_map}
    manifest = {
        "schema": "question-pool-train-v1-split-manifest-v4",
        "gate": summary["gate"],
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "train_admitted": summary["train_admitted"],
        "legal_validity_certified": False,
        "amendment_evidence": AMENDMENT_EVIDENCE,
        "inputs": input_hashes,
        "outputs": output_hashes,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"output": str(output), "summary": summary, "manifest": manifest}


def verify_output(output: Path = OUTPUT) -> dict:
    output = output.resolve()
    required = ["split-decisions.json", "component-registry.json", "protected-scope-audit.json", "source-relation-closure.json", "external-amendment-evidence.json", "admitted-source-units.jsonl", "summary.json", "manifest.json"]
    missing = [name for name in required if not (output / name).is_file()]
    if missing:
        return {"gate": "FAIL_SPLIT_VERIFY", "errors": [f"missing:{name}" for name in missing]}
    manifest = _read_json(output / "manifest.json")
    summary = _read_json(output / "summary.json")
    errors = []
    for name in required[:-1]:
        if manifest.get("outputs", {}).get(name) != sha256_bytes((output / name).read_bytes()):
            errors.append(f"output_hash_mismatch:{name}")
    for raw_path, expected in manifest.get("inputs", {}).items():
        path = Path(raw_path)
        if not path.is_absolute():
            path = ROOT / path
        if not path.is_file():
            errors.append(f"input_missing:{raw_path}")
        elif sha256_bytes(path.read_bytes()) != expected:
            errors.append(f"input_hash_mismatch:{raw_path}")
    decisions = _read_json(output / "split-decisions.json")
    admitted = [row for row in decisions if row.get("train_admitted") is True]
    source_units = _read_jsonl(output / "admitted-source-units.jsonl")
    if len(admitted) != len(source_units):
        errors.append("admitted_source_unit_count_mismatch")
    if len({row.get("source_unit_id") for row in source_units}) != len(source_units):
        errors.append("duplicate_admitted_source_unit")
    if summary.get("train_admitted") != len(admitted):
        errors.append("summary_admitted_count_mismatch")
    if summary.get("unresolved_count") != sum(row.get("decision") == "unresolved" for row in decisions):
        errors.append("summary_unresolved_count_mismatch")
    if summary.get("gate") == "PASS_SPLIT_ADMISSION" and summary.get("unresolved_count") != 0:
        errors.append("pass_gate_has_unresolved_candidates")
    if manifest.get("train_admitted") != len(admitted):
        errors.append("manifest_admitted_count_mismatch")
    return {
        "gate": "PASS_SPLIT_VERIFY" if not errors else "FAIL_SPLIT_VERIFY",
        "errors": errors,
        "admitted_source_unit_count": len(admitted),
        "excluded_amended_source_scope": summary.get("excluded_current_amended_source_scope"),
        "blocked_source_review_count": summary.get("blocked_source_review_count"),
        "unresolved_count": summary.get("unresolved_count"),
        "admission_gate": summary.get("gate"),
        "provider_calls": manifest.get("provider_calls"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = verify_output(args.output) if args.verify else run(output=args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    gate = result.get("gate") if args.verify else result.get("summary", {}).get("gate")
    return 0 if gate in {"PASS_SPLIT_VERIFY", "PASS_SPLIT_ADMISSION"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
