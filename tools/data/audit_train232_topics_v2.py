"""Create a hash-bound, metadata-only topic revision for the 232-query TRAIN draft."""
from __future__ import annotations

import copy
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
HARNESS = HERE / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1"
SOURCE = HARNESS / "source-relative-question-train232-query-diacritics-v2"
TAXONOMY = HARNESS / "coverage-inventory-v2/taxonomy.json"
OUTPUT = HARNESS / "source-relative-question-train232-topic-audit-v1"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_json(value: object) -> str:
    return sha_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def mapping() -> dict[str, tuple[str, str, str]]:
    """id -> assigned topic, disposition, concise intent-grounded rationale code."""
    out: dict[str, tuple[str, str, str]] = {}

    def put(topic: str, disposition: str, rationale: str, ids: str) -> None:
        for ident in ids.split():
            if ident in out:
                raise ValueError(f"duplicate topic decision: {ident}")
            out[ident] = (topic, disposition, rationale)

    # Retire the legacy broad bucket by reviewing each query/fact/positive.
    put("infrastructure_safety", "legacy_topic_mapped", "cargo_transport_safety", "s500_0011 s500_0173 s500_0248 s500_0303 s500_0460")
    put("other_normative", "legacy_topic_mapped", "accident_duties_or_general_road_safety_principle", "s500_0054 s500_0096 s500_0211 s500_0318 s500_0424 s500_0494")

    # Clear query-intent / required-fact / positive-passage reclassifications.
    put("fees_finance", "reclassify", "compensation_budget_or_public_fund_finance", "authoring-v3-02 authoring-v3-10 authoring-v3-04 authoring-v3-11 next50-099 wave-b-06 wave-b-07 next50-060")
    put("other_normative", "reclassify", "auction_subject_or_school_compliance_rule", "authoring-wave-10 wave-b-05 amendment-wave-021")
    put("state_management", "reclassify", "agency_data_administration_or_governance", "amendment-wave-015 next50-092 next50-013 next50-018 next50-033 next50-064 next50-012 amendment-question-008")
    put("procedures_documents", "reclassify", "permit_application_or_administrative_procedure", "next50-016 authoring-v3-05 authoring-wave-01 authoring-wave-04 authoring-wave-05 authoring-wave-06 wave-b-08 authoring-wave-manual-03 amendment-question-001 amendment-wave-001 amendment-wave-002 next50-051 next50-037")
    put("infrastructure_safety", "reclassify", "vehicle_or_cargo_loading_safety", "amendment-question-009 amendment-wave-005 amendment-wave-016 next50-028 next50-042 amendment-wave-008 amendment-wave-018")
    put("other_normative", "reclassify", "school_education_obligation", "s500_0110 s500_0278 s500_0400")
    put("validity_amendment", "reclassify", "effective_date_transition_or_repeal", "amendment-question-004 amendment-wave-013 authoring-wave-09 amendment-question-007 amendment-wave-014")
    put("sanctions", "reclassify", "auction_disqualification_consequence", "authoring-wave-03")
    put("licensing_training", "reclassify", "training_attendance_requirement", "amendment-wave-019")

    # Six exact-source topic crosswalks retained by query intent, not article title.
    # Their current labels are deliberately not auto-overwritten by source-article topic.
    # The rationale codes below are attached in the decision artifact.
    boundary = {
        "authoring-v3-01": ("procedure_intent_contract_parties_and_form", "procedures_documents"),
        "amendment-question-006": ("question_intent_insurance_liability_limit_amount", "fees_finance"),
        "next50-040": ("question_intent_premium_refund_after_contract_termination", "fees_finance"),
        "next50-066": ("question_intent_insurer_contribution_obligation", "fees_finance"),
        "next50-094": ("question_intent_insurance_fund_expenditure", "fees_finance"),
        "next50-095": ("question_intent_contribution_rate_and_notice", "fees_finance"),
    }
    for ident, (reason, topic) in boundary.items():
        if ident in out:
            raise ValueError(f"boundary item also appears in reclassification set: {ident}")
        out[ident] = (topic, "retain_query_intent_crosswalk", reason)
    return out


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    raw_train = (SOURCE / "train.jsonl").read_bytes()
    raw_pairs = (SOURCE / "training-pairs.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw_train.decode("utf-8").splitlines() if line.strip()]
    taxonomy = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    allowed = set(taxonomy["topics"])
    decisions = mapping()
    by_id = {row["id"]: row for row in rows}
    if len(rows) != 232 or len(by_id) != 232:
        raise ValueError("unexpected input row count or duplicate IDs")
    if set(decisions) - set(by_id):
        raise ValueError(f"unknown decision IDs: {sorted(set(decisions) - set(by_id))}")

    # The 11 invalid legacy labels are fully mapped, not left outside the frozen vocabulary.
    legacy_ids = {ident for ident, row in by_id.items() if row.get("topic") == "traffic_rules"}
    expected_legacy = {"s500_0011", "s500_0054", "s500_0096", "s500_0173", "s500_0211", "s500_0248", "s500_0303", "s500_0318", "s500_0424", "s500_0460", "s500_0494"}
    if legacy_ids != expected_legacy or not legacy_ids.issubset(decisions):
        raise ValueError("legacy topic bucket changed; re-audit before creating derivative")

    revised = []
    records = []
    dispositions = Counter()
    counts = Counter()
    changed = set()
    for source_row in rows:
        row = copy.deepcopy(source_row)
        old_topic = row["topic"]
        if row["id"] in decisions:
            topic, disposition, rationale = decisions[row["id"]]
        else:
            topic, disposition, rationale = old_topic, "retain_reviewed_consistent", "query_facts_positive_intent_consistent"
        if topic not in allowed:
            raise ValueError(f"topic outside frozen taxonomy: {row['id']}:{topic}")
        if disposition == "legacy_topic_mapped" and old_topic != "traffic_rules":
            raise ValueError(f"unexpected legacy source topic: {row['id']}")
        if disposition == "reclassify" and old_topic == topic:
            raise ValueError(f"no-op reclassification: {row['id']}")
        row["topic"] = topic
        row["topic_original"] = old_topic
        row["topic_metadata_revision"] = "train232-topics-v2"
        revised.append(row)
        if old_topic != topic:
            changed.add(row["id"])
        dispositions[disposition] += 1
        counts[topic] += 1
        positive = source_row["positive"]
        records.append({
            "id": source_row["id"],
            "canonical_family": source_row.get("canonical_family"),
            "source_group": positive.get("source_group"),
            "query_sha256": sha_bytes(str(source_row.get("query", "")).encode("utf-8")),
            "required_facts_sha256": sha_json(source_row.get("required_facts", [])),
            "positive_passage_sha256": sha_bytes(str(positive.get("passage", "")).encode("utf-8")),
            "source_sha256": positive.get("source_sha256") or positive.get("source_revision_sha256"),
            "previous_topic": old_topic,
            "assigned_topic": topic,
            "disposition": disposition,
            "rationale_code": rationale,
            "reviewer": "Codex /root/coverage_audit",
            "provider_calls": 0,
        })

    # Only topic metadata may vary in question rows. All question, evidence, split,
    # and binary/partial label values are checked unchanged; training-pairs stay byte-identical.
    protected = {"id", "query", "required_facts", "positive", "verified_negatives", "current_split", "split", "target_split", "train_admitted", "promotion_status", "canonical_family", "fact_revision_sha256"}
    for before, after in zip(rows, revised, strict=True):
        for key in protected:
            if before.get(key) != after.get(key):
                raise ValueError(f"protected field changed: {before['id']}:{key}")
        if before["positive"].get("label") != after["positive"].get("label"):
            raise ValueError(f"positive label changed: {before['id']}")
    if sum(dispositions.values()) != 232 or dispositions["reclassify"] != 49 or dispositions["legacy_topic_mapped"] != 11 or dispositions["retain_query_intent_crosswalk"] != 6:
        raise ValueError(f"unexpected disposition counts: {dispositions}")

    OUTPUT.mkdir(parents=True)
    derived_train = b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8") for row in revised)
    derived_records = b"".join((json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8") for row in records)
    (OUTPUT / "train.jsonl").write_bytes(derived_train)
    (OUTPUT / "training-pairs.jsonl").write_bytes(raw_pairs)
    (OUTPUT / "topic-decisions.jsonl").write_bytes(derived_records)
    summary = {
        "schema": "source-relative-question-train232-topic-audit-v1",
        "gate": "PASS_METADATA_ONLY_TOPIC_REVIEW",
        "queries": len(rows),
        "topic_counts": dict(sorted(counts.items())),
        "disposition_counts": dict(sorted(dispositions.items())),
        "changed_topic_count": len(changed),
        "changed_topic_ids": sorted(changed),
        "retained_boundary_crosswalk_ids": sorted(i for i, (_, d, _) in decisions.items() if d == "retain_query_intent_crosswalk"),
        "training_pairs_byte_identical": raw_pairs == (OUTPUT / "training-pairs.jsonl").read_bytes(),
        "protected_question_evidence_split_and_label_fields_unchanged": True,
        "source_relative_train_admission_unchanged": True,
        "model_trained": False,
        "provider_calls": 0,
        "reviewer": "Codex /root/coverage_audit",
        "limitations": [
            "This is a topic metadata revision only; it does not add questions or certify proposition coverage.",
            "The six crosswalk cases retain topic according to query intent despite a different source-article primary topic.",
            "No Gold, heldout, validation, or test content was inspected.",
        ],
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    files = [SOURCE / "manifest.json", SOURCE / "train.jsonl", SOURCE / "training-pairs.jsonl", TAXONOMY, Path(__file__).resolve()]
    manifest = {
        "inputs": {str(path.relative_to(HERE)): sha_bytes(path.read_bytes()) for path in files},
        "outputs": {path.name: sha_bytes(path.read_bytes()) for path in sorted(OUTPUT.iterdir())},
        "metadata_only": True,
        "parent_immutable": True,
        "provider_calls": 0,
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
