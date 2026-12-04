"""Build semantic sidecars for the 24 reviewed non-TT47 table blocks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from traffic_corpus.ingestion.non_tt47_table_semantics import build_non_tt47_bundle


DEFAULT_CLEAN_ROOT = Path("data/laws/preprocessed/clean-gemini-9router-20260908")
DEFAULT_OUT = Path("data/laws/curation/tables_v1/non_tt47_20260909")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--clean-root", type=Path, default=DEFAULT_CLEAN_ROOT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    result = build_non_tt47_bundle(clean_root=args.clean_root, out_dir=args.out)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
