"""Read-only verification for official BCA reverse-search lead dispositions."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/unified37-train-ready-controller-v1"
OUT = BASE / "bca-reverse-closure-v3"
BUILDER = ROOT / "tools/data/build_unified37_bca_reverse_closure_v3.py"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    manifest = read(OUT / "manifest.json")
    assert manifest["schema"] == "unified37-bca-reverse-closure-manifest-v3"
    assert manifest["builder_sha256"] == sha(BUILDER.read_bytes())
    assert set(manifest["outputs"]) == {"incoming-candidate-dispositions.json", "summary.json", "inputs.json"}
    for name, expected in manifest["outputs"].items():
        assert sha((OUT / name).read_bytes()) == expected, name
    for rel, expected in read(OUT / "inputs.json")["inputs"].items():
        assert sha((ROOT / rel).read_bytes()) == expected, rel

    data = read(OUT / "incoming-candidate-dispositions.json")
    assert data["schema"] == "unified37-bca-incoming-candidate-dispositions-v3"
    assert len(data["candidates"]) == 2
    by_symbol = {r["official_symbol"]: r for r in data["candidates"]}
    assert set(by_symbol) == {"123/2026/QĐ-UBND", "4685/QĐ-BCA-C08"}
    for row in data["candidates"]:
        pdf = ROOT / row["pdf_path"]
        assert sha(pdf.read_bytes()) == row["pdf_sha256"]
        assert pdf.read_bytes().startswith(b"%PDF-")
        image = ROOT / row["identity_visual_check"]["image_path"]
        assert sha(image.read_bytes()) == row["identity_visual_check"]["image_sha256"]
        assert row["identity_visual_check"]["verdict"] == "PASS"
        assert row["full_current_effect_audit"] is False
        assert row["scope_disposition"].find("NOT_AN_AMENDMENT_TO_ND236") >= 0
    local = by_symbol["123/2026/QĐ-UBND"]
    assert local["pdf_pages"] == 3
    image2 = ROOT / local["operative_rule_visual_check"]["image_path"]
    assert sha(image2.read_bytes()) == local["operative_rule_visual_check"]["image_sha256"]
    assert local["operative_rule_visual_check"]["verdict"] == "PASS"
    assert len(local["relations"]) == 5
    bca = by_symbol["4685/QĐ-BCA-C08"]
    assert bca["pdf_pages"] == 40
    assert bca["full_document_visual_or_OCR_audit"] is False

    summary = read(OUT / "summary.json")
    assert summary["candidate_leads_disposed"] == 2
    assert summary["official_sources_hash_pinned"] == 2
    assert summary["ND236_relations_confirmed"] == {"references_only": 2, "amends_or_repeals": 0}
    assert summary["unresolved_of_these_two_leads"] == 0
    assert summary["reverse_search_exhaustive"] is False
    assert summary["relation_closure_complete"] is False
    assert summary["corpus_admissions"] == 0 and summary["split_issued"] is False and summary["train_admitted"] == 0
    assert summary["provider_calls"] == 0
    print("PASS BCA reverse closure v3: 2/2 discovered incoming leads source-bound; both are references to ND236, neither amends/repeals it; QD123 local rules/ND165-241 dependency pinned; external docs not admitted; exhaustive closure/TRAIN not claimed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FAIL BCA reverse closure v3: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
