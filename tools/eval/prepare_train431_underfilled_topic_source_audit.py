"""Discover additional eligible source units for underfilled eval-v2 topics."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R6 = ROOT / "reports/all33-coverage-v2-r6"
TRAIN = ROOT / "reports/train431-learning-curve-v1/01-harness-preflight/bundle-v4/S431/train-pairs.jsonl"
OLD_SPLIT = ROOT / "reports/train332-freeze-v1/split-decisions.json"
CURRENT_VALIDATION = ROOT / "reports/train432-ready-to-train-v1/13-frozen-context-evaluation-v2/validation.jsonl"
PREVIOUS_PACKET = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v4/candidate-source-review.jsonl"
OUT = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v5"
TOPIC_MAP = {
    "procedures_documents": "registration_plates",
    "penalties_enforcement": "sanctions_violations",
    "validity_amendment": "amendment_validity",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]):
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--per-topic", type=int, default=20)
    args = parser.parse_args()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit(f"Refusing to overwrite immutable output: {out}")
    if not 1 <= args.per_topic <= 100:
        raise ValueError("per_topic_out_of_range")

    units_path = R6 / "02-answer-units/answer-units.jsonl"
    components_path = R6 / "03-components/components.jsonl"
    memberships_path = R6 / "03-components/unit-membership.jsonl"
    units, components, memberships = read_jsonl(units_path), read_jsonl(components_path), read_jsonl(memberships_path)
    member_by_unit = {r["unit_id"]: r for r in memberships}
    component_by_id = {r["component_id"]: r for r in components}
    train_families = {r.get("canonical_family") for r in read_jsonl(TRAIN) if r.get("canonical_family")}
    old_rows = read_json(OLD_SPLIT)
    known_eval = {r.get("canonical_family") for r in old_rows if r.get("split") in {"gold_blocked", "heldout", "validation", "test"} and r.get("canonical_family")}
    validation_families = set()
    for row in read_jsonl(CURRENT_VALIDATION):
        instrument = row.get("version_scope", {}).get("instrument_id")
        evidence = row.get("positive_evidence") or [{}]
        parent = " ".join(str(x) for x in evidence[0].get("parent_quotes", []))
        if instrument and parent.startswith("Điều "):
            digits = "".join(c for c in parent[5:].split(".")[0] if c.isdigit())
            if digits:
                validation_families.add(f"{instrument}::dieu_{int(digits)}")
    protected = train_families | known_eval | validation_families
    previous_ids = {r["unit_id"] for r in read_jsonl(PREVIOUS_PACKET)}

    excluded_components = {c["component_id"] for c in components
                           if c.get("disposition") != "candidate"
                           or (c.get("disposition") == "candidate" and set(c.get("families", [])) & protected)}
    available = [u for u in units if u.get("disposition") == "eligible"
                 and member_by_unit[u["unit_id"]].get("component_disposition") == "candidate"
                 and member_by_unit[u["unit_id"]]["component_id"] not in excluded_components
                 and u["unit_id"] not in previous_ids]

    selected = []
    coverage = {}
    for structural_topic, eval_topic in TOPIC_MAP.items():
        candidates = [u for u in available if u.get("topic") == structural_topic]
        candidates.sort(key=lambda u: (u.get("priority") != "A", u["instrument_id"], u["family"], u["unit_id"]))
        chosen, seen_components, seen_families = [], set(), set()
        for unit in candidates:
            member = member_by_unit[unit["unit_id"]]
            component_id = member["component_id"]
            if component_id in seen_components or unit["family"] in seen_families:
                continue
            chosen.append(unit)
            seen_components.add(component_id)
            seen_families.add(unit["family"])
            if len(chosen) >= args.per_topic:
                break
        coverage[eval_topic] = {
            "structural_topic": structural_topic,
            "eligible_units_after_protection": len(candidates),
            "distinct_component_family_candidates": len(chosen),
        }
        for unit in chosen:
            member = member_by_unit[unit["unit_id"]]
            comp = component_by_id[member["component_id"]]
            selected.append({
                "audit_topic_hypothesis": eval_topic,
                "structural_topic": structural_topic,
                "unit_id": unit["unit_id"], "component_id": member["component_id"],
                "family": unit["family"], "instrument_id": unit["instrument_id"],
                "article": unit.get("article"), "clause": unit.get("clause"), "point": unit.get("point"),
                "appendix": unit.get("appendix"), "physical_pages": unit.get("physical_pages"),
                "source_id": unit["source_id"], "source_md": unit["source_md"],
                "source_sha256": unit["source_sha256"], "quote_sha256": unit["quote_sha256"],
                "heading_context": unit.get("heading_context", ""),
                "inherited_clause_context": unit.get("inherited_clause_context", ""),
                "quote": unit.get("quote", ""), "raw_quote": unit.get("raw_quote", ""),
                "unit_disposition": unit.get("disposition"), "semantic_reviewed": unit.get("semantic_reviewed"),
                "component_families": comp.get("families", []),
                "train431_exact_family_overlap": False, "known_eval_exact_family_overlap": False,
                "authoring_authorized": False,
            })

    out.mkdir(parents=True)
    write_jsonl(out / "candidate-source-review.jsonl", selected)
    summary = {
        "schema": "train431-underfilled-topic-source-audit-v1",
        "gate": "HOLD_INDEPENDENT_SOURCE_REVIEW_REQUIRED",
        "passed": False,
        "candidate_rows": len(selected),
        "topic_coverage": coverage,
        "locked_test_content_read": False,
        "provider_calls": 0, "optimizer_steps": 0,
        "questions_created": 0, "pool_labels_created": 0, "authoring_authorized": False,
        "interpretation": "R6 structural-topic labels are discovery hints only. This packet adds no facts, questions, split assignments, or admissions; independent topic/source/PDF and semantic-neighbor review is required.",
        "remaining_gates": ["independent review of every candidate", "PDF hash/page and passage checks", "semantic overlap review", "locked-test component protection", "freeze split before any question authoring"],
    }
    (out / "STATUS.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = {"answer_units": sha(units_path), "components": sha(components_path), "memberships": sha(memberships_path),
              "train431_pairs": sha(TRAIN), "historical_split_registry": sha(OLD_SPLIT),
              "current_validation": sha(CURRENT_VALIDATION), "previous_candidate_packet": sha(PREVIOUS_PACKET),
              "candidate_builder": sha(Path(__file__))}
    outputs = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    (out / "manifest.json").write_text(json.dumps({"schema": "train431-underfilled-topic-source-audit-manifest-v1",
        "input_hashes": inputs, "output_hashes": outputs, "locked_test_content_read": False,
        "provider_calls": 0, "optimizer_steps": 0}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
