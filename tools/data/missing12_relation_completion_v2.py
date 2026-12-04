"""Exact source-root partitions and finite reviewed mixed-item target obligations.

Does not change closure, split, eligibility or authoring gates. Excluded-target
metadata witnesses must be supplied by a subsequent independently pinned stage.
"""
from __future__ import annotations
import json
import re
from collections import defaultdict
from pathlib import Path
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.missing12_relation_completion import path_of, check_span
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

# All operative top-level clauses of the two source roots were read. A union of
# article targets is intentionally conservative and not semantic equivalence.
REVIEWED = {
 ("TT-13-2025-BCA","12"): {
 1: (["3"],[]),2:(["3"],[]),3:(["4"],[]),4:(["4"],[]),5:(["4"],[]),
 6:(["11"],[]),7:(["14"],[]),8:(["27"],[]),9:(["34"],[]),
 10:(["10","3","14","17","20","21","26","29"],[]),11:(["4"],[]),
 12:([],["form:DKX01","form:DKX02","form:DKX03","form:DKX05","form:DKX06","form:DKX07","form:DKX08","form:DKX09","form:DKX10"])},
 ("TT-51-2025-BCA","1"):{1:(["3"],[]),2:(["4"],[]),3:(["37"],["appendix:04:point:2.1.2"]),4:([],["appendix:02"]),5:(["40"],[]),6:([],["form:DKX07/79","form:DKX08/79","form:DKX09/79"])},
 ("ND-241-2026","25"):{1:(["6","9","17","20","26","28","58","60","61","62","69"],[]),2:(["60"],[]),3:(["20","60"],[]),4:([],["appendix:I:forms:01,02,03,04","appendix:II","appendix:III:forms:01,02,03,04,05","appendix:IV:forms:01,02","appendix:V:forms:01,02","appendix:VI:forms:01,02,03,04","appendix:X:replaced_by_VII"]),5:(["17"],[])},
}

def exact_partition(text, starts):
    """Partition every character once; never silently drop preamble or suffix."""
    points=sorted(set([0,len(text),*starts]))
    if points[0]!=0 or points[-1]!=len(text) or any(x<0 or x>len(text) for x in points):
        raise ValueError("invalid_partition_boundary")
    return [(lo,hi,text[lo:hi]) for lo,hi in zip(points,points[1:]) if hi>lo]

def operative_items(scope, expected):
    # Curly/opening quote excludes replacement target numbering; operation lead
    # is required so numerical facts cannot manufacture a source item.
    matches=list(re.finditer(r"(?m)^(\d+)\. (?:Sửa đổi|Bổ sung|Thay thế|Bỏ cụm|Bãi bỏ)",scope))
    numbers=[int(m.group(1)) for m in matches]
    if numbers != list(expected):
        raise ValueError("operative_item_set_mismatch:"+str(numbers))
    return [(int(m.group(1)),m.start(),matches[i+1].start() if i+1<len(matches) else len(scope)) for i,m in enumerate(matches)]

def main():
    base=ROOT/"reports"
    stages=["missing12-source-revision-bundle-v2","missing12-relation-scopes-v1","missing12-circular-target-witnesses-v1","missing12-mixed-effect-items-v3","missing12-external-relation-scopes-v1","missing12-tt105-scopes-v2","missing12-relation-completion-v1"]
    for s in stages:
        errors=_verify_stage_manifest(base/s)
        if errors: raise ValueError(errors)
    def read(stage,file):return load_jsonl(base/stage/file)
    registry=read(stages[0],"source-files.jsonl")
    units=read(stages[0],"answer-units.jsonl")
    bydoc=defaultdict(list)
    for u in units:bydoc[u["instrument_id"]].append(u)
    old=read("missing12-relation-scopes-v1","source-scopes.jsonl")
    roots=defaultdict(list)
    for r in old: roots[r["instrument_id"]].append(r)
    tt105=read("missing12-tt105-scopes-v2","source-scopes.jsonl")
    roots["TT-105-2026-BCA"]=tt105
    partitions=[]; scoped=[]; pins=set(); current_roots={}
    for doc,rows in roots.items():
        source_paths={path_of(u["source_md"]) for u in bydoc[doc]}
        # TT13 part2 has forms, and is not silently swallowed into part1.
        for source in sorted(source_paths):
            data=source.read_bytes();text=data.decode("utf-8-sig");pins.add(source)
            located=[]
            for r in rows:
                oldpath=path_of(r["source_md"])
                if doc=="TT-13-2025-BCA" and source.name!=oldpath.name:continue
                heading=r.get("outer_heading") or r["exact_source_scope"].splitlines()[0]
                pos=text.find(heading)
                if pos<0 or text.find(heading,pos+1)>=0:
                    raise ValueError("root_heading_not_unique:"+doc+":"+r["outer_article"])
                located.append((pos,str(r["outer_article"])))
            located.sort()
            starts={p:a for p,a in located}
            for lo,hi,quote in exact_partition(text,starts):
                article=starts.get(lo)
                row=dict(instrument_id=doc,source_md=str(source),source_sha256=sha_bytes(data),char_start=lo,char_end=hi,exact_quote=quote,quote_sha256=sha_bytes(quote.encode()),outer_article=article,partition_kind="source_root_scope" if article else "excluded_preamble_or_unheaded_forms",authoring_authorized=False,semantic_effect_completeness_certified=False)
                partitions.append(row)
                if article: current_roots[(doc,article)]=row
    obligations=[]
    for key,expected in REVIEWED.items():
        row=current_roots[key];scope=row["exact_quote"]
        wanted=list(expected)
        items=operative_items(scope,wanted)
        for number,lo,hi in items:
            arts,excluded=expected[number]
            quote=scope[lo:hi];absolute=row["char_start"]+lo
            obligations.append(dict(source_instrument=key[0],source_outer_article=key[1],source_item=str(number),source_md=row["source_md"],source_sha256=row["source_sha256"],char_start=absolute,char_end=row["char_start"]+hi,exact_quote=quote,quote_sha256=sha_bytes(quote.encode()),target_instrument="ND-165-2024" if key[0].startswith("ND") else "TT-79-2024-BCA",conservative_target_articles=arts,excluded_target_identifiers=excluded,review="agent_read_full_source_root_and_explicit_operative_items",review_is_independent_of_prior_root=True,excluded_target_metadata_bound=False if excluded else None,remaining_invariant="exact_target_appendix_or_form_identity_and_exclusion_witness" if excluded else "article_graph_witness_and_source_relative_temporal_context",authoring_authorized=False))
    # Source-bound remaining obligations are retained verbatim. No unknown
    # target is silently reclassified as an excluded or completed effect.
    mixed=read("missing12-mixed-effect-items-v3","effect-items.jsonl")
    typed=read("missing12-tt105-typed-effects-v1","typed-effects.jsonl")
    held=read("missing12-tt105-typed-effects-v1","held-form-scopes.jsonl")
    external=read("missing12-external-relation-scopes-v1","external-relation-scopes.jsonl")
    circular=read("missing12-circular-target-witnesses-v1","source-scope-rebindings.jsonl")
    aliases=read("missing12-relation-completion-v1","carried-semantic-alias-receipts.jsonl")
    residual=[]
    for r in mixed:
        if r.get("unresolved_target_locators"):
            residual.append(dict(kind="mixed_appendix_target_witness_absent",source_scope=r["effect_id"],source_md=r["source_md"],source_sha256=r["source_sha256"],char_start=r["source_char_start"],char_end=r["source_char_end"],exact_quote=r["exact_source_quote"],quote_sha256=r["source_quote_sha256"],target_instrument=r["target_instrument"],target_identifiers=r["unresolved_target_locators"]))
    for r in held:residual.append(dict(kind="tt105_held_form_scope",evidence=r))
    for r in circular:
        for target in r["targets"]:
            if target.get("appendix_form_effects"):
                residual.append(dict(kind="circular_appendix_or_form_effect",source_scope=r["source_scope_id"],source_md=r["source_md"],source_sha256=r["source_sha256"],char_start=r["source_char_start"],char_end=r["source_char_end"],exact_quote=r["exact_source_scope"],quote_sha256=r["source_quote_sha256"],target_instrument=target["target_instrument"],operative_effects=target["operative_effects"],appendix_form_effects=target["appendix_form_effects"],protected=target["target_instrument"]=="TT-73-2024-BCA"))
    for r in external: residual.append(dict(kind="external_target_absent",evidence=r))
    for row in partitions:
        check_span(row["source_md"],row["source_sha256"],row["char_start"],row["char_end"],row["exact_quote"],row["quote_sha256"])
    summary=dict(gate="SOURCE_PARTITIONS_PINNED_EXCLUDED_TARGET_BINDINGS_PENDING",source_partition_spans=len(partitions),source_root_scopes=len(current_roots),complete_explicit_item_roots=[f"{d}::{a}" for d,a in REVIEWED],reviewed_explicit_items=len(obligations),mixed_items_carried=len(mixed),typed_effects_carried=len(typed),residual_obligations=len(residual),carried_aliases=len(aliases),source_span_errors=0,authoring_slots=0,train_admissions=0,existing_pair_gate_changed=False,limitations=["Partition coverage is byte accounting; source-root semantic target closure is not certified for all roots.","TT13 Art12 and TT51 Art1 targets enumerated by actual full-root reading; residual appendix identities need separately pinned target/PDF witnesses.","Original article-only gate remains unchanged; v2 cannot be used as authoring authorization."])
    inputs=[Path(__file__),Path('tools/data/missing12_relation_completion.py').resolve()]+[base/s/"manifest.json" for s in stages]+[base/"missing12-tt105-typed-effects-v1/manifest.json"]+sorted(pins)
    write_stage(base/"missing12-relation-completion-v2",{"source-partitions.jsonl":partitions,"reviewed-operative-item-obligations.jsonl":obligations,"residual-obligations.jsonl":residual,"carried-mixed-effect-items.jsonl":mixed,"carried-typed-effects.jsonl":typed,"carried-semantic-alias-receipts.jsonl":aliases,"summary.json":summary},schema="missing12-relation-completion-v2",inputs=inputs,passed=False)
    print(json.dumps(summary))

if __name__=="__main__":main()
