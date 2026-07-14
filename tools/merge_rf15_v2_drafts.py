"""Merge independently reviewed RF15-v2 drafts into the runnable fixture."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data/laws/eval/rf15/fixtures"
SOURCES = (FIXTURES / ".v2_profiles_draft.jsonl", FIXTURES / ".v2_scope_draft.jsonl", FIXTURES / ".v2_multi_draft.jsonl")
OUT = FIXTURES / "rf15_v2_corpus_300.jsonl"
EXPECTED = {"signal":30,"speed":30,"alcohol_drugs":25,"license_conditions":25,"personal_safety":25,"passenger_cargo":20,"lane_turn_stop_expressway":20,"vehicle_conditions":20,"special_transport":20,"registration_plates_foreign":15,"procedure_authority":15,"license_points_validity_transition":15,"exact_validity_adversarial":20,"multi_action":20}

def main() -> None:
    rows = [json.loads(line) for path in SOURCES for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Normalize independently-produced draft IDs and enrich rich MI contracts
    # with the mandatory portable fixture schema fields.
    sequence: Counter[str] = Counter()
    disposition = {"answer": "applicable", "clarify": "clarification_required", "unsupported_scope": "unsupported_scope", "not_applicable": "not_applicable"}
    for item in rows:
        category = str(item["category"])
        sequence[category] += 1
        item["id"] = f"v2_{category}_{sequence[category]:03d}"
        plan = dict(item.get("expected_plan") or {})
        plan.setdefault("required_slots", [])
        plan.setdefault("scenario_count", None)
        plan.setdefault("intent", (item.get("expected_leaf_rules") or [{}])[0].get("intent"))
        item["expected_plan"] = plan
        for leaf in item.get("expected_leaf_rules") or []:
            leaf.setdefault("expected_disposition", disposition.get(str(leaf.get("disposition") or ""), str(leaf.get("disposition") or "unsupported_scope")))
    if len(rows) != 300 or Counter(item["category"] for item in rows) != EXPECTED:
        raise SystemExit(f"invalid allocation: {len(rows)} {Counter(item['category'] for item in rows)}")
    ids = [item["id"] for item in rows]
    queries = [item["query"].casefold().strip() for item in rows]
    if len(set(ids)) != 300 or len(set(queries)) != 300:
        raise SystemExit("duplicate ID or exact query")
    corpus = {item["chunk_id"]: item["doc_id"] for item in (json.loads(line) for line in (ROOT / "data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}
    for item in rows:
        basis = item["source_basis"]
        if not basis["chunk_ids"] or not basis["document_ids"]:
            raise SystemExit(f"missing source basis: {item['id']}")
        if any(corpus.get(chunk) not in basis["document_ids"] for chunk in basis["chunk_ids"]):
            raise SystemExit(f"invalid source basis: {item['id']}")
        if item["category"] == "multi_action" and len(item["expected_leaf_rules"]) != 2:
            raise SystemExit(f"incomplete multi leaf: {item['id']}")
    OUT.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in rows), encoding="utf-8")
    print(json.dumps({"rows": len(rows), "categories": Counter(item["category"] for item in rows)}, ensure_ascii=False))

if __name__ == "__main__": main()
