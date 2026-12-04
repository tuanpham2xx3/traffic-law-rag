"""Verify and admit the source-relative R26 extension with independent labels.

This writes a new data revision only. Old evaluation touched by this revision is
observed regression, and model training remains disabled pending new evaluation.
"""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS
from tools.data.all33_wave_authoring_preflight import check_authoring_preflight, _verify_stage_manifest

BASE=ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts'
PROPOSAL=ROOT/'reports/all33-r26-next50-label-proposal-v2'
REVIEWS=ROOT/'reports/all33-r26-independent-review-v2'
PRIOR=ROOT/'reports/train332-freeze-v1'
OUT=ROOT/'reports/train382-r26-source-relative-v1'
TOKENIZER=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'
SOURCE=ROOT/'data/laws/unified37/v1'


def digest(row):
    return sha_bytes(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8'))


def validate_reviews(questions, negatives, question_reviews, negative_reviews):
    errors=[]
    qr={r.get('query_id'):r for r in question_reviews}
    nr={(r.get('query_id'),r.get('candidate_unit_id')):r for r in negative_reviews}
    if len(qr)!=len(question_reviews) or set(qr)!={q['id'] for q in questions}:errors.append('question_review_set_mismatch')
    if len(nr)!=len(negative_reviews) or set(nr)!={(n['query_id'],n['candidate_unit_id']) for n in negatives}:errors.append('negative_review_set_mismatch')
    for q in questions:
        r=qr.get(q['id'],{})
        if r.get('verdict')!='PASS' or not r.get('reason'):errors.append('question_semantic_hold:'+q['id'])
        if r.get('question_sha256')!=digest(q):errors.append('stale_question_review:'+q['id'])
        if not r.get('reviewer_agent') or r.get('reviewer_agent')=='/root':errors.append('question_review_not_independent:'+q['id'])
    for n in negatives:
        r=nr.get((n['query_id'],n['candidate_unit_id']),{})
        if r.get('verdict')!='PASS_ZERO_FACT_NEGATIVE' or r.get('supported_fact_indexes')!=[] or not r.get('reason'):
            errors.append('negative_semantic_hold:'+n['query_id']+':'+n['candidate_unit_id'])
        if r.get('candidate_passage_sha256')!=sha_bytes(n['candidate_passage'].encode('utf-8')):
            errors.append('stale_negative_review:'+n['query_id'])
        if not r.get('reviewer_agent') or r.get('reviewer_agent')=='/root':errors.append('negative_review_not_independent:'+n['query_id'])
    return sorted(set(errors))


def verify():
    errors=[]
    preflight=check_authoring_preflight(reports_root=BASE,requested_count=50)
    if not preflight['passed']:errors.append('authoring_preflight_failed')
    for stage in (PROPOSAL, BASE/'02-answer-units',BASE/'03-components',BASE/'04-split',BASE/'05-allocation'):
        errors.extend(_verify_stage_manifest(stage))
    qs=load_jsonl(PROPOSAL/'questions.jsonl'); ns=load_jsonl(PROPOSAL/'negative-proposals.jsonl')
    if len(qs)!=50 or len({q['id'] for q in qs})!=50 or len({q['unit_id'] for q in qs})!=50:errors.append('expected50_unique_questions_and_units')
    if len(ns)!=100 or Counter(n['query_id'] for n in ns)!=Counter({q['id']:2 for q in qs}):errors.append('expected100_negatives_two_per_query')
    units={u['unit_id']:u for u in load_jsonl(BASE/'02-answer-units/answer-units.jsonl')}
    memberships={m['unit_id']:m['component_id'] for m in load_jsonl(BASE/'03-components/unit-membership.jsonl')}
    components={c['component_id']:c for c in load_jsonl(BASE/'03-components/components.jsonl')}
    splits={s['component_id']:s['split'] for s in load_jsonl(BASE/'04-split/component-split.jsonl')}
    slots={s['slot_id']:s for s in load_jsonl(BASE/'05-allocation/question-slots.jsonl')}
    # Carry forward known semantic relationships even when one endpoint is an
    # excluded or unreviewed unit. Quarantine does not erase shared facts.
    family_owner={f:c['component_id'] for c in components.values() for f in c['families']}
    aliases=load_jsonl(ROOT/'reports/all33-lineage-repaired-split-v2/manual-semantic-alias-receipts.jsonl')
    for a in aliases:
        if family_owner[a['left_family']]!=family_owner[a['right_family']]:errors.append('historical_alias_not_closed:'+a['left_family']+':'+a['right_family'])
    tok=Tokenizer.from_file(str(TOKENIZER));tok.no_truncation();tok.no_padding()
    source_hashes={}

    def bind(uid,passage):
        u=units.get(uid)
        if not u:return ['candidate_unit_missing:'+uid]
        found=[]; cid=memberships.get(uid);c=components.get(cid,{})
        if u['disposition']!='eligible' or not u.get('semantic_reviewed'):found.append('unit_not_reviewed_eligible:'+uid)
        if splits.get(cid)!='train' or c.get('disposition')!='candidate':found.append('candidate_not_frozen_train:'+uid)
        if set(c.get('instruments',[]))&PROTECTED_INSTRUMENTS:found.append('protected_component:'+uid)
        p=SOURCE/u['source_md'];raw=p.read_bytes();text=raw.decode('utf-8-sig')
        source_hashes[str(p)]=sha_bytes(raw)
        if sha_bytes(raw)!=u['source_sha256'] or text[u['char_start']:u['char_end']]!=u['raw_quote']:found.append('source_binding:'+uid)
        expected='\n'.join(dict.fromkeys(x for x in [u['heading_context'],u['inherited_clause_context'],u['quote']] if x))
        if passage!=expected:found.append('candidate_context_changed:'+uid)
        return found

    for q in qs:
        s=slots.get(q['slot_id'],{})
        if s.get('unit_id')!=q['unit_id'] or s.get('source_sha256')!=q['source_sha256']:errors.append('slot_binding:'+q['id'])
        u=units.get(q['unit_id'],{})
        if q.get('canonical_family')!=u.get('family') or q.get('component_id')!=memberships.get(q['unit_id']) or q.get('instrument_id')!=u.get('instrument_id'):
            errors.append('question_metadata_binding:'+q['id'])
        for pdf in u.get('pdf_bindings',[]):
            p=SOURCE/pdf['path'];source_hashes[str(p)]=sha_bytes(p.read_bytes())
            if source_hashes[str(p)]!=pdf['sha256'] or any(page<1 or page>pdf['page_count'] for page in u['physical_pages']):
                errors.append('pdf_binding:'+q['id'])
        errors.extend(bind(q['unit_id'],q['positive_passage']))
        if len(tok.encode(q['query'],q['positive_passage']).ids)>384:errors.append('positive_overflow:'+q['id'])
    byq={q['id']:q for q in qs}
    for n in ns:
        errors.extend(bind(n['candidate_unit_id'],n['candidate_passage']))
        u=units.get(n['candidate_unit_id'],{})
        if n.get('candidate_family')!=u.get('family') or n.get('candidate_component_id')!=memberships.get(n['candidate_unit_id']) or n.get('candidate_source_sha256')!=u.get('source_sha256'):
            errors.append('negative_metadata_binding:'+n['query_id'])
        if len(tok.encode(byq[n['query_id']]['query'],n['candidate_passage']).ids)>384:errors.append('negative_overflow:'+n['query_id'])
        if n['candidate_component_id']==byq[n['query_id']]['component_id']:errors.append('negative_same_component:'+n['query_id'])
    for name in ('question-reviews.jsonl','negative-reviews.jsonl'):
        if not (REVIEWS/name).is_file():errors.append('independent_review_missing:'+name)
    if not any(e.startswith('independent_review_missing:') for e in errors):
        errors.extend(validate_reviews(qs,ns,load_jsonl(REVIEWS/'question-reviews.jsonl'),load_jsonl(REVIEWS/'negative-reviews.jsonl')))
    return qs,ns,sorted(set(errors)),source_hashes


def main():
    qs,ns,errors,source_hashes=verify()
    if errors:
        print(json.dumps({'gate':'HOLD_NOT_TRAIN_READY','errors':errors,'train_admissions':0},ensure_ascii=False,indent=2))
        raise SystemExit(2)
    existing=load_jsonl(PRIOR/'train.jsonl');oldpairs=load_jsonl(PRIOR/'training-pairs.jsonl')
    if len(existing)!=332 or len(oldpairs)!=1041:raise ValueError('prior332_changed')
    if {q['id'] for q in qs}&{q['id'] for q in existing}:raise ValueError('query_id_overlap')
    new=[];pairs=[]
    for q in qs:
        candidates=[{'chunk_id':'r26-source::'+q['unit_id'],'passage':q['positive_passage'],'label':'positive',
                     'source_sha256':q['source_sha256'],'canonical_family':q['canonical_family'],'current_split':'train'}]
        for n in ns:
            if n['query_id']==q['id']:
                candidates.append({'chunk_id':'r26-source::'+n['candidate_unit_id'],'passage':n['candidate_passage'],
                                   'label':'negative','source_sha256':n['candidate_source_sha256'],
                                   'canonical_family':n['candidate_family'],'current_split':'train','mining_kind':'reviewed_cross_topic_easy_negative'})
        new.append({**q,'candidates':candidates,'split':'train','train_admitted':True,'admission_revision':OUT.name})
        pairs.extend({'query_id':q['id'],'query':q['query'],'passage':c['passage'],'label':1.0 if c['label']=='positive' else 0.0} for c in candidates)
    summary={'gate':'PASS_SOURCE_RELATIVE_TRAIN_DATA_ADMISSION','new_queries':50,'new_positive_pairs':50,'new_negative_pairs':100,
             'combined_queries':382,'combined_pairs':1191,'prior_queries_preserved':332,'prior_pairs_preserved':1041,
             'new_source_instruments':len({q['instrument_id'] for q in qs}),'provider_calls':0,
             'model_training_authorized':False,'model_trained':False,'production_promoted':False,
             'evaluation_policy':'New evaluation required before training experiment; historical Gold touched by this revision is exposed regression.',
             'limitations':['Source-relative data revision, not current-law certification.','Negatives are independently reviewed easy cross-topic pairs, not production hard negatives.']}
    write_stage(OUT,{'new-train.jsonl':new,'train.jsonl':existing+new,'training-pairs.jsonl':oldpairs+pairs,
                    'new-training-pairs.jsonl':pairs,'summary.json':summary,'source-hashes.json':source_hashes,
                    'question-independent-reviews.jsonl':load_jsonl(REVIEWS/'question-reviews.jsonl'),
                    'negative-independent-reviews.jsonl':load_jsonl(REVIEWS/'negative-reviews.jsonl')},
                schema='train382-r26-source-relative-admission-v1',
                inputs=[PRIOR/'train.jsonl',PRIOR/'training-pairs.jsonl',PROPOSAL/'manifest.json',
                        REVIEWS/'question-reviews.jsonl',REVIEWS/'negative-reviews.jsonl',BASE/'05-allocation/manifest.json',TOKENIZER,Path(__file__),
                        *[Path(path) for path in sorted(source_hashes)]],passed=True)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
