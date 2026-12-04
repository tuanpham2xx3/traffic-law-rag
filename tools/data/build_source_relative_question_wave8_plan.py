"""Build a balanced fresh wave-8 plan, excluding manually rejected out-of-scope families."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from tools.data.amendment_train_promotion import _verify_manifest
from tools.data import amendment_question_coverage_wave as allocator

ROOT = Path(__file__).resolve().parents[2]
H = Path("reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1")
CURRENT = H / "source-relative-question-wave7-train-admission-v2"
CURRENT_TRAIN = CURRENT / "train.jsonl"
TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
REJECTED = {
    "ND-184-2025::dieu_21",  # unrelated criminal-administration amendment
    "ND-184-2025::dieu_8",   # narcotics thresholds
    "ND-184-2025::dieu_26",  # narcotics evidence/property
    "ND-184-2025::dieu_2",   # narcotics-law authority allocation
    "ND-184-2025::dieu_11",  # police recruitment
    "ND-184-2025::dieu_9",   # police rank promotion
    "ND-184-2025::dieu_20",  # criminal sentence suspension
    "ND-184-2025::dieu_10",  # amnesty eligibility
    "ND-184-2025::dieu_12",  # state-secret protection
    "ND-184-2025::dieu_16",  # criminal-execution database
    "ND-158-2024::dieu_62",  # heading-only answer unit; no supported answer text
    "ND-151-2024::dieu_34",  # heading-only answer unit; no supported answer text
    "ND-67-2023::dieu_3",   # occupational-accident definition is outside road-traffic insurance scope
    "ND-67-2023::dieu_76",  # public procurement transition, not a traffic-insurance rule
    "ND-67-2023::dieu_2",   # generic insurer definitions, not road-traffic-specific
}

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def run(output: Path):
    current = ROOT / CURRENT
    errors = _verify_manifest(ROOT, current)
    if errors: raise ValueError({"wave7_manifest_errors": errors})
    current_rows = [json.loads(s) for s in (current / "new-train-rows.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    wave7 = {r["canonical_family"] for r in current_rows}
    if len(wave7) != 50: raise ValueError("wave7_must_be_50_unique_train_families")
    all_train_rows = [json.loads(s) for s in (current / "train.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
    all_train_families = {r["canonical_family"] for r in all_train_rows if r.get("canonical_family")}
    if len(all_train_rows) != 232 or len(all_train_families) < 180:
        raise ValueError("unexpected_current_train_baseline_shape")
    eligibility_path = ROOT / H / "source-relative-authoring-eligibility-v2" / "eligible-authoring-families.jsonl"
    all_eligible = [json.loads(s) for s in eligibility_path.read_text(encoding="utf-8").splitlines() if s.strip()]
    rejected = REJECTED | {r["canonical_family"] for r in all_eligible if r["canonical_family"].startswith("ND-184-2025::")}
    prior = allocator.previously_authored_families
    allocator.previously_authored_families = lambda h: prior(h) | all_train_families | rejected
    summary = allocator.run(ROOT, output, TOKENIZER, size=50)
    exclusion = {
        "schema": "wave8-source-family-exclusions-v1",
        "excluded_wave7_admitted_family_count": len(wave7),
        "excluded_wave7_admitted_families": sorted(wave7),
        "excluded_current_train_family_count": len(all_train_families),
        "excluded_current_train_families": sorted(all_train_families),
        "manually_rejected_out_of_domain_families": sorted(rejected),
        "reason": "manual source-content scope audit; not road-traffic normative content",
        "train_admitted": False,
    }
    (output / "family-exclusions.json").write_text(json.dumps(exclusion, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")
    mp = output / "manifest.json"; m = json.loads(mp.read_text(encoding="utf-8"))
    m["inputs"][str((current / "manifest.json").resolve())] = sha(current / "manifest.json")
    m["inputs"][str((current / "new-train-rows.jsonl").resolve())] = sha(current / "new-train-rows.jsonl")
    m["inputs"][str((current / "train.jsonl").resolve())] = sha(current / "train.jsonl")
    m["inputs"][str(Path(__file__).resolve())] = sha(Path(__file__).resolve())
    m["outputs"] = {p.name: sha(p) for p in output.iterdir() if p.is_file() and p.name != "manifest.json"}
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")
    errors = _verify_manifest(ROOT, output)
    if errors: raise ValueError({"plan_manifest_errors": errors})
    result = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    result["excluded_out_of_domain_families"] = len(rejected)
    return result

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--output", type=Path, required=True)
    a = p.parse_args(); print(json.dumps(run(a.output.resolve()), ensure_ascii=False, indent=2))
