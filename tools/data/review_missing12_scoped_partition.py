"""Independent read-only finite selected-scope residual-disposition review."""
from collections import defaultdict
from pathlib import Path
import json
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest


def main():
    base=ROOT/"reports";proof=base/"missing12-scoped-partition-proof-v1";selected=base/"missing12-atomic-candidates-v1";bundle=base/"missing12-source-revision-bundle-v2";reviewed=base/"missing12-relation-completion-v2"
    for stage in (proof,selected,bundle,reviewed):
        if errors:=_verify_stage_manifest(stage):raise ValueError(errors)
    def read(stage,name):return load_jsonl(stage/name)
    units={u["unit_id"]:u for u in read(bundle,"answer-units.jsonl")}
    facts=read(selected,"atomic-candidates.jsonl")
    residual=read(proof,"retained-residuals.jsonl")
    original=read(reviewed,"residual-obligations.jsonl")
    assert {r["original_receipt"] for r in residual if isinstance(r["original_receipt"],int)}==set(range(len(original)))
    groups=read(proof,"family-groups.jsonl");owner={f:set(r["families"]) for r in groups for f in r["families"]}
    receipts={r["fact_id"]:r for r in read(proof,"fact-disjointness.jsonl")}
    registry=read(bundle,"source-files.jsonl");docs={r["instrument_id"] for r in registry}
    pins=set();cache={}
    def source(path):
        path=Path(path)
        if not path.is_absolute():path=ROOT/"data/laws/unified37/v1"/path
        pins.add(path)
        if path not in cache:cache[path]=path.read_bytes()
        return cache[path]
    def exact(r,quote_key="exact_quote"):
        data=source(r["source_md"]);quote=r[quote_key]
        assert sha_bytes(data)==r["source_sha256"]
        assert data.decode("utf-8-sig")[r["char_start"]:r["char_end"]]==quote
        assert sha_bytes(quote.encode())==r["quote_sha256"]
    for r in residual:
        exact(r)
        assert r["disposition"]=="NO_AUTHORING_RETAINED_UNRESOLVED"
        if r["kind"]=="external_target_absent":assert all(t["instrument_id"] not in docs for t in r["targets"])
    # Independently verify whole-file partition accounting; these labels are
    # never interpreted as permission to author normative source units.
    partitions=read(reviewed,"source-partitions.jsonl");partgroups=defaultdict(list)
    for r in partitions:exact(r);partgroups[r["source_md"]].append(r)
    for path,rows in partgroups.items():
        rows.sort(key=lambda r:r["char_start"])
        assert rows[0]["char_start"]==0
        assert all(a["char_end"]==b["char_start"] for a,b in zip(rows,rows[1:]))
        assert rows[-1]["char_end"]==len(source(path).decode("utf-8-sig"))
    checks=[]
    for f in facts:
        unit=units[f["unit_id"]]
        assert unit["family"]==f["family"]
        exact(f["source"],"raw_quote")
        assert f["source"]["source_sha256"]==unit["source_sha256"] and f["source"]["char_start"]>=unit["char_start"] and f["source"]["char_end"]<=unit["char_end"]
        context=[units[k] for k in (f["unit_id"],f["complete_heading_unit_id"],f.get("parent_unit_id")) if k]
        fs=owner[f["family"]]
        assert set(receipts[f["fact_id"]]["reachable_families"])==fs
        hits=[]
        for r in residual:
            for c in context:
                exact(c,"raw_quote")
                if c["source_sha256"]==r["source_sha256"] and max(c["char_start"],r["char_start"])<min(c["char_end"],r["char_end"]):hits.append(r["residual_id"])
            for target in r["targets"]:
                for family in fs:
                    doc,namespace=family.split("::",1)
                    if doc!=target["instrument_id"]:continue
                    if target["kind"]=="whole_instrument" or (target["kind"]=="form_or_appendix" and not namespace.startswith("dieu_") and namespace!="preamble"):hits.append(r["residual_id"])
        protected={x.split("::")[0] for x in fs}&{"TT-11-2024-BGTVT","TT-73-2024-BCA"}
        assert not hits and not protected
        checks.append(dict(fact_id=f["fact_id"],unit_id=f["unit_id"],family=f["family"],context_units_checked=[x["unit_id"] for x in context],reachable_family_count=len(fs),verdict="PASS_FINITE_RESIDUAL_DISPOSITION",reviewer="Codex /root/missing12_relation_closure",authoring_authorized=False))
    # Narrowed source target sets were read independently of root's proof:
    # TT13Art12 items1..11 normative;12forms;TT51Art1 items1,2,5 normative;
    # 3 mixes Art37+appendix04;4 appendix02;6 DKX07/08/09 forms.
    items=read(reviewed,"reviewed-operative-item-obligations.jsonl")
    for doc,article,wanted in [("TT-13-2025-BCA","12",{str(x) for x in range(1,13)}),("TT-51-2025-BCA","1",{str(x) for x in range(1,7)})]:
        group=[x for x in items if x["source_instrument"]==doc and x["source_outer_article"]==article]
        assert {x["source_item"] for x in group}==wanted
        for x in group:exact(x)
    aliases=read(reviewed,"carried-semantic-alias-receipts.jsonl")
    assert len(aliases)==5
    for a in aliases:
        assert a["right_family"] in owner[a["left_family"]]
        for side in ("left","right"):
            u=units[a[side+"_unit_id"]]
            assert u["quote_sha256"]==a[side+"_quote_sha256"]
    summary=dict(gate="PASS_FINITE_SELECTED_SCOPE_RESIDUAL_DISPOSITION",selected_facts=len(checks),passed=len(checks),source_partitions_exact=len(partitions),original_residual_receipts_accounted=len(original),retained_residual_ranges=len(residual),old_aliases_verified=len(aliases),errors=[],authoring_authorized=0,train_admissions=0,global_all33_stop_unchanged=True,full_declarations_certified=False,legal_current_certified=False,semantic_novelty_certified=False,split_authorization_reviewed=False,review_limits=["Finite residual ledger plus selected source/context and reachable family checks only; no blanket declaration or hidden external semantic-alias certification.","Underlying article witness semantics and PDF atomic claim review remain separate pinned stages.","Partition_kind is accounting metadata, not an eligibility decision; residual unit intervals must stay noneligible in downstream allocation.","Baseline evaluation and TRAIN lineage must still pass freeze_split unchanged."])
    write_stage(base/"missing12-scoped-partition-proof-review-v1",{"fact-review-receipts.jsonl":checks,"summary.json":summary},schema="missing12-scoped-partition-proof-independent-review-v1",inputs=[Path(__file__),ROOT/"tools/data/missing12_scoped_partition.py",*[s/"manifest.json" for s in (proof,selected,bundle,reviewed)],*sorted(pins)],passed=True)
    print(json.dumps(summary))

if __name__=="__main__":main()
