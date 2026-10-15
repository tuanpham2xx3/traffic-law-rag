"""Audit immutable multi-intent live responses against existing Gold legal units."""
import argparse
import json
from pathlib import Path
import yaml

from traffic_rag.query_understanding.legal_evidence_profiles import legal_unit_id


def audit(path):
    gold = {}
    for split in ("dev", "validation"):
        data = yaml.safe_load(Path(f"evals/gold/{split}.yaml").read_text(encoding="utf-8"))
        for case in data if isinstance(data, list) else data["cases"]:
            gold[case["question"]] = case
    rows = []
    for live in json.loads(path.read_text(encoding="utf-8")):
        case = gold.get(live["question"])
        payload = (live.get("result") or {}).get("result") or {}
        meta = payload.get("meta") or {}
        expected = {legal_unit_id(x) for x in (case or {}).get("relevant_chunk_ids", [])}
        actual = {legal_unit_id(x) for x in payload.get("citations", [])}
        gate = meta.get("evidence_gate") or {}
        selector = gate.get("legal_candidate_selector") or {}
        trace = meta.get("claim_trace") or {}
        branches = (meta.get("rf15") or {}).get("branches") or []
        branch_citations = {str(item) for branch in branches for item in branch.get("citations") or []}
        trace_citations = {str(item) for claim in trace.get("claims") or [] for item in claim.get("citation_ids") or [] if claim.get("admitted")}
        admitted = set(selector.get("admitted_chunk_ids") or trace_citations or branch_citations or meta.get("retrieved_chunk_ids") or [])
        rows.append({
            "case_id": live["case_id"], "gold_id": (case or {}).get("id"),
            "status": (live.get("result") or {}).get("status"),
            "citation_recall": len(actual & expected) / len(expected) if expected else None,
            "missing_units": sorted(expected - actual),
            "citation_outside_admitted": sorted(set(payload.get("citations") or []) - admitted),
            "selector_present": bool(selector or trace or branches),
            "reviewed_contract": meta.get("reviewed_contract"),
            "error_subclass": (payload.get("error") or {}).get("subclass"),
        })
    recalls = [r["citation_recall"] for r in rows if r["citation_recall"] is not None]
    recall = sum(recalls) / len(recalls) if recalls else 0
    passed = (len(rows) == 10 and len(recalls) == 10 and recall >= .9
              and all(r["status"] == "completed" and not r["citation_outside_admitted"] for r in rows)
              and all(r["selector_present"] for r in rows))
    return {"input": str(path), "total": len(rows), "matched_gold": len(recalls),
            "mean_citation_recall": recall, "cases": rows,
            "gate": "PASS" if passed else "FAIL", "unsupported_claims": "not_semantically_measured"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    report = audit(args.results)
    output = args.results.with_suffix(".audit.json")
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
