"""Audit actual historical TRAIN/subset/evaluation bytes before readiness."""
import hashlib
import json

from tools.data.all33_answer_units import ROOT, load_jsonl
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

BASE = ROOT / "reports/train432-pretrain-v3"


def verify() -> list[str]:
    errors = []
    nested = BASE / "06-nested-safe-train431-v4"
    stages = [BASE / "06-safe-training-data-v3", BASE / "05-independent-eval-pools-v2", BASE / "08-evaluation-capacity-feasibility-v4", *(nested / name for name in ("S150", "S300", "S431"))]
    for stage in stages:
        try:
            errors.extend(_verify_stage_manifest(stage))
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append(f"baseline_manifest:{stage.name}:{exc}")
    try:
        manifest = json.loads((nested / "nested-manifest.json").read_text(encoding="utf-8"))
        for row in manifest["inputs"]:
            from pathlib import Path
            path = Path(row["path"])
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                errors.append(f"nested_parent_hash:{path.name}")
        ids = {}
        for name, expected in (("S150", 150), ("S300", 300), ("S431", 431)):
            questions = load_jsonl(nested / name / "questions.jsonl")
            pairs = load_jsonl(nested / name / "train-pairs.jsonl")
            selected = load_jsonl(nested / name / "selection.jsonl")
            ids[name] = {q["id"] for q in questions}
            if len(questions) != expected or len(ids[name]) != expected or any(p["query_id"] not in ids[name] for p in pairs):
                errors.append(f"nested_actual_shape:{name}")
            if any(p["label"] not in (0.0, 1.0) for p in pairs) or sum(p["label"] == 1.0 for p in pairs) != expected:
                errors.append(f"nested_actual_labels:{name}")
            digest = hashlib.sha256(json.dumps(selected, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
            if manifest["subsets"][name] != digest:
                errors.append(f"nested_selection_digest:{name}")
        if not ids["S150"] < ids["S300"] < ids["S431"]:
            errors.append("nested_actual_isolation_failed")
        train = BASE / "06-safe-training-data-v3"
        q = load_jsonl(train / "questions.jsonl")
        p = load_jsonl(train / "train-pairs.jsonl")
        if len(q) != 431 or len(p) != 1349 or sum(x["label"] == 1.0 for x in p) != 431 or sum(x["label"] == 0.0 for x in p) != 918 or any(x["id"] == "next50-026" for x in q):
            errors.append("safe_train_actual_shape_or_labels")
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f"baseline_actual_data:{exc}")
    return errors


if __name__ == "__main__":
    errors = verify()
    print(json.dumps({"gate": "PASS_BASELINE_BYTES_AND_NESTING" if not errors else "HOLD_BASELINE_INTEGRITY", "errors": errors}, ensure_ascii=False, indent=2))
    raise SystemExit(2 if errors else 0)
