"""Promote fee-table facts only when an independent transcription agrees."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


def semantic_key(fact: dict[str, Any]) -> tuple[str, tuple[str, ...]]:
    values = fact.get("values") or {}
    cells = list(values.values())
    subject = str(cells[1] if len(cells) > 1 else "")
    subject = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", subject).casefold()).strip(" .;:")
    prices = tuple(
        str(value or "").strip()
        for name, value in values.items()
        if re.search(r"mức giá|lần đầu|định kỳ", name, re.I)
    )
    return subject, prices


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument("--tt238-second", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    primary = [json.loads(line) for line in args.primary.read_text(encoding="utf-8").splitlines() if line.strip()]
    second = [json.loads(line) for line in args.tt238_second.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_doc: dict[str, dict[tuple[str, tuple[str, ...]], list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for fact in primary:
        by_doc[str(fact["doc_id"])][semantic_key(fact)].append(fact)
    second_keys = {semantic_key(fact) for fact in second}
    approved: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    for fact in primary:
        doc_id = str(fact["doc_id"])
        key = semantic_key(fact)
        evidence: list[str] = []
        if doc_id == "TT-238-2016-TT-BTC" and key in second_keys:
            evidence.append("independent_model_transcription:gemini-3.8-flash")
        if doc_id == "TT-55-2022-TT-BTC" and key in by_doc["08-VBHN-BTC-2023"]:
            evidence.append("official_consolidated_text_match:08-VBHN-BTC-2023")
        if doc_id == "08-VBHN-BTC-2023":
            if key in by_doc["TT-55-2022-TT-BTC"]:
                evidence.append("amending_instrument_match:TT-55-2022-TT-BTC")
            elif key in by_doc["TT-238-2016-TT-BTC"]:
                evidence.append("base_instrument_match:TT-238-2016-TT-BTC")
        decision = "approved" if evidence and not fact.get("warnings") else "pending"
        ledger.append({"fact_id": fact["fact_id"], "decision": decision, "evidence": evidence, "warnings": fact.get("warnings") or []})
        if decision == "approved":
            promoted = dict(fact)
            promoted["review_status"] = "verified_visual"
            promoted["verification_evidence"] = evidence
            approved.append(promoted)
    pending = [row for row in ledger if row["decision"] != "approved"]
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "approved_table_facts.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in approved), encoding="utf-8")
    (args.out / "promotion_ledger.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger), encoding="utf-8")
    summary = {"submitted": len(primary), "approved": len(approved), "pending": len(pending), "gate_pass": not pending}
    (args.out / "promotion_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if not pending else 1


if __name__ == "__main__":
    raise SystemExit(main())
