"""Create a 100-ID lifecycle revision; only the reviewed five are gate-valid."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_batch import build_lifecycle_batch
from tools.data.run_question_controller_pilot5 import generate as generate_pilot


ROOT = Path.cwd()
CONTROLLER_ROOT = Path("reports/question-pool-controller-v2")
PILOT_DIR = CONTROLLER_ROOT / "pilot5-v1"
BATCH_DIR = CONTROLLER_ROOT / "merged100-r1"
PARENT = Path("reports/unified37-merged100-v3/questions.jsonl")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(data: Any) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def generate(root: Path = ROOT) -> dict[str, Any]:
    pilot_summary = generate_pilot(root)
    parent_path = root / PARENT
    pilot_path = root / PILOT_DIR / "questions.gate-valid-not-admitted.jsonl"
    parent_rows = [json.loads(line) for line in parent_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    pilot_rows = [json.loads(line) for line in pilot_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    result = build_lifecycle_batch(parent_rows, pilot_rows)
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    rows_path = root / BATCH_DIR / "questions.lifecycle-prepublication.jsonl"
    summary_path = root / BATCH_DIR / "summary.json"
    rows_path.write_bytes(_jsonl_bytes(result["lifecycle_rows"]))
    summary = {
        "schema": "question-controller-merged100-batch-summary-v1",
        **result["summary"],
        "pilot_manifest_sha256": _sha((root / PILOT_DIR / "manifest.json").read_bytes()),
        "parent_merged100_sha256": _sha(parent_path.read_bytes()),
        "status": "BATCH_100_LIFECYCLE_PREPUBLICATION",
        "limitations": [
            "Only the five pilot rows have current source/unit/label/pair/split/protected review.",
            "The remaining 95 rows are blocked as not revalidated in this controller revision; their parent identities are pinned.",
            "No row is active TRAIN until a controller pointer is published.",
        ],
    }
    summary_path.write_bytes(_json_bytes(summary))
    manifest = {
        "schema": "question-controller-merged100-manifest-v1",
        "revision": "merged100-r1",
        "parent_question_sha256": _sha(parent_path.read_bytes()),
        "pilot_manifest_sha256": summary["pilot_manifest_sha256"],
        "inputs": {
            PARENT.as_posix(): summary["parent_merged100_sha256"],
            (PILOT_DIR / "manifest.json").as_posix(): summary["pilot_manifest_sha256"],
            (PILOT_DIR / "questions.gate-valid-not-admitted.jsonl").as_posix(): _sha(pilot_path.read_bytes()),
        },
        "outputs": {rows_path.name: _sha(rows_path.read_bytes()),
                    summary_path.name: _sha(summary_path.read_bytes())},
        "question_count": len(result["lifecycle_rows"]),
        "provider_calls": 0,
        "gold_test_text_opened": False,
    }
    manifest_path = root / BATCH_DIR / "manifest.json"
    manifest_path.write_bytes(_json_bytes(manifest))
    if _sha(summary_path.read_bytes()) != manifest["outputs"][summary_path.name]:
        raise RuntimeError("manifest_summary_hash_mismatch")
    return {**summary, "manifest_sha256": _sha(manifest_path.read_bytes())}


def main() -> None:
    print(json.dumps(generate(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
