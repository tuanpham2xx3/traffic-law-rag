from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/current-law-v1/gold60-bounded-demo"


def main() -> None:
    cases = json.loads((BASE / "cases.json").read_text(encoding="utf-8"))
    manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf-8"))
    checks = {
        "case_count_60": len(cases) == 60,
        "unique_ids": len({x["id"] for x in cases}) == 60,
        "temporal_30": sum(x.get("bounded_scope") == "reviewed_source_relative" for x in cases) == 30,
        "legacy_30": sum(x.get("bounded_scope") == "reviewed_corpus_demo" for x in cases) == 30,
        "all_have_question": all(bool(x.get("question")) for x in cases),
        "all_have_expected_facts": all(bool(x.get("required_facts")) for x in cases),
        "all_have_citations": all(bool(x.get("expected_citations") or x.get("expected_citation_ids")) for x in cases),
        "no_current_law_certification": manifest.get("current_law_certified") is False,
        "no_production_promotion": manifest.get("production_promotion") is False,
    }
    result = {
        "schema_version": 1,
        "gate": "PASS_SOURCE_RELATIVE_DEMO_GOLD60" if all(checks.values()) else "STOP_NOT_MET_GOLD60_STRUCTURE",
        "checks": checks,
        "case_count": len(cases),
        "unsupported_legal_claims": "not measured by this structural gate",
        "retrieval_metrics": "not run by this gate",
        "current_law_certified": False,
        "production_promotion": False,
    }
    (BASE / "gate.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
