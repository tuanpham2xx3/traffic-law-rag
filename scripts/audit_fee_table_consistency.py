"""Deterministic consistency audit for the six-document fee-table batch."""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


def _key(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", text).strip(" .;:")


def _subject_and_prices(fact: dict[str, Any]) -> tuple[str, tuple[str, ...]]:
    values = fact.get("values") or {}
    subject = ""
    prices: list[str] = []
    for index, (name, value) in enumerate(values.items()):
        if index == 1:
            subject = str(value or "")
        if re.search(r"mức giá|lần đầu|định kỳ", name, re.I):
            prices.append(str(value or "").strip())
    return _key(subject), tuple(prices)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--facts", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    facts = [json.loads(line) for line in args.facts.read_text(encoding="utf-8").splitlines() if line.strip()]
    maps: dict[str, dict[str, list[tuple[tuple[str, ...], str]]]] = defaultdict(lambda: defaultdict(list))
    for fact in facts:
        subject, prices = _subject_and_prices(fact)
        if subject and prices and any(prices):
            maps[str(fact["doc_id"])][subject].append((prices, str(fact["fact_id"])))

    current = maps.get("08-VBHN-BTC-2023", {})
    amendment = maps.get("TT-55-2022-TT-BTC", {})
    common = sorted(set(current) & set(amendment))
    exact: list[dict[str, Any]] = []
    mismatch: list[dict[str, Any]] = []
    for subject in common:
        current_prices = sorted({row[0] for row in current[subject]})
        amendment_prices = sorted({row[0] for row in amendment[subject]})
        record = {"subject": subject, "consolidated": current_prices, "tt55": amendment_prices}
        (exact if current_prices == amendment_prices else mismatch).append(record)

    duplicates = []
    for doc_id, rows in maps.items():
        for subject, occurrences in rows.items():
            distinct = sorted({item[0] for item in occurrences})
            if len(distinct) > 1:
                duplicates.append({"doc_id": doc_id, "subject": subject, "prices": distinct, "fact_ids": [item[1] for item in occurrences]})

    result = {
        "facts": len(facts),
        "08_vs_tt55_common_subjects": len(common),
        "08_vs_tt55_exact": len(exact),
        "08_vs_tt55_mismatches": mismatch,
        "conflicting_duplicate_subjects": duplicates,
        "gate_pass": not mismatch and not duplicates and bool(common),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key not in {"08_vs_tt55_mismatches", "conflicting_duplicate_subjects"}}, ensure_ascii=False))
    print(json.dumps({"mismatches": len(mismatch), "duplicate_conflicts": len(duplicates)}, ensure_ascii=False))
    return 0 if result["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
