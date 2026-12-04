"""Read-only final allocation verifier; bind review evidence, not PASS flags/counts."""
from pathlib import Path
import json
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.train432_normalize_metadata import digest

FINAL=ROOT/'reports/train432-pretrain-v3/04-frozen-evaluation-final'


def validate_evidence_receipt(packet,receipt):
    sid=packet['scope_id'];errors=[]
    if receipt.get('scope_id')!=sid or receipt.get('scope_digest')!=packet['scope_digest']:errors.append('scope_review_stale:'+sid)
    if receipt.get('nearest_fact_digests_read')!=[f['fact_digest'] for f in packet['nearest_train_facts']]:errors.append('nearest_fact_receipts_stale:'+sid)
    if receipt.get('consumed_passage_digests_read')!=[p['candidate_sha256'] for p in packet['nearest_consumed_passages']]:errors.append('consumed_exposure_receipts_stale:'+sid)
    return errors


def verify():
    errors=[];v2=ROOT/'reports/train432-pretrain-v2';v3=ROOT/'reports/train432-pretrain-v3'
    for stage in [FINAL,v3/'04-frozen-evaluation-allocation',v3/'evaluation-consumed-exposure',
                  v3/'evaluation-extra2-review-packets',v2/'evaluation-nearest-fact-review',v2/'evaluation-extra-nearest-review',
                  v3/'eval-fee-context-review',v3/'03-reviewed-training-data']:
        if not (stage/'manifest.json').is_file():errors.append('missing_manifest:'+str(stage));continue
        errors+=_verify_stage_manifest(stage)
    if errors:return {'gate':'HOLD_ALLOCATION','errors':errors}
    initial=load_jsonl(v2/'evaluation-nearest-fact-review/review-packets.jsonl')+load_jsonl(v2/'evaluation-extra-nearest-review/review-packets.jsonl')
    consumed={p['scope_id']:p for p in load_jsonl(v3/'evaluation-consumed-exposure/review-packets.jsonl')}
    packets={p['scope_id']:{**p,'nearest_consumed_passages':consumed[p['scope_id']]['nearest_consumed_passages']} for p in initial}
    packets.update({p['scope_id']:p for p in load_jsonl(v3/'evaluation-extra2-review-packets/packets.jsonl')})
    paths=[v3/f'evaluation-alias-review/reviewer-{x}.jsonl' for x in ['a','b','c-consumed','extra2-context-v2']]
    reviews=[r for p in paths for r in load_jsonl(p)]
    if Counter(r['scope_id'] for r in reviews)!=Counter(packets.keys()):errors.append('review_registry_not_one_to_one')
    for r in reviews:
        if r['scope_id'] not in packets:errors.append('unknown_review_scope');continue
        errors+=validate_evidence_receipt(packets[r['scope_id']],r)
    slots=load_jsonl(FINAL/'evaluation-slots.jsonl');byid={s['scope_id']:s for s in slots}
    if len(slots)!=170 or len(byid)!=170:errors.append('expected170unique_slots')
    if Counter(s['split'] for s in slots)!={'validation':70,'test':100}:errors.append('split_counts_changed')
    train=load_jsonl(v3/'03-reviewed-training-data/train.jsonl')
    trainfamilies={c['canonical_family'] for q in train for c in q['candidates']}
    traintexts={ ' '.join(c['passage'].split()) for q in train for c in q['candidates'] }
    for s in slots:
        sid=s['scope_id'];original=packets[sid]['source_scope']
        if s['family'] in trainfamilies:errors.append('direct_training_family:'+sid)
        if ' '.join(s['fact_quote'].split()) in traintexts:errors.append('direct_training_passage:'+sid)
        if 'final_scope_content_digest' in s:
            if s['final_scope_content_digest']!=digest({k:v for k,v in s.items() if k!='final_scope_content_digest'}):errors.append('final_slot_digest:'+sid)
        else:
            allocation_fields={'split','authoring_authorized','scope_content_digest','review_receipt','authorization_scope'}
            if s['scope_content_digest']!=digest({k:v for k,v in s.items() if k not in allocation_fields}):errors.append('base_slot_digest:'+sid)
        if any(s[k]!=original[k] for k in ['source_sha256','char_start','char_end','raw_quote','quote_sha256','family']):errors.append('source_scope_mutated:'+sid)
        rawpath=Path(s['source_md']);rawpath=rawpath if rawpath.is_absolute() else ROOT/'data/laws/unified37/v1'/rawpath
        raw=rawpath.read_bytes();text=raw.decode('utf-8-sig')
        if sha_bytes(raw)!=s['source_sha256'] or text[s['char_start']:s['char_end']]!=s['raw_quote']:errors.append('source_leaf_hash_or_offsets:'+sid)
        for w in s.get('parent_witnesses',[])+s.get('additional_context_witnesses',[])+s.get('supplementary_source_witnesses',[]):
            quote=w.get('raw_quote',w.get('quote',''))
            if text[w['char_start']:w['char_end']]!=quote:errors.append('context_offset:'+sid)
            if w.get('quote_sha256') and sha_bytes(quote.encode('utf8'))!=w['quote_sha256']:errors.append('context_quote_hash:'+sid)
    vals={s['evaluation_component_id'] for s in slots if s['split']=='validation'}
    tests={s['evaluation_component_id'] for s in slots if s['split']=='test'}
    if vals&tests:errors.append('component_split_overlap')
    # Rebind the final provenance derivative to the exact base slot content, not
    # merely an upstream manifest that forgot to list a direct input.
    base={s['scope_id']:s for s in load_jsonl(v3/'04-frozen-evaluation-allocation/evaluation-slots.jsonl')}
    for s in slots:
        b=base.get(s['scope_id'])
        if not b or any(s.get(k)!=b.get(k) for k in ['split','family','raw_quote','evaluation_component_id','scope_content_digest']):errors.append('base_allocation_content_changed:'+s['scope_id'])
    return {'gate':'PASS_BOUND_EVALUATION_ALLOCATION' if not errors else 'HOLD_ALLOCATION',
        'errors':sorted(set(errors)),'slots':len(slots),'reviewed_scopes':len(reviews),
        'training_authorized_by_this_gate':False}


if __name__=='__main__':
    result=verify();print(json.dumps(result,indent=2));raise SystemExit(bool(result['errors']))
