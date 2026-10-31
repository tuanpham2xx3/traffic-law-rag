from __future__ import annotations

import hashlib
import json
from pathlib import Path

import build_v1

HERE = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    manifest = json.loads((HERE / "manifest-v1.json").read_text(encoding="utf-8"))
    for raw, expected in manifest["inputs"].items():
        path = Path(raw)
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"input_pin_mismatch:{path}")
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"output_pin_mismatch:{path}")
    derived = build_v1.derive()
    assert manifest["proof_and_evidence_files_rehashed"] == derived["proof_files"]
    output_status = json.loads((HERE / "status-v1.json").read_text(encoding="utf-8"))
    summary = json.loads((HERE / "summary-v1.json").read_text(encoding="utf-8"))
    assert output_status == derived["status"]
    assert summary["decision_receipts_imported"] == 483
    assert summary["decision_counts"] == {"gold_reserved": 404, "quarantined_scope": 57, "quarantined_source": 22}
    assert summary["passed_stages"] == ["SOURCE_REBIND", "SEMANTIC_REVIEW"]
    assert summary["next_stage"] == "LABEL_TOKEN_SPLIT" and summary["pending_dispositions"] == 178
    assert summary["train_ready"] is False and summary["campaign_v2_mutated"] is False
    assert (HERE / "decision-receipts-imported-v1.jsonl").read_bytes() == (build_v1.LEGACY / "decisions.jsonl").read_bytes()
    assert (HERE / "stage-receipts-imported-v1.json").read_bytes() == (build_v1.LEGACY / "stage-receipts.json").read_bytes()
    print("PASS controller import V1: 483 exact row-bound receipts and two stages validate; 178 remain pending LABEL_TOKEN_SPLIT; campaign v2 unchanged; no TRAIN readiness.")


if __name__ == "__main__":
    main()
