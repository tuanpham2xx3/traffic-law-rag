"""Export retrieval-funnel rows to the JSONL answer-benchmark contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


CONTROL_VARIANT = "B_parser_only_router_guard"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--funnel", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--evidence",
        choices=("selected", "ranked"),
        default="selected",
        help="Use selector evidence, falling back to ranked top-k when empty.",
    )
    args = parser.parse_args()

    report = json.loads(args.funnel.read_text(encoding="utf-8"))
    exported = []
    for row in report.get("rows") or []:
        selected = [str(value) for value in row.get("selected_ids") or []]
        ranked = [str(value) for value in row.get("ranked_ids") or []]
        citations = selected if args.evidence == "selected" and selected else ranked
        exported.append(
            {
                "case_id": str(row["case_id"]),
                "variant": CONTROL_VARIANT,
                "hit_at_k": bool(row.get("selector_hit") if selected else row.get("reranked_10_hit")),
                "retrieved_citations": citations,
                "retrieval_source": "claim_aware_selector" if selected else "reranked_top_k_fallback",
            }
        )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in exported),
        encoding="utf-8",
    )
    print(json.dumps({"exported": len(exported), "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
