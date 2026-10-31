from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
P1 = ROOT / "reports/reranker-balanced-v1/P1-split-v3"
WAVE = ROOT / "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2"
V6 = ROOT / "reports/question-pool-split-resolution-v6"
Q40 = ROOT / "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl"
REBIND = ROOT / "reports/reranker-source-correction-20261027/candidate-v5/conservative-split-rebind.json"
RESOLVABLE = {"LAW-DUONGBO-2024::dieu_4", "LAW-TTATGTDB-2024::dieu_74", "ND-166-2024::dieu_14"}
BLOCKED = {"ND-166-2024::dieu_11", "TT-11-2024-BGTVT::dieu_4"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def j(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check_manifest(path: Path, output_dir: Path | None = None):
    m = j(path)
    for raw, expected in m.get("inputs", {}).items():
        p = Path(raw)
        if not p.is_absolute():
            p = ROOT / p
        assert p.is_file() and sha(p) == expected, f"input pin mismatch: {p}"
    if output_dir:
        for name, expected in m.get("outputs", {}).items():
            p = output_dir / name
            assert p.is_file() and sha(p) == expected, f"output pin mismatch: {p}"
    return m


def main():
    v7 = check_manifest(HERE / "manifest-v7.json", HERE)
    check_manifest(V6 / "manifest.json", V6)
    check_manifest(P1 / "manifest.json", P1)
    check_manifest(WAVE / "manifest.json", WAVE)

    rebind = j(REBIND)
    gold_families = set()
    for x in rebind["gold_inputs"]:
        p = Path(x["path"])
        if not p.is_absolute():
            p = ROOT / p
        assert p.is_file() and sha(p) == x["sha256"], f"gold pin mismatch: {p}"
        gold_families.update(re.findall(r"[A-Z0-9-]+::dieu_\d+", p.read_text(encoding="utf-8-sig")))

    comps = j(HERE / "component-decisions-v7.json")
    assert len(comps) == 5
    assert {c["component_id"] for c in comps if c["new_split"] == "train"} == RESOLVABLE
    assert {c["component_id"] for c in comps if c["new_split"] == "quarantine"} == BLOCKED
    for c in comps:
        assert not (set(c["families"]) & gold_families)
        assert not c["gold_family_overlap"] and not c["p1_gold_members"] and not c["corrected_origin_overlap"]
        assert c["train_admitted"] is False
        if c["component_id"] in RESOLVABLE:
            assert c["prior_splits"] == ["train"]
            assert c["prior_reasons"] == ["unassigned_family"]
            assert c["unresolved_external_reference_witnesses"] == []
            assert c["new_split"] == "train"
        else:
            assert c["prior_reasons"] == ["unresolved_reference"]
            assert c["unresolved_external_reference_witnesses"]

    source_rows = jl(HERE / "source-split-decisions-v7.jsonl")
    current = j(WAVE / "split-decisions.json")
    current_by_id = {r["chunk_id"]: r for r in current}
    assert len(source_rows) == 195 and len({r["chunk_id"] for r in source_rows}) == 195
    assert all(r["chunk_id"] in current_by_id for r in source_rows)
    assert all(r["train_admitted"] is False for r in source_rows)
    assert sum(r["split"] == "train" for r in source_rows) == 84
    assert sum(r["split"] == "quarantine" for r in source_rows) == 111
    for r in source_rows:
        old = current_by_id[r["chunk_id"]]
        assert old["split"] == "quarantine" and old["train_admitted"] is False
        assert old["canonical_family"] == r["canonical_family"]
        assert old["road_domain_allowed"] is True

    q = jl(HERE / "question-dispositions-v7.jsonl")
    q40 = jl(Q40)
    assert len(q) == len(q40) == 40
    assert len({r["question_id"] for r in q}) == 40
    assert sum(r["new_split"] == "train" for r in q) == 15
    assert sum(r["new_split"] == "quarantine" for r in q) == 25
    assert all(r["train_admitted"] is False for r in q)
    for r in q:
        assert r["positive_runtime384_recomputed"] is True
        assert r["positive_quote_visibility_recomputed"] is True

    summary = j(HERE / "summary-v7.json")
    assert summary["protected_overlap_components"] == 0
    assert summary["train_admitted"] == 0 and summary["train_ready"] is False
    print("PASS V59: 70 Gold inputs pinned; 3/5 components and 15/40 questions assigned to new TRAIN groups pending labels; 25 remain quarantined; 0 TRAIN admissions.")


if __name__ == "__main__":
    main()
