"""Build the bounded-demo Gold60 from already reviewed source-relative fixtures.

This deliberately does not claim current-law certification. It combines the
30 independently source-reviewed temporal cases with 30 human-approved legacy
cases whose expected citations are present in the pinned demo corpus.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TEMPORAL = ROOT / "reports/validity-current-v1/temporal-gold-v2/provisional-temporal-gold.json"
ADJ = ROOT / "reports/current-law-v1/g4-source-relative-adjudication.json"
CORPUS = ROOT / "reports/production-candidate-20261010/P4/source-corpus.jsonl"
LEGACY = ROOT / "reports/final-acceptance-next-v1/gold"
OUT = ROOT / "reports/current-law-v1/gold60-bounded-demo"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    temporal = json.loads(TEMPORAL.read_text(encoding="utf-8"))
    adjudication = json.loads(ADJ.read_text(encoding="utf-8"))
    if adjudication["accepted_source_relative"] != 30 or adjudication["rejected"] != 0:
        raise SystemExit("temporal_source_relative_gate_not_pass")
    if len(temporal) != 30 or len({x["id"] for x in temporal}) != 30:
        raise SystemExit("temporal_gold_not_exact_30")

    corpus_docs = {
        json.loads(line)["doc_id"]
        for line in CORPUS.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    eligible = []
    for name in ("dev.yaml", "validation.yaml"):
        data = yaml.safe_load((LEGACY / name).read_text(encoding="utf-8"))
        for case in data["cases"]:
            expected = set(case.get("expected_doc_ids", []))
            if (
                case.get("status") == "human_approved"
                and case.get('answerable') is True
                and bool(case.get('expected_citations') or case.get('relevant_chunk_ids'))
                and expected
                and expected <= corpus_docs
            ):
                eligible.append(case)
    # Preserve family diversity while avoiding duplicate intent/question IDs.
    chosen = []
    seen = set()
    family_order = ["TT-79-2024-BCA", "LAW-DUONGBO-2024", "TT-47-2024-BGTVT", "ND-168-2024", "TT-65-2024-BCA"]
    while len(chosen) < 30:
        before = len(chosen)
        for family in family_order:
            for case in eligible:
                intent = case.get('intent_group_id') or case.get('intent_id') or case['question']
                if family in case.get('expected_doc_ids', []) and intent not in seen:
                    chosen.append(case)
                    seen.add(intent)
                    break
            if len(chosen) == 30:
                break
        if len(chosen) == before:
            break
    if len(chosen) != 30:
        raise SystemExit(f"legacy_selection_not_exact_30:{len(chosen)}")

    cases = []
    for case in temporal:
        item = dict(case)
        item["bounded_scope"] = "reviewed_source_relative"
        item["current_law_certified"] = False
        cases.append(item)
    for case in chosen:
        item = dict(case)
        item["bounded_scope"] = "reviewed_corpus_demo"
        item["current_law_certified"] = False
        cases.append(item)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    safe = []
    for case in cases:
        safe.append({'id':case['id'], 'question':case['question'],
            'split':case.get('split','bounded'), 'reasoning_type':case.get('reasoning_type',case.get('category')),
            'answerable':case.get('answerable',case.get('expected_status')!='unknown_applicability')})
    (OUT/'live-fixture.json').write_text(json.dumps({'cases':safe},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest = {
        "schema_version": 1,
        "name": "bounded-demo-gold60",
        "scope": "20 hash-verified existing demo PDFs / pinned corpus only",
        "pdf_inventory": "reports/current-law-v1/bounded-demo-pdf-inventory.json",
        "scope_count_correction": "The earlier 19-PDF label was a counting error; source inventory confirms 20 existing distinct physical PDFs. No sources added by this correction.",
        "case_count": 60,
        "temporal_source_reviewed": 30,
        "legacy_human_approved_reused": 30,
        "current_law_certified": False,
        "production_promotion": False,
        "corpus_sha256": sha(CORPUS),
        "cases_sha256": sha(OUT / "cases.json"),
        "inputs": {
            "temporal": str(TEMPORAL.relative_to(ROOT)),
            "temporal_adjudication": str(ADJ.relative_to(ROOT)),
            "legacy": ["reports/final-acceptance-next-v1/gold/dev.yaml", "reports/final-acceptance-next-v1/gold/validation.yaml"],
        },
        "gate": "SOURCE_RELATIVE_DEMO_ONLY",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
