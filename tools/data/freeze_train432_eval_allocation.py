"""Freeze only source-bound, independently reviewed evaluation scopes before authoring."""
from pathlib import Path
import json
from collections import defaultdict,Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.train432_normalize_metadata import digest
from tools.data.train432_eval_split_final import Groups,close_train_exposure,pack_groups

OUT=ROOT/'reports/train432-pretrain-v3/04-frozen-evaluation-allocation'
CO_SPLIT=[
 ['ND-166-2024::dieu_12','ND-166-2024::dieu_13'],
 ['TT-73-2024-BCA::dieu_3','TT-73-2024-BCA::dieu_8','TT-73-2024-BCA::dieu_14'],
 ['TT-73-2024-BCA::dieu_9','TT-73-2024-BCA::dieu_11','TT-73-2024-BCA::dieu_20','TT-73-2024-BCA::dieu_21','TT-73-2024-BCA::dieu_31'],
 ['ND-158-2024::dieu_'+n for n in ['31','33','38','48','52','58']],
 ['TT-12-2025-BCA::dieu_12','TT-12-2025-BCA::dieu_19','TT-12-2025-BCA::dieu_20'],
 ['TT-12-2025-BCA::dieu_26','TT-12-2025-BCA::phu_luc_XV'],
 ['TT-155-2025-BTC::dieu_4','TT-155-2025-BTC::dieu_5','TT-155-2025-BTC::phu_luc_unnumbered']]


def round_robin(rows,n):
    buckets=defaultdict(list)
    for r in sorted(rows,key=lambda s:(s['family'],s['scope_id'])):buckets[r['instrument_id']].append(r)
    result=[]
    while len(result)<n:
        progress=False
        for key in sorted(buckets):
            if buckets[key] and len(result)<n:result.append(buckets[key].pop(0));progress=True
        if not progress:break
    return result


def build():
    src=ROOT/'reports/train432-pretrain-v2/evaluation-scope-audit'
    paths=[src/'reviewed-source-scopes.jsonl',src/'extra-scopes-v2.jsonl',
        ROOT/'reports/train432-pretrain-v3/evaluation-extra2-scopes/scopes.jsonl']
    scopes=[s for p in paths for s in load_jsonl(p)];byid={s['scope_id']:s for s in scopes}
    reviewroot=ROOT/'reports/train432-pretrain-v3/evaluation-alias-review'
    reviewpaths=[reviewroot/f'reviewer-{x}.jsonl' for x in ['a','b','c-consumed','extra2-context']]
    reviews=[r for p in reviewpaths for r in load_jsonl(p)];reviewby={r['scope_id']:r for r in reviews}
    if len(reviewby)!=len(scopes) or len(reviews)!=len(scopes):raise ValueError('one_actual_review_per_scope_required')
    for r in reviews:
        if r['scope_digest']!=digest(byid[r['scope_id']]):raise ValueError('stale_scope_review:'+r['scope_id'])
        if len(r.get('nearest_fact_digests_read',[]))!=5 or len(r.get('consumed_passage_digests_read',[]))!=3:
            raise ValueError('incomplete_exposure_reading:'+r['scope_id'])
    proposalpath=ROOT/'reports/train432-pretrain-v3/eval-source-context-repairs/context-proposals.jsonl'
    approvals=ROOT/'reports/train432-pretrain-v3/eval-fee-context-review/reviews.jsonl'
    props={r['scope_id']:r for r in load_jsonl(proposalpath)}
    for receipt in load_jsonl(approvals):
        sid=receipt['scope_id'];prop=props[sid]
        if receipt['proposal_digest']!=digest(prop) or prop['original_scope_digest']!=digest(byid[sid]):raise ValueError('context_repair_binding')
        if reviewby[sid]['decision']!='HOLD_SOURCE_SCOPE' or receipt['decision']!='PASS_CONTEXT_REPAIR_ONLY':raise ValueError('context_cannot_clear_train_overlap')
        byid[sid]['additional_context_witnesses']=prop['source_witnesses_to_add']
        reviewby[sid]={**reviewby[sid],'decision':'CLEAR_FINITE_REVIEW','source_context_repair_receipt':receipt}
    additional=list(CO_SPLIT)
    for r in reviews:
        family=byid[r['scope_id']]['family']
        others=r.get('required_same_split_families',[])
        if others:additional.append([family,*others])
    # Propagate aliases to consumed TRAIN families even when no evaluation prospect
    # happens to represent that family. Missing prospect rows are never a clearance.
    trainpath=ROOT/'reports/train432-pretrain-v2/content-corrected432/questions.jsonl'
    training=load_jsonl(trainpath);trainfamilies=set()
    for q in training:
        trainfamilies.add(q['canonical_family'])
        for c in q['candidates']:trainfamilies.add(c.get('canonical_family') or c.get('candidate_family') or q['canonical_family'])
    baselinepath=ROOT/'reports/all33-baseline-lineage-v1/audit-v2/baseline-train-chunks.jsonl'
    trainfamilies.update(r['family'] for r in load_jsonl(baselinepath))
    componentspath=ROOT/'reports/missing12-bounded-train-v1/03-components/components.jsonl'
    owner={f:r['component_id'] for r in load_jsonl(componentspath) for f in r['families']}
    pseudo=[{'scope_id':'TRAIN::'+f,'family':f,'component_id':owner.get(f,'TRAIN-COMP::'+f)} for f in sorted(trainfamilies)]
    trainreviews=[{'scope_id':s['scope_id'],'decision':'HOLD_TRAIN_OVERLAP'} for s in pseudo]
    allallowed,allheld=close_train_exposure(scopes+pseudo,list(reviewby.values())+trainreviews,additional)
    allowed=[s for s in allallowed if not s['scope_id'].startswith('TRAIN::')]
    held={sid:why for sid,why in allheld.items() if not sid.startswith('TRAIN::')}
    groups=Groups()
    for s in scopes:groups.union(s['family'],s['component_id'])
    for linked in additional:
        for family in linked[1:]:groups.union(linked[0],family)
    # Verify raw offsets/hash for every retained leaf and context; no source rewriting.
    rawcache={}
    for s in allowed:
        p=Path(s['source_md']);p=p if p.is_absolute() else ROOT/'data/laws/unified37/v1'/p
        raw=rawcache.setdefault(str(p),p.read_bytes());text=raw.decode('utf-8-sig')
        if sha_bytes(raw)!=s['source_sha256'] or text[s['char_start']:s['char_end']]!=s['raw_quote']:raise ValueError('source_leaf_changed:'+s['scope_id'])
        for w in s.get('parent_witnesses',[])+s.get('additional_context_witnesses',[]):
            if text[w['char_start']:w['char_end']]!=w['raw_quote']:raise ValueError('source_parent_changed:'+s['scope_id'])
        s['evaluation_component_id']='eval-component::'+digest(groups.find(s['family']))[:24]
    buckets=defaultdict(list)
    for s in allowed:buckets[s['evaluation_component_id']].append(s)
    assignment=pack_groups(buckets,70,100)
    if assignment is None:raise ValueError('insufficient_independent_whole_component_capacity:'+str(len(allowed)))
    selected=[]
    for split,count in [('validation',70),('test',100)]:
        pool=[s for s in allowed if assignment[s['evaluation_component_id']]==split]
        picks=round_robin(pool,count)
        if len(picks)!=count:raise ValueError('allocation_count')
        for s in picks:selected.append({**s,'split':split,'authoring_authorized':True,
            'scope_content_digest':digest(s),'review_receipt':reviewby[s['scope_id']],
            'authorization_scope':'New source-relative evaluation only; not TRAIN and not current-law certification.'})
    if {s['evaluation_component_id'] for s in selected if s['split']=='validation'}&{s['evaluation_component_id'] for s in selected if s['split']=='test'}:raise ValueError('eval_component_overlap')
    summary={'gate':'PASS_FROZEN_EVALUATION_SCOPE_ALLOCATION','reviewed_source_scopes':len(scopes),
        'retained_after_alias_component_closure':len(allowed),'held_scopes':len(held),
        'validation_slots':70,'test_slots':100,'questions_authored':0,
        'counts_by_source_and_split':dict(Counter(s['split']+'::'+s['instrument_id'] for s in selected)),
        'new_split_frozen':True,'model_training_authorized':False,
        'limits':'Finite source-relative scope and bounded semantic exposure review; not exhaustive legal-current certification.'}
    return selected,held,summary,paths+reviewpaths+[proposalpath,approvals,trainpath,baselinepath,componentspath,Path(__file__)],additional


def main():
    slots,held,summary,inputs,edges=build()
    write_stage(OUT,{'evaluation-slots.jsonl':slots,'held-scopes.json':held,
        'co-split-family-groups.json':edges,'summary.json':summary},
        schema='train432-frozen-eval-scope-allocation-v1',inputs=inputs,passed=True)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
