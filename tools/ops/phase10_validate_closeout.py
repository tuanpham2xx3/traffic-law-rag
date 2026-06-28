"""Validate Phase 10 promotion and closeout evidence without mutating deployment."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from traffic_eval.gates.phase10_canary_closeout_gate import validate_canary_closeout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--expected-config-fingerprint", required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    result = validate_canary_closeout(
        evidence,
        expected_config_fingerprint=args.expected_config_fingerprint,
    )
    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
