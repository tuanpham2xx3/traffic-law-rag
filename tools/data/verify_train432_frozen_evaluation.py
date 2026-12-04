"""Re-derive frozen files and compare every byte against immutable inputs."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT
from tools.data.build_train432_frozen_evaluation import OUT, assemble
from tools.data.train432_readiness_artifacts import verify_snapshot


def verify() -> dict:
    errors = verify_snapshot(OUT)
    if errors:
        return {"gate": "HOLD_FROZEN_EVALUATION", "errors": errors}
    try:
        files, status, _ = assemble()
        errors.extend(f"frozen_byte_mismatch:{name}" for name, data in files.items() if not (OUT / name).is_file() or (OUT / name).read_bytes() != data)
        audit = ROOT / "reports/train432-ready-to-train-v1/07-retained-pool-coverage-audit-v1/misses.jsonl"
        if audit.is_file():
            misses = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines() if line.strip()]
            if misses:
                errors.append(f"retained_model_visible_evidence_misses:{len(misses)}")
        return {**status, "gate": "PASS_FROZEN_ISOLATED_EVALUATION" if not errors else "HOLD_FROZEN_EVALUATION", "errors": errors}
    except (ValueError, OSError, KeyError) as exc:
        return {"gate": "HOLD_FROZEN_EVALUATION", "errors": [str(exc)]}


if __name__ == "__main__":
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["gate"] == "PASS_FROZEN_ISOLATED_EVALUATION" else 2)
