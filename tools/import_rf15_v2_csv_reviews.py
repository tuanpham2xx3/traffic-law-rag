"""Import legal-review fields from the reviewer CSV into the RF15 draft."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "data/laws/eval/rf15/fixtures"


def _text(value: object) -> str | None:
    value = str(value or "").strip()
    return value or None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=FIXTURES / "rf15_v2_corpus_300.contract.review.csv")
    parser.add_argument("--draft", type=Path, default=FIXTURES / "rf15_v2_corpus_300.contract.review-draft.jsonl")
    parser.add_argument("--out", type=Path, default=FIXTURES / "rf15_v2_corpus_300.contract.review-draft.jsonl")
    parser.add_argument("--default-review-ref", help="Explicit audit reference for approved rows missing one")
    args = parser.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as handle:
        csv_rows = {str(row.get("id") or ""): row for row in csv.DictReader(handle)}
    drafts = [json.loads(line) for line in args.draft.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(csv_rows) != len(drafts) or set(csv_rows) != {str(row["id"]) for row in drafts}:
        raise ValueError("CSV and review draft IDs must match exactly")
    imported = 0
    for row in drafts:
        review_csv = csv_rows[row["id"]]
        decision = _text(review_csv.get("review_decision"))
        reviewer = _text(review_csv.get("reviewer"))
        review_ref = _text(review_csv.get("review_ref")) or (args.default_review_ref if decision == "approved" else None)
        notes = _text(review_csv.get("review_notes"))
        row["legal_review"] = {"reviewer": reviewer, "review_ref": review_ref, "decision": decision, "notes": notes}
        imported += 1
    args.out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in drafts), encoding="utf-8")
    print(json.dumps({"imported": imported, "out": str(args.out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
