import hashlib
import json
from pathlib import Path

import pytest

from tools.data.question_pool_risk_gate_receipts import export


def test_real_guards_enforce_containment_in_fresh_export(tmp_path):
    root = Path(__file__).resolve().parents[1]
    output = tmp_path / "receipts"
    summary = export(root, output)
    assert summary["source_only_eligible"] == 138
    assert summary["blocked_role_checks"] == 200
    assert summary["coverage_semantic_supported"] == 13
    assert summary["coverage_unreviewed_blocked"] == 600
    assert summary["coverage_dataset_excluded"] == 613
    assert summary["train_admitted"] is False and summary["controller_pass"] is False
    assert summary["negative_label_snapshot_included"] is False
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["outputs"].items():
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == expected
    for path, expected in manifest["inputs"].items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected
    before = (output / "manifest.json").read_bytes()
    with pytest.raises(FileExistsError, match="new_output_revision_required"):
        export(root, output)
    assert (output / "manifest.json").read_bytes() == before
