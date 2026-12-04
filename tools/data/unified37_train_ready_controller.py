"""Pinned, metadata-only controller for the unified37 source-closure wave."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/unified37-train-ready-controller-v1"
BASE = ROOT / "reports/unified37-33-relation-closure-audit-v2"
ND135 = ROOT / "reports/unified37-33-relation-closure-audit-v3/ND-135-closure"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def metadata_only(row: dict) -> dict:
    """Allowlist; nested/unrecognized fields are never copied to logs/reports."""
    allowed = ("gold_id", "source_chunk_id", "source_family_claim", "relation_component_id",
               "family_map_status", "decision", "current_split", "train_admitted")
    return {key: row[key] for key in allowed if key in row and
            (row[key] is None or type(row[key]) in (str, bool, int, float))}


def encoded(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def prepare() -> dict[str, bytes]:
    base = load(BASE / "manifest.json")
    pins = dict(base["inputs"])
    for filename, expected in base["outputs"].items():
        pins[(BASE / filename).relative_to(ROOT).as_posix()] = expected
    pins[base["builder"]["path"]] = base["builder"]["sha256"]
    for filename, expected in load(ND135 / "manifest.json")["file_hashes"].items():
        pins[(ND135 / filename).relative_to(ROOT).as_posix()] = expected
    pins[(ND135 / "manifest.json").relative_to(ROOT).as_posix()] = digest((ND135 / "manifest.json").read_bytes())
    checks = []
    for relative, expected in sorted(pins.items()):
        path = ROOT / relative
        actual = digest(path.read_bytes())
        if actual != expected:
            raise ValueError(f"INPUT_HASH_MISMATCH {relative}")
        index = subprocess.run(["git", "show", f":{relative}"], cwd=ROOT, capture_output=True)
        index_hash = digest(index.stdout) if index.returncode == 0 else None
        checks.append({"path": relative, "sha256": expected, "index_sha256": index_hash,
                       "index_status": "MATCH" if index_hash == expected else
                       "UNTRACKED_NOT_COMMIT_VERIFIED" if index_hash is None else "INDEX_DIFFERS_DO_NOT_STAGE_BLINDLY"})
    source_root = ROOT / "data/laws/unified37/v1"
    source_checks = []
    for row in load(source_root / "source-manifest.json")["files"]:
        if row["kind"] not in ("markdown_source", "pdf_source"):
            continue
        path = source_root / row["path"]
        actual = digest(path.read_bytes())
        if actual != row["sha256"]:
            raise ValueError(f"SOURCE_HASH_MISMATCH {row['path']}")
        source_checks.append({"path": path.relative_to(ROOT).as_posix(), "sha256": actual, "kind": row["kind"]})
    obligations = [json.loads(line) for line in (BASE / "closure-obligations.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    gates = {
        0: "Exact original/as-amended target and temporal-phrase witnesses for ND236 Articles1-15",
        1: "BCA bidirectional search ledger, every marker disposition, empty unresolved queue",
        3: "Exact source/target appendix payload and layout binding, respecting prior user approvals",
        4: "15 TT17/TT19 replacement payload witnesses with table/appendix identity",
        6: "BXD/CV3942/CV3017 and all50 markers bidirectional discovery witnesses",
        8: "ND218 incoming reverse-search ledger and unresolved queue disposition",
        9: "ND218 exact target edition and current protected/component binding",
        10: "ND220 incoming reverse-search ledger and unresolved queue disposition",
        11: "ND220 exact target edition and current protected/component binding",
        12: "Each ND184 Article21 target bound to original/as-amended ND135 provision payload",
        13: "ND135 bidirectional search ledger including ND38/ND61 effects; bounded chain alone insufficient",
    }
    for row in obligations:
        row.update(owner="Codex /root", checkpoint="C2" if row["index"] < 4 else "C3" if row["index"] < 8 else "C4" if row["index"] < 12 else "C5")
        row["exit_gate"] = gates.get(row["index"], "Preserve existing scoped disposition; recheck after graph revision")
        row["progress_evidence"] = [(ND135 / "evidence.json").relative_to(ROOT).as_posix()] if row["index"] in (12, 13) else []
    statuses = dict(Counter(row["status"] for row in obligations))
    assert statuses == {"blocked_remaining_evidence": 11, "resolved_scoped_obligation": 4}
    assert len(source_checks) == 74
    state = {
        "schema": "unified37-train-ready-controller-v1", "as_of": "2026-11-02",
        "reviewer": "Codex /root", "provider_calls": 0,
        "checkpoints": {f"C{i}": "PASS" if i < 2 else "PENDING" for i in range(13)},
        "next_checkpoint": "C2", "obligations": statuses,
        "source_files_hash_verified": len(source_checks), "canonical_instruments": 33,
        "new_split_issued": False, "new_questions_drafted": 0, "train_admitted": 0,
        "protected_text_exposure": "prior_possible_exposure_recorded_in_v2; metadata_only_this_controller",
        "commit_gate": "CHECK_INDEX_PINS_BEFORE_SCOPED_COMMIT",
        "plan_correction": "Prior 9-blocker claim unsupported: scoped ND135 chain does not close obligation12/13.",
    }
    return {
        "input-manifest.json": encoded({"inputs": checks, "selected_sources": source_checks}),
        "obligation-ledger.jsonl": ("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in obligations)).encode("utf-8"),
        "state.json": encoded(state),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("init", "verify"))
    args = parser.parse_args()
    if args.action == "init":
        files = prepare()
        files["manifest.json"] = encoded({"schema": "unified37-controller-manifest-v1", "outputs": {name: digest(data) for name, data in files.items()}, "builder_sha256": digest(Path(__file__).read_bytes())})
        OUT.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            target = OUT / name
            if target.exists() and target.read_bytes() != data:
                raise ValueError(f"REFUSE_OVERWRITE_CREATE_REVISION {name}")
        for name, data in files.items():
            (OUT / name).write_bytes(data)
    manifest = load(OUT / "manifest.json")
    assert manifest["builder_sha256"] == digest(Path(__file__).read_bytes())
    for name, expected in manifest["outputs"].items():
        assert digest((OUT / name).read_bytes()) == expected, name
    inputs = load(OUT / "input-manifest.json")
    for row in inputs["inputs"] + inputs["selected_sources"]:
        assert digest((ROOT / row["path"]).read_bytes()) == row["sha256"], row["path"]
    assert metadata_only({"gold_id": "id", "query": "SECRET", "answer": "SECRET", "required_facts": ["SECRET"], "extra": {"query": "SECRET"}}) == {"gold_id": "id"}
    state = load(OUT / "state.json")
    assert state["obligations"]["blocked_remaining_evidence"] == 11
    assert state["train_admitted"] == 0 and state["new_split_issued"] is False
    print("PASS C0/C1: 74 source hashes;15 obligations=4 scoped/11 blocked; metadata-only guard; new TRAIN=0")


if __name__ == "__main__":
    main()
