"""Bind the frozen semantic taxonomy to eligible source families for a 12-packet pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DOC_SCOPE = {"ND-156-2024", "ND-176-2024"}
STYLES = ("direct", "natural_language", "noisy", "multi_intent")
PILOT_SIZE = 12


def _intent(flags: list[str]) -> str:
    precedence = (
        ("amendment_or_validity", "validity_or_amendment"),
        ("condition_or_exception", "condition_or_exception"),
        ("numeric_threshold", "numeric_threshold"),
        ("cross_reference", "referenced_requirement"),
        ("enumeration", "enumerate_requirements"),
    )
    return next((intent for flag, intent in precedence if flag in flags), "general_rule")


def build_authoring_packets(
    taxonomy: dict[str, Any], eligible_rows: list[dict[str, Any]],
    answer_units: list[dict[str, Any]], chunks: list[dict[str, Any]],
) -> dict[str, Any]:
    issues = []
    if taxonomy.get("schema") != "amendment-semantic-taxonomy-v1":
        issues.append("taxonomy_schema_invalid")
    if taxonomy.get("frozen") is not True:
        issues.append("taxonomy_not_frozen")
    topics = set(taxonomy.get("topics") or [])
    dimensions = set(taxonomy.get("complexity_dimensions") or [])
    if not topics or not dimensions:
        issues.append("taxonomy_dimensions_missing")

    eligible = {row.get("canonical_family"): row for row in eligible_rows
                if row.get("doc_id") in DOC_SCOPE
                and row.get("disposition") == "eligible_for_authoring_review"
                and row.get("current_split") == "quarantine"
                and row.get("train_admitted") is False}
    chunks_by_text: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for chunk in chunks:
        if chunk.get("doc_id") in DOC_SCOPE and isinstance(chunk.get("text"), str):
            chunks_by_text[chunk["text"]].append(chunk)

    candidates = []
    seen_units = set()
    for unit in answer_units:
        family = unit.get("article_family")
        if family not in eligible or unit.get("instrument") not in DOC_SCOPE:
            continue
        if unit.get("disposition") != "normative_answer_unit" or unit.get("topic") not in topics:
            continue
        unit_id = unit.get("unit_id")
        if unit_id in seen_units:
            continue
        seen_units.add(unit_id)
        exact = [chunk for chunk in chunks_by_text.get(unit.get("text"), [])
                 if chunk.get("doc_id") == unit.get("instrument")]
        if not exact:
            continue
        chunk = sorted(exact, key=lambda row: row.get("chunk_id", ""))[0]
        revision = chunk.get("source_revision_sha256")
        if not SHA256_RE.fullmatch(str(revision)):
            issues.append("source_revision_invalid")
            continue
        flags = unit.get("complexity_flags") or []
        if any(flag not in dimensions for flag in flags):
            issues.append("unit_complexity_outside_taxonomy")
            continue
        candidates.append({"unit": unit, "chunk": chunk, "intent": _intent(flags)})

    # Keep one exact, information-rich answer unit per canonical family.
    family_best = {}
    for item in candidates:
        family = item["unit"]["article_family"]
        rank = (item["unit"].get("complexity_score", 0), len(item["unit"].get("text", "")),
                item["unit"].get("unit_id", ""))
        if family not in family_best or rank > family_best[family][0]:
            family_best[family] = (rank, item)
    remaining = [value[1] for _, value in sorted(family_best.items())]

    # Greedy diversity: prioritize unseen topic, document and intent, then complexity.
    selected = []
    topic_counts: Counter[str] = Counter()
    doc_counts: Counter[str] = Counter()
    intent_counts: Counter[str] = Counter()
    while remaining and len(selected) < PILOT_SIZE:
        best = max(remaining, key=lambda item: (
            topic_counts[item["unit"]["topic"]] == 0,
            doc_counts[item["unit"]["instrument"]] == 0,
            intent_counts[item["intent"]] == 0,
            -topic_counts[item["unit"]["topic"]],
            -doc_counts[item["unit"]["instrument"]],
            item["unit"].get("complexity_score", 0),
            item["unit"]["article_family"],
        ))
        remaining.remove(best)
        selected.append(best)
        topic_counts[best["unit"]["topic"]] += 1
        doc_counts[best["unit"]["instrument"]] += 1
        intent_counts[best["intent"]] += 1

    packets = []
    for index, item in enumerate(selected):
        unit, chunk = item["unit"], item["chunk"]
        packets.append({
            "schema": "amendment-authoring-packet-v2",
            "packet_id": f"authoring-v2-{index + 1:02d}",
            "canonical_family": unit["article_family"], "answer_unit_id": unit["unit_id"],
            "doc_id": unit["instrument"], "topic": unit["topic"],
            "proposed_intent": item["intent"], "assigned_style": STYLES[index % len(STYLES)],
            "complexity_score": unit.get("complexity_score"),
            "complexity_flags": unit.get("complexity_flags") or [],
            "source": {
                "chunk_id": chunk["chunk_id"], "passage": chunk["text"],
                "passage_sha256": hashlib.sha256(chunk["text"].encode("utf-8")).hexdigest(),
                "source_revision_sha256": chunk["source_revision_sha256"],
                "source_edition": chunk.get("source_edition"), "source_md": chunk.get("source_md"),
                "page_start": chunk.get("page_start"), "page_end": chunk.get("page_end"),
                "article_path": chunk.get("article_path"),
                "exact_answer_unit_match": True,
            },
            "eligibility": eligible[unit["article_family"]],
            "authoring_requirements": {
                "query": "pending", "required_facts_with_exact_quotes": "pending",
                "positive_partial_negative_unlabeled": "pending",
                "pair384": "pending", "review_provenance": "pending",
            },
            "review_status": "pending_author_and_label_review",
            "train_admitted": False,
        })
    if len(packets) < PILOT_SIZE:
        issues.append("fewer_than_12_eligible_exact_families")
    if len({row["canonical_family"] for row in packets}) != len(packets):
        issues.append("duplicate_packet_family")
    if len({row["doc_id"] for row in packets}) < 2:
        issues.append("document_diversity_missing")
    if len({row["topic"] for row in packets}) < 3:
        issues.append("topic_diversity_below_three")
    passed = not issues and len(packets) == PILOT_SIZE
    return {
        "schema": "amendment-authoring-packets-audit-v2",
        "gate": "PASS_AUTHORING_PACKETS" if passed else "STOP_NOT_MET_AUTHORING_PACKETS",
        "passed": passed, "packets": packets,
        "metrics": {"packets": len(packets), "families": len({p["canonical_family"] for p in packets}),
                    "documents": dict(Counter(p["doc_id"] for p in packets)),
                    "topics": dict(Counter(p["topic"] for p in packets)),
                    "intents": dict(Counter(p["proposed_intent"] for p in packets)),
                    "styles": dict(Counter(p["assigned_style"] for p in packets))},
        "issues": sorted(set(issues)), "train_admitted": False,
    }


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _verify_manifest(root: Path, directory: Path) -> list[str]:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    issues = []
    for group in ("outputs", "inputs"):
        for name, expected in (manifest.get(group) or {}).items():
            path = directory / name if group == "outputs" else root / name
            if not path.is_file() or _sha(path) != expected:
                issues.append(f"{directory.name}:{group}:{name}")
    parent = manifest.get("parent") or {}
    if parent:
        path = root / parent["path"] / "manifest.json"
        if not path.is_file() or _sha(path) != parent.get("manifest_sha256"):
            issues.append(f"{directory.name}:parent")
    return issues


def export_packets(*, root: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError(f"create_only_output_exists:{output}")
    harness = root / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1"
    coverage = harness / "coverage-inventory-v2"
    eligibility = harness / "authoring-eligibility-v1"
    chunks_dir = harness / "train-chunk-revision-v2"
    manifest_issues = (_verify_manifest(root, coverage) + _verify_manifest(root, eligibility)
                       + _verify_manifest(root, chunks_dir))
    taxonomy_path = coverage / "taxonomy.json"
    eligible_path = eligibility / "eligible-authoring-families.jsonl"
    units_path = coverage / "answer-units.jsonl"
    chunks_path = chunks_dir / "chunks.jsonl"
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    result = build_authoring_packets(taxonomy, _jsonl(eligible_path), _jsonl(units_path), _jsonl(chunks_path))
    if manifest_issues:
        result["issues"] = sorted(set(result["issues"] + ["input_manifest_not_reproducible"]))
        result["gate"] = "STOP_NOT_MET_AUTHORING_PACKETS"
        result["passed"] = False
    result["input_manifest_issues"] = manifest_issues
    if not result["passed"]:
        raise RuntimeError("authoring_packet_gate_failed:" + ",".join(result["issues"] + manifest_issues))

    output.mkdir(parents=True)
    packets_path = output / "authoring-packets.jsonl"
    packets_path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                                    for row in result["packets"]), encoding="utf-8")
    binding = {
        "schema": "amendment-authoring-taxonomy-binding-v2",
        "taxonomy_schema": taxonomy["schema"], "taxonomy_frozen": taxonomy["frozen"],
        "taxonomy_sha256": _sha(taxonomy_path), "eligibility_sha256": _sha(eligible_path),
        "taxonomy_topics": taxonomy["topics"],
        "policy": "frozen semantic topic basis plus authoring eligibility; no old P2 taxonomy",
        "questions_or_labels_authored": 0, "train_admitted": False,
    }
    binding_path = output / "taxonomy-binding.json"
    binding_path.write_text(json.dumps(binding, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    audit = {key: value for key, value in result.items() if key != "packets"}
    audit_path = output / "audit.json"
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    source_paths = [taxonomy_path, eligible_path, units_path, chunks_path,
                    coverage / "manifest.json", eligibility / "manifest.json", chunks_dir / "manifest.json"]
    manifest = {
        "schema": "amendment-authoring-packets-manifest-v2", "create_only": True,
        "gate": result["gate"],
        "outputs": {path.name: _sha(path) for path in (packets_path, binding_path, audit_path)},
        "sources": {str(path.resolve()): _sha(path) for path in source_paths},
        "questions_or_labels_authored": 0, "train_admitted": False,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export_packets(root=args.root.resolve(), output=args.output.resolve()), ensure_ascii=False))


if __name__ == "__main__":
    main()
