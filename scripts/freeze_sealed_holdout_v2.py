"""Offline, fail-closed freeze of reviewed sealed holdout v2 inputs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from traffic_eval.holdout_v2.freeze import freeze_holdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidate", "corpus", "pdf-dir", "audit-1", "audit-2", "decisions"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--observed", type=Path, action="append", required=True)
    parser.add_argument("--generation-run", type=Path, required=True)
    parser.add_argument("--vector-cache", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    cases = yaml.safe_load(args.candidate.read_text(encoding="utf-8"))["cases"]
    result = freeze_holdout(cases=cases, validation=None, output_dir=args.out_dir,
                            inputs={"candidate": args.candidate, "corpus": args.corpus,
                                    "vector_cache": args.vector_cache,
                                    "pdf_dir": args.pdf_dir, "audit_1": args.audit_1,
                                    "audit_2": args.audit_2, "decisions": args.decisions,
                                    "observed": args.observed, "generation_run": args.generation_run})
    print(json.dumps(result, ensure_ascii=False))
    if not result["frozen"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
