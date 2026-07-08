"""RF9 Graphiti sidecar trace redaction gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_rag.runtime import graphiti_sidecar_experiment as rf9


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("data/laws/eval/rf9/trace_redaction"))
    parser.add_argument("--ci", action="store_true")
    args = parser.parse_args(argv)
    rf9.materialize_rf9(args.out_dir.parent)
    report = rf9.load_json(args.out_dir / "trace_redaction_report.json")
    print(json.dumps({"decision": report.get("decision"), "report": str(args.out_dir / "trace_redaction_report.json")}, ensure_ascii=False, sort_keys=True))
    return 1 if args.ci and report.get("decision") != "trace_redaction_pass" else 0


if __name__ == "__main__":
    raise SystemExit(main())
