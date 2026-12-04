"""Immutable, fail-closed selected-focus relation graph and precise obligations.

This accounting proposal does not replace the existing declaration gate.
"""
from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_component_closure import UnionFind
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

PROTECTED = {"TT-11-2024-BGTVT", "TT-73-2024-BCA"}
STAGES = ["missing12-source-revision-bundle-v2", "missing12-fact-novelty-review-v1", "missing12-fact-locators-v1", "missing12-fact-targets-v1", "missing12-decree-target-witnesses-v1", "missing12-circular-target-witnesses-v1", "missing12-mixed-effect-items-v3", "missing12-external-relation-scopes-v1", "missing12-tt105-typed-effects-v1"]

def path_of(value):
    path = Path(value)
    return path if path.is_absolute() else ROOT / "data/laws/unified37/v1" / path

def check_span(path, digest, start, end, quote, quote_digest):
    data = path_of(path).read_bytes()
    if sha_bytes(data) != digest:
        raise ValueError("source_hash_mismatch:" + str(path))
    text = data.decode("utf-8-sig")
    if not 0 <= start < end <= len(text) or text[start:end] != quote or sha_bytes(quote.encode("utf-8")) != quote_digest:
        raise ValueError("exact_span_mismatch:" + str(path))

def graph(units, witnesses, aliases):
    families = {u["family"] for u in units}
    uf = UnionFind(families)
    edges = []
    for row in witnesses:
        doc = row["source_scope_id"].split("::")[0]
        article = row["source_scope_id"].rsplit("outer_article_", 1)[1]
        left, right = doc + "::dieu_" + article, row["target_family"]
        if left not in families or right not in families:
            raise ValueError("missing_graph_family:" + left + ":" + right)
        uf.union(left, right)
        edges.append(dict(kind="conservative_article_witness", left_family=left, right_family=right, source_scope_id=row["source_scope_id"], semantic_effect_certified=False))
    byid = {u["unit_id"]: u for u in units}
    if len(aliases) != 5:
        raise ValueError("five_old_aliases_required")
    for row in aliases:
        for side in ("left", "right"):
            unit = byid[row[side+"_unit_id"]]
            if unit["family"] != row[side+"_family"] or unit["quote_sha256"] != row[side+"_quote_sha256"]:
                raise ValueError("old_alias_witness_mismatch")
        uf.union(row["left_family"], row["right_family"])
        edges.append(dict(row, kind="carried_old_semantic_alias"))
    groups = defaultdict(list)
    for family in sorted(families):
        groups[uf.find(family)].append(family)
    return uf, groups, edges

def main():
    base = ROOT / "reports"
    for name in STAGES:
        errors = _verify_stage_manifest(base/name)
        if errors: raise ValueError(errors)
    def read(stage, name): return load_jsonl(base/stage/name)
    units = read(STAGES[0], "answer-units.jsonl")
    for u in units:
        check_span(u["source_md"],u["source_sha256"],u["char_start"],u["char_end"],u["raw_quote"],sha_bytes(u["raw_quote"].encode()))
    witnesses = read("missing12-decree-target-witnesses-v1", "target-article-witnesses.jsonl") + read("missing12-circular-target-witnesses-v1", "target-article-witnesses.jsonl")
    for w in witnesses:
        check_span(w["target_source_md"],w["target_source_sha256"],w["target_char_start"],w["target_char_end"],w["exact_target_article_scope"],w.get("target_quote_sha256",w.get("target_raw_quote_sha256")))
    alias_path = base/"all33-lineage-repaired-split-v2/manual-semantic-alias-receipts.jsonl"
    aliases = load_jsonl(alias_path)
    uf, groups, edges = graph(units,witnesses,aliases)
    declarations_path = ROOT/"data/laws/unified37/v1/relationships/declared-document-relations.jsonl"
    declarations = load_jsonl(declarations_path)
    held = read("missing12-tt105-typed-effects-v1", "held-form-scopes.jsonl")
    external = read("missing12-external-relation-scopes-v1", "external-relation-scopes.jsonl")
    foci = read("missing12-fact-novelty-review-v1", "refined-fact-foci.jsonl")
    locators = {r["fact_review_id"]:r for r in read("missing12-fact-locators-v1", "fact-locators.jsonl")}
    receipts=[]
    for f in foci:
        family=f["source_family"]
        members=groups[uf.find(family)]
        docs={m.split("::")[0] for m in members}
        obligations=[dict(record_id=d["record_id"],source_doc=d["source_doc"],target_doc=d["target_doc"],invariant="whole_pair_gate_requires_exhaustive_operative_scope_partition_and_all_bound_effects", disposition="HOLD_DECLARATION_COMPLETENESS_NOT_PROVEN") for d in declarations if docs & {d["source_doc"],d["target_doc"]}]
        receipts.append(dict(fact_review_id=f["fact_review_id"],unit_id=f["unit_id"],source_family=family,source_container=locators[f["fact_review_id"]]["source_container"],component_families=members,protected_instruments=sorted(docs&PROTECTED),declaration_obligations=obligations,external_scope_obligations=[r for r in external if r["source_instrument"] in docs],held_form_obligations=[r for r in held if r.get("target_instrument") in docs or r["source"]["instrument_id"] in docs],disposition="QUARANTINE_PROTECTED_COMPONENT" if docs&PROTECTED else "HOLD_RELATION_PARTITION_PROOF_PENDING",authoring_authorized=False))
    summary=dict(gate="HOLD_RELATION_PARTITION_PROOF_PENDING",foci=len(receipts),article_witnesses=len(witnesses),old_alias_receipts=len(aliases),source_units_exact_checked=len(units),protected_focus_components=sum(bool(r["protected_instruments"]) for r in receipts),authoring_slots=0,train_admissions=0,source_span_errors=0,completion_certified=False,review_scope="Exact byte/span checks and conservative graph accounting; no new exhaustive operative-effect semantic review",remaining_invariant="Each declaration needs source-bound exhaustive operative-item partition including appendices, forms and incoming effects; article existence alone cannot prove it.")
    payload={"focus-relation-dispositions.jsonl":receipts,"proposal-edges.jsonl":edges,"carried-semantic-alias-receipts.jsonl":aliases,"summary.json":summary}
    inputs=[Path(__file__),alias_path,declarations_path]+[base/s/"manifest.json" for s in STAGES]+sorted({path_of(u["source_md"]) for u in units})
    write_stage(base/"missing12-relation-completion-v1",payload,schema="missing12-relation-completion-v1",inputs=inputs,passed=False)
    print(json.dumps(summary))

if __name__ == "__main__": main()
