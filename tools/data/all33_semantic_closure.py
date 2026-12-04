"""Certify semantic duplicate closure for a bounded reviewed component set."""
from __future__ import annotations

import argparse
import difflib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage


class UnionFind:
    def __init__(self, items: list[str]):
        self.parent = {item: item for item in items}

    def find(self, item: str) -> str:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[max(a, b)] = min(a, b)


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold(), re.UNICODE))


def _pair_key(left: str, right: str) -> tuple[str, str]:
    if left == right:
        raise ValueError(f"semantic_pair_self_reference:{left}")
    return tuple(sorted((left, right)))


def _suspicious_pairs(component_text: dict[str, str]) -> set[tuple[str, str]]:
    ids = sorted(component_text)
    result = set()
    for index, left in enumerate(ids):
        for right in ids[index + 1:]:
            left_text = component_text[left].casefold()
            right_text = component_text[right].casefold()
            left_tokens, right_tokens = _tokens(left_text), _tokens(right_text)
            jaccard = len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens))
            sequence = difflib.SequenceMatcher(None, left_text, right_text).ratio()
            if jaccard >= 0.30 or sequence >= 0.65:
                result.add((left, right))
    return result


def certify_semantic_closure(
    components: list[dict],
    memberships: list[dict],
    units: list[dict],
    reviews: list[dict],
) -> tuple[list[dict], list[dict], dict]:
    candidates = {row["component_id"]: row for row in components if row["disposition"] == "candidate"}
    units_by_id = {row["unit_id"]: row for row in units}
    component_text = defaultdict(list)
    for membership in memberships:
        cid = membership["component_id"]
        unit = units_by_id[membership["unit_id"]]
        if cid in candidates and unit.get("disposition") == "eligible":
            component_text[cid].append(unit.get("inherited_clause_context", "") + " " + unit.get("quote", ""))
    texts = {cid: " ".join(parts).strip() for cid, parts in component_text.items()}
    if set(texts) != set(candidates):
        missing = sorted(set(candidates) - set(texts))
        raise ValueError(f"candidate_component_has_no_eligible_text:{missing}")

    review_by_pair = {}
    for review in reviews:
        pair = _pair_key(review["left_component_id"], review["right_component_id"])
        if review.get("reviewed") is not True or review.get("verdict") not in {"duplicate", "distinct"}:
            raise ValueError(f"invalid_semantic_pair_review:{pair[0]}:{pair[1]}")
        if pair in review_by_pair:
            raise ValueError(f"duplicate_semantic_pair_review:{pair[0]}:{pair[1]}")
        review_by_pair[pair] = review

    suspicious = _suspicious_pairs(texts)
    for left, right in sorted(suspicious):
        if (left, right) not in review_by_pair:
            raise ValueError(f"unreviewed_semantic_pair:{left}:{right}")

    uf = UnionFind(sorted(candidates))
    duplicate_pairs = 0
    for pair, review in review_by_pair.items():
        if pair[0] not in candidates or pair[1] not in candidates:
            raise ValueError(f"semantic_pair_not_candidate:{pair[0]}:{pair[1]}")
        if review["verdict"] == "duplicate":
            uf.union(*pair)
            duplicate_pairs += 1

    candidate_groups = defaultdict(list)
    for cid in candidates:
        candidate_groups[uf.find(cid)].append(cid)
    id_map = {}
    revised = []
    for group in sorted(candidate_groups.values(), key=min):
        rows = [candidates[cid] for cid in group]
        if len(group) == 1:
            new_id = group[0]
        else:
            new_id = "component::semantic::" + sha_bytes("\n".join(sorted(group)).encode())[:20]
        for cid in group:
            id_map[cid] = new_id
        revised.append({
            "component_id": new_id,
            "families": sorted({family for row in rows for family in row["families"]}),
            "instruments": sorted({instrument for row in rows for instrument in row["instruments"]}),
            "candidate_units": sum(row["candidate_units"] for row in rows),
            "disposition": "candidate",
            "reasons": [],
            "semantic_duplicate_closure_reviewed": True,
            "semantic_parent_component_ids": sorted(group),
            "train_admitted": False,
        })
    for component in components:
        if component["disposition"] != "candidate":
            revised.append(dict(component))

    remapped = []
    for membership in memberships:
        row = dict(membership)
        row["component_id"] = id_map.get(row["component_id"], row["component_id"])
        if row["component_id"] in {component["component_id"] for component in revised if component["disposition"] == "candidate"}:
            row["component_disposition"] = "candidate"
        remapped.append(row)

    summary = {
        "schema": "all33-bounded-semantic-component-closure-v1",
        "passed": True,
        "gate": "PASS_BOUNDED_SEMANTIC_COMPONENT_CLOSURE",
        "units": len(units),
        "unit_memberships": len(remapped),
        "components": len(revised),
        "component_dispositions": dict(Counter(row["disposition"] for row in revised)),
        "candidate_units_in_unblocked_components": sum(
            row["candidate_units"] for row in revised if row["disposition"] == "candidate"
        ),
        "candidate_components_before_semantic_merge": len(candidates),
        "candidate_components_after_semantic_merge": len(candidate_groups),
        "suspicious_pairs": len(suspicious),
        "reviewed_suspicious_pairs": len(suspicious),
        "duplicate_pairs_merged": duplicate_pairs,
        "semantic_duplicate_closure_reviewed": True,
        "authoring_allowed": False,
        "train_admitted": False,
        "limitations": [
            "Closure is certified only for the bounded reviewed eligible set; quarantined units are outside this revision.",
            "Pair review is semantic self-review, not current-law or independent legal certification.",
        ],
    }
    return sorted(revised, key=lambda row: row["component_id"]), remapped, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2-r21-bounded-reviewed")
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-coverage-v2-r22-semantic-closed/03-components")
    args = parser.parse_args()
    source = args.base / "03-components"
    components, memberships, summary = certify_semantic_closure(
        load_jsonl(source / "components.jsonl"),
        load_jsonl(source / "unit-membership.jsonl"),
        load_jsonl(args.base / "02-answer-units/answer-units.jsonl"),
        load_jsonl(args.reviews),
    )
    unresolved = load_jsonl(source / "unresolved-relations.jsonl")
    write_stage(
        args.out,
        {
            "components.jsonl": components,
            "unit-membership.jsonl": memberships,
            "unresolved-relations.jsonl": unresolved,
            "semantic-pair-reviews.jsonl": load_jsonl(args.reviews),
            "summary.json": summary,
        },
        schema="all33-bounded-semantic-component-manifest-v1",
        inputs=[source / "manifest.json", args.base / "02-answer-units/manifest.json", args.reviews, Path(__file__)],
        passed=True,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
