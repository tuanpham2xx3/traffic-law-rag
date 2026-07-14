"""Fail-closed RF15 release-manifest preflight gate."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from traffic_eval.rf15_coverage.execution_contract import sha256_file
from traffic_eval.gates.rf15_execution_contract_gate import build_report as execution_contract_report
from traffic_eval.gates.rf15_profile_registry_gate import build_report as profile_registry_report
from traffic_eval.gates.rf15_disposition_coverage_gate import build_report as disposition_report

DEFAULT_MANIFEST = Path("data/laws/eval/rf15/fixtures/rf15_release_manifest.json")


def build_report(manifest_path: Path = DEFAULT_MANIFEST) -> dict[str, object]:
    errors: list[str] = []
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"decision": "rf15_release_preflight_blocked", "errors": ["manifest_unreadable"]}
    if manifest.get("schema_version") != "rf15-release-manifest-v1":
        errors.append("manifest_schema_invalid")
    for name in ("fixture", "contract"):
        entry = manifest.get(name)
        if not isinstance(entry, dict):
            errors.append(f"{name}_missing")
            continue
        path = Path(str(entry.get("path") or ""))
        if not path.is_file():
            errors.append(f"{name}_file_missing")
        elif sha256_file(path) != entry.get("sha256"):
            errors.append(f"{name}_hash_mismatch")
    controls = manifest.get("required_controls")
    if not isinstance(controls, dict) or controls.get("rollback_retriever") != "bm25_safe_router":
        errors.append("rollback_control_invalid")
    if not isinstance(controls, dict) or controls.get("rf11_legal_location_only") is not True:
        errors.append("rf11_scope_control_invalid")
    # The manifest pins the reviewed RF15 runtime baseline.  The preflight
    # gate itself may be committed later, so require the pinned commit to be
    # an ancestor of HEAD rather than requiring an impossible self-reference.
    baseline = str(manifest.get("git_commit") or "")
    if not baseline or subprocess.run(
        ["git", "merge-base", "--is-ancestor", baseline, "HEAD"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    ).returncode != 0:
        errors.append("git_commit_mismatch")
    subgates = {
        "execution_contract": execution_contract_report(
            fixture=Path(str(dict(manifest.get("fixture") or {}).get("path") or "")),
            contract=Path(str(dict(manifest.get("contract") or {}).get("path") or "")),
        ),
        "profile_registry": profile_registry_report(),
        "disposition_coverage": disposition_report(),
    }
    for name, report in subgates.items():
        if not str(report.get("decision") or "").endswith("_pass"):
            errors.append(f"subgate_blocked:{name}")
    return {
        "decision": "rf15_release_preflight_pass" if not errors else "rf15_release_preflight_blocked",
        "errors": errors,
        "subgates": subgates,
        "canary_authorized": False,
        "blocking_external_evidence": ["sealed_legal_holdout", "live_rollback_drill", "release_owner_approval"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    report = build_report(args.manifest)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0 if not report["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
