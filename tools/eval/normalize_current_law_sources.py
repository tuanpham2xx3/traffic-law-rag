"""Curate research transport schemas without approving legal identity or events."""
import argparse
import json
from pathlib import Path

from tools.eval.current_law_coverage import SOURCE_ROLES, validate_url, write_json


def normalize(rows, symbols, roles, targets):
    result, seen = [], set()
    for row in rows:
        role = roles.get(row.get("role"))
        if role not in SOURCE_ROLES:
            raise ValueError("unmapped research role")
        source_id = row["source_id"]
        if source_id in seen:
            raise ValueError("duplicate source ID")
        seen.add(source_id)
        identity = row["canonical_legal_id"]
        result.append({"source_id": source_id,
                       "canonical_legal_id": symbols.get(identity, identity),
                       "url": validate_url(row["url"]), "role": role,
                       "candidate_target_ids": targets.get(identity, []),
                       "research_role": row["role"], "review_status": "UNREVIEWED",
                       "current_law_certified": False})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", nargs="+", required=True, type=Path)
    parser.add_argument("--inventory", required=True, type=Path)
    parser.add_argument("--mapping", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    inventory = [json.loads(l) for l in args.inventory.read_text(encoding="utf-8").splitlines()]
    symbols = {r["official_symbol"]: r["canonical_legal_id"] for r in inventory}
    config = json.loads(args.mapping.read_text(encoding="utf-8"))
    rows = []
    for path in args.inputs:
        rows.extend(json.loads(path.read_text(encoding="utf-8"))["sources"])
    entries = normalize(rows, symbols, config["roles"], config["candidate_targets"])
    write_json(args.output, {"entries": entries, "current_law_certified": False})
    print(json.dumps({"source_count": len(entries), "current_law_certified": False}))


if __name__ == "__main__":
    main()
