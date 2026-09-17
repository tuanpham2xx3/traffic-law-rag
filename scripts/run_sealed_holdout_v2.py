"""One-shot sealed holdout runner. The adapter must execute all cases without retries."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_eval.holdout_v2.official_run import preflight_official_run


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True, help="Externally recorded freeze digest")
    parser.add_argument("--vector-cache-sha256", required=True, help="Externally recorded vector digest")
    parser.add_argument("--config", type=Path, required=True, help="Current candidate configuration JSON")
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        config["vector_cache_sha256"] = config.get("vector_cache_sha256")
        if args.preflight_only:
            result = preflight_official_run(args.bundle_dir, config,
                expected_manifest_sha256=args.manifest_sha256,
                expected_vector_cache_sha256=args.vector_cache_sha256)
        else:
            result = {"allowed": False, "decision": "INVALID_PROTOCOL",
                      "errors": ["reviewed_official_adapter_not_implemented"]}
    except (OSError, ValueError, ImportError, AttributeError) as exc:
        result = {"allowed": False, "decision": "INVALID_PROTOCOL", "errors": [type(exc).__name__]}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result.get("allowed") and result.get("decision") in {"READY", "PASS_DEMO_CANDIDATE"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
