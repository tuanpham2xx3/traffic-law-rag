"""Close literal duplicates and source-bound amendment spans at article level.

This produces a conservative candidate graph. Unbound effects carry quarantine
reasons; document declarations alone never union unrelated article families.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage


class UnionFind:
    def __init__(self, items):
        self.parent = {item: item for item in items}

    def find(self, item):
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left, right):
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[max(a, b)] = min(a, b)


def article_family(doc: str, locator: str) -> str | None:
    match = re.search(r"Điều\s*(\d+[a-zđ]?)", locator or "", re.I)
    return f"{doc}::dieu_{match.group(1)}" if match else None


def provision_locator_witnesses(doc: str, provisions: list[str], units: list[dict]) -> list[dict]:
    """Bind explicit article/clause/point locators to exact structural units.

    A witness is emitted only when every target locator maps to one article in
    the named instrument and its requested clause/point exists in the pinned
    unit ledger. Unsupported or ambiguous locator strings fail closed.
    """
    doc_units = [row for row in units if row.get("instrument_id") == doc]
    witnesses = []
    for locator in provisions:
        articles = re.findall(r"Điều\s*(\d+[a-zđ]?)", locator or "", re.I)
        appendices = re.findall(r"Phụ\s+lục\s+([IVXLCDM]+|\d+)", locator or "", re.I)
        clauses = re.findall(r"khoản\s*(\d+[a-z]?)", locator or "", re.I)
        points = re.findall(r"điểm\s*([a-zđ])", locator or "", re.I)
        if len(articles) + len(appendices) != 1 or len(clauses) > 1 or len(points) > 1:
            return []
        if appendices:
            label = appendices[0].upper()
            family = f"{doc}::phu_luc_{label}"
            matches = [row for row in doc_units if row.get("family") == family]
        else:
            article = articles[0].lower()
            family = f"{doc}::dieu_{article}"
            matches = [row for row in doc_units if str(row.get("article") or "").lower() == article]
            if clauses:
                clause = clauses[0].lower()
                matches = [row for row in matches if str(row.get("clause") or "").lower() == clause]
            if points:
                point = points[0].lower()
                matches = [row for row in matches if str(row.get("point") or "").lower() == point]
        if not matches:
            return []
        witnesses.append({"locator": locator, "family": family,
                          "unit_ids": sorted({row["unit_id"] for row in matches}),
                          "source_sha256s": sorted({row["source_sha256"] for row in matches}),
                          "quote_sha256s": sorted({row["quote_sha256"] for row in matches})})
    return witnesses


def quote_families(binding: dict, units_by_source: dict[str, list[dict]]) -> set[str]:
    """Re-find an exact whitespace-only quote; do not trust old byte offsets."""
    if binding.get("status") != "PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE":
        return set()
    matches = binding.get("matches", [])
    if len(matches) != 1:
        return set()
    witness = matches[0]
    rows = units_by_source.get(witness.get("source_id"), [])
    quote = normalized(witness.get("exact_source_excerpt", ""))
    if not quote or not rows or any(row["source_sha256"] != witness.get("markdown_sha256") for row in rows):
        return set()
    # The full source is partitioned into consecutive exact spans; scan token
    # positions in their joined normalized form to handle CRLF safely.
    full = ""
    spans = []
    for row in rows:
        start = len(full)
        full += (" " if full else "") + row["quote"]
        spans.append((start, len(full), row["family"]))
    start = full.find(quote)
    if start < 0 or full.find(quote, start + 1) >= 0:
        return set()
    end = start + len(quote)
    return {family for lo, hi, family in spans if lo < end and hi > start and "::preamble" not in family}


def duplicate_body(row: dict) -> str:
    """Remove a source heading prefix before exact duplicate comparison.

    Consolidated and original instruments can carry the same operative text
    with different Markdown/article heading syntax. The heading metadata is
    source-bound and lets exact body duplicates join without fuzzy matching.
    """
    quote = normalized(row["quote"])
    heading = normalized(row.get("heading_context", ""))
    quote = re.sub(r"^\s*#{1,6}\s+", "", quote)
    heading = re.sub(r"^\s*#{1,6}\s+", "", heading)
    if heading and quote.casefold().startswith(heading.casefold()):
        quote = quote[len(heading):].strip()
    return quote


def build_components(units: list[dict], effects: list[dict], declarations: list[dict]) -> tuple[list[dict], list[dict], list[dict], dict]:
    families = sorted({row["family"] for row in units})
    uf = UnionFind(families)
    by_source = defaultdict(list)
    by_doc = defaultdict(set)
    for row in units:
        by_source[row["source_id"]].append(row)
        by_doc[row["instrument_id"]].add(row["family"])
    blocked = defaultdict(set)
    unresolved = []
    edges = []
    quote_owners = {}
    # Literal duplicate body and literal inherited context are grouped. These
    # checks deliberately preserve digits, accents, units, d/đ and negation.
    for row in units:
        if row["disposition"] != "eligible":
            continue
        key = duplicate_body(row).casefold()
        if not key:
            continue
        if key in quote_owners:
            uf.union(row["family"], quote_owners[key])
            edges.append({"kind": "literal_duplicate", "source": row["family"], "target": quote_owners[key]})
        else:
            quote_owners[key] = row["family"]
    localized_pair_records = defaultdict(list)
    for effect in effects:
        source_doc, target_doc = effect.get("source_doc"), effect.get("target_doc")
        source_bound = quote_families(effect.get("source_quote") or {}, by_source)
        target_bound = quote_families(effect.get("target_quote") or {}, by_source)
        source_hint = article_family(source_doc, effect.get("source_provision", ""))
        target_hints = {article_family(target_doc, locator) for locator in effect.get("target_provisions", [])}
        locator_witnesses = provision_locator_witnesses(target_doc, effect.get("target_provisions") or [], units)
        locator_families = {row["family"] for row in locator_witnesses}
        target_locator_bound = bool(locator_witnesses) and all(row["family"] in uf.parent for row in locator_witnesses)
        hinted = {value for value in ({source_hint} | target_hints | locator_families) if value in uf.parent}
        members = source_bound | target_bound | hinted
        members &= set(uf.parent)
        if members:
            first = min(members)
            for member in members:
                uf.union(first, member)
            edges.append({"kind": "amendment_effect_conservative_article_closure", "edge_id": effect.get("edge_id"),
                          "families": sorted(members), "source_quote_bound": bool(source_bound),
                          "target_quote_bound": bool(target_bound), "target_locator_bound": target_locator_bound,
                          "target_locator_witnesses": locator_witnesses})
        # An added clause/point normally has no quote in the pre-amendment
        # target edition. Requiring a target quote for `adds` incorrectly
        # quarantines a well-bound insertion. Close only when the operative
        # source quote is unique AND every explicit target provision resolves
        # to an article family already present in the target instrument. New
        # articles/appendices without an in-corpus parent remain unresolved.
        added_target_bound = (
            effect.get("operation") == "adds"
            and bool(source_bound)
            and bool(target_hints)
            and all(hint is not None and hint in uf.parent for hint in target_hints)
        )
        resolved = bool(source_bound and (target_bound or target_locator_bound or added_target_bound))
        localized_pair_records[(source_doc, target_doc)].append({
            "resolved": resolved,
            "declared_relation_scope_complete": effect.get("declared_relation_scope_complete") is True,
        })
        if resolved and added_target_bound and not target_bound:
            edges.append({"kind": "verified_added_provision_parent_closure",
                          "edge_id": effect.get("edge_id"),
                          "families": sorted(members),
                          "source_quote_bound": True,
                          "target_quote_bound": False,
                          "target_quote_absence_expected": True})
        if not resolved:
            # Fail closed per side: use exact quote bindings, then a localized
            # provision hint, and only broaden to the whole in-corpus document
            # when that side cannot be localized. An external source must not
            # cause an empty quarantine set while its in-corpus target remains
            # eligible.
            affected = set(members)
            if not source_bound:
                if source_hint in uf.parent:
                    affected.add(source_hint)
                else:
                    affected.update(by_doc.get(source_doc, set()))
            if not target_bound:
                localized_targets = {hint for hint in target_hints if hint in uf.parent}
                if localized_targets:
                    affected.update(localized_targets)
                else:
                    affected.update(by_doc.get(target_doc, set()))
            reason = "effect_source_or_target_quote_not_uniquely_bound"
            for member in affected:
                blocked[member].add(reason)
            unresolved.append({"edge_id": effect.get("edge_id"), "source_doc": source_doc, "target_doc": target_doc,
                               "source_provision": effect.get("source_provision"), "target_provisions": effect.get("target_provisions"),
                               "affected_families": sorted(affected), "reason": reason,
                               "external_source": source_doc not in by_doc, "external_target": target_doc not in by_doc})
    for declaration in declarations:
        pair = (declaration.get("source_doc"), declaration.get("target_doc"))
        pair_records = localized_pair_records.get(pair, [])
        pair_fully_localized = (
            bool(pair_records)
            and all(row["resolved"] for row in pair_records)
            and any(row["declared_relation_scope_complete"] for row in pair_records)
        )
        if pair_fully_localized:
            continue
        affected = by_doc.get(pair[0], set()) | by_doc.get(pair[1], set())
        if not affected:
            continue
        reason = (
            "declared_document_effect_not_fully_localized"
            if pair_records
            else "declared_document_effect_has_no_localized_effect_record"
        )
        for family in affected:
            blocked[family].add(reason)
        unresolved.append({"edge_id": declaration.get("record_id"), "source_doc": pair[0], "target_doc": pair[1],
                           "affected_families": sorted(affected), "reason": reason})
    grouped = defaultdict(list)
    for family in families:
        grouped[uf.find(family)].append(family)
    components = []
    membership = []
    for members in sorted(grouped.values(), key=lambda values: values[0]):
        cid = "component::" + sha_bytes("\n".join(sorted(members)).encode())[:24]
        reasons = sorted({reason for member in members for reason in blocked[member]})
        component_units = [row for row in units if row["family"] in set(members)]
        eligible = [row for row in component_units if row["disposition"] == "eligible"]
        status = "quarantined" if reasons else "candidate" if eligible else "excluded"
        components.append({"component_id": cid, "families": sorted(members),
                           "instruments": sorted({row["instrument_id"] for row in component_units}),
                           "candidate_units": len(eligible), "disposition": status, "reasons": reasons,
                           "semantic_duplicate_closure_reviewed": False, "train_admitted": False})
        for row in component_units:
            membership.append({"unit_id": row["unit_id"], "family": row["family"], "component_id": cid,
                               "unit_disposition": row["disposition"], "component_disposition": status})
    summary = {"schema": "all33-component-closure-v1", "passed": True,
               "gate": "PASS_STRUCTURAL_COMPONENT_ACCOUNTING_SEMANTIC_REVIEW_PENDING",
               "units": len(units), "unit_memberships": len(membership), "components": len(components),
               "component_dispositions": dict(Counter(row["disposition"] for row in components)),
               "candidate_units_in_unblocked_components": sum(row["candidate_units"] for row in components if row["disposition"] == "candidate"),
               "effect_records": len(effects), "unresolved_relation_records": len(unresolved),
               "structural_edges": len(edges), "semantic_duplicate_closure_reviewed": False,
               "authoring_allowed": False, "train_admitted": False,
               "limitations": ["Whole-article closure is conservative; it may merge unrelated clauses in the same article.",
                               "Literal duplicates are detected; paraphrased equivalent facts still require semantic review.",
                               "A uniquely rebound quote is source-relative evidence, not legal-effect or timeline certification."]}
    return components, membership, unresolved, {"summary": summary, "edges": edges}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--units", type=Path, default=ROOT / "reports/all33-coverage-v2/02-answer-units/answer-units.jsonl")
    parser.add_argument("--relations", type=Path, default=ROOT / "data/laws/unified37/v1/relationships")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/all33-coverage-v2/03-components")
    args = parser.parse_args()
    bindings = args.relations / "current-bindings-v1/bindings.jsonl"
    declarations = args.relations / "declared-document-relations.jsonl"
    components, membership, unresolved, extra = build_components(load_jsonl(args.units), load_jsonl(bindings), load_jsonl(declarations))
    write_stage(args.out, {"components.jsonl": components, "unit-membership.jsonl": membership,
                          "unresolved-relations.jsonl": unresolved, "closure-edges.jsonl": extra["edges"], "summary.json": extra["summary"]},
                schema="all33-component-manifest-v1", inputs=[args.units, bindings, declarations, Path(__file__)], passed=True)
    print(json.dumps(extra["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
