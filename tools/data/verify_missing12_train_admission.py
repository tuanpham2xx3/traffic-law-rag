"""Read-only source-relative next50 admission gate; never repairs its inputs."""
import json
from pathlib import Path
from collections import Counter
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest,check_authoring_preflight
from tools.data.admit_all33_r26_next50 import digest,validate_reviews

BASE=ROOT/'reports/missing12-bounded-train-v1'
PROPOSAL=ROOT/'reports/missing12-next50-label-proposal-v2'
REVIEW=ROOT/'reports/missing12-next50-independent-review-v2'
PRIOR=ROOT/'reports/train382-r26-source-relative-v1'
TOKENIZER=ROOT/'reports/train332-colab-v2/tokenizer/tokenizer.json'


def verify():
    errors=[];hashes={}
    pf=check_authoring_preflight(reports_root=BASE,requested_count=50)
    if not pf['passed']:errors.append('authoring_preflight_failed')
    stages=[BASE/s for s in ('02-answer-units','03-components','04-split','05-allocation')]
    stages += [PROPOSAL,REVIEW,PRIOR,ROOT/'reports/missing12-scoped-partition-proof-v1',ROOT/'reports/missing12-scoped-partition-proof-review-v1']
    for stage in stages:
        if not (stage/'manifest.json').is_file():errors.append('manifest_missing:'+str(stage));continue
        errors+=_verify_stage_manifest(stage)
    if errors:return dict(errors=sorted(set(errors)),questions=[],negatives=[],source_hashes={})
    qs=load_jsonl(PROPOSAL/'questions.jsonl');ns=load_jsonl(PROPOSAL/'negative-proposals.jsonl')
    prior=load_jsonl(PRIOR/'train.jsonl');pairs=load_jsonl(PRIOR/'training-pairs.jsonl')
    if len(prior)!=382 or len(pairs)!=1191:errors.append('prior382_revision_changed')
    if len(qs)!=50 or len({q['id'] for q in qs})!=50 or len({q['unit_id'] for q in qs})!=50:errors.append('expected50_unique_questions_units')
    if {q['id'] for q in qs}&{q['id'] for q in prior}:errors.append('prior_query_id_overlap')
    if len(ns)!=100 or Counter(n['query_id'] for n in ns)!=Counter({q['id']:2 for q in qs}):errors.append('expected100_negatives_two_per_query')
    uses=Counter(n['candidate_unit_id'] for n in ns)
    if len(uses)!=50 or set(uses.values())!={2}:errors.append('negative_source_diversity_changed')
    units={u['unit_id']:u for u in load_jsonl(BASE/'02-answer-units/answer-units.jsonl')}
    members={r['unit_id']:r['component_id'] for r in load_jsonl(BASE/'03-components/unit-membership.jsonl')}
    components={r['component_id']:r for r in load_jsonl(BASE/'03-components/components.jsonl')}
    split={r['component_id']:r['split'] for r in load_jsonl(BASE/'04-split/component-split.jsonl')}
    slots={r['slot_id']:r for r in load_jsonl(BASE/'05-allocation/question-slots.jsonl')}
    owner={f:c['component_id'] for c in components.values() for f in c['families']}
    aliases=load_jsonl(ROOT/'reports/all33-lineage-repaired-split-v2/manual-semantic-alias-receipts.jsonl')
    for a in aliases:
        if owner[a['left_family']]!=owner[a['right_family']]:errors.append('known_alias_not_closed')
        for side in ('left','right'):
            if units[a[side+'_unit_id']]['quote_sha256']!=a[side+'_quote_sha256']:errors.append('known_alias_source_changed')
    proof=json.loads((ROOT/'reports/missing12-scoped-partition-proof-review-v1/summary.json').read_text(encoding='utf-8'))
    if proof.get('gate')!='PASS_FINITE_SELECTED_SCOPE_RESIDUAL_DISPOSITION' or proof.get('errors'):errors.append('scoped_proof_review_not_passed')
    disjoint={r['unit_id']:r for r in load_jsonl(ROOT/'reports/missing12-scoped-partition-proof-v1/fact-disjointness.jsonl')}
    tok=Tokenizer.from_file(str(TOKENIZER));tok.no_truncation();tok.no_padding()
    def bind(uid,passage):
        u=units.get(uid)
        if not u:errors.append('unit_missing:'+uid);return
        cid=members[uid];c=components[cid]
        if u['disposition']!='eligible' or not u.get('semantic_reviewed') or split[cid]!='train' or c['disposition']!='candidate':
            errors.append('unit_not_reviewed_frozen_train:'+uid)
        if set(c['instruments'])&PROTECTED_INSTRUMENTS:errors.append('protected_component:'+uid)
        if disjoint.get(uid,{}).get('status')!='PASS_BOUNDED_RESIDUAL_DISJOINTNESS':errors.append('unit_not_scoped_disjoint:'+uid)
        p=Path(u['source_md'])
        if not p.is_absolute():p=ROOT/'data/laws/unified37/v1'/p
        raw=p.read_bytes();hashes[str(p)]=sha_bytes(raw)
        if hashes[str(p)]!=u['source_sha256'] or raw.decode('utf-8-sig')[u['char_start']:u['char_end']]!=u['raw_quote']:
            errors.append('source_binding_changed:'+uid)
        expected='\n'.join(dict.fromkeys(x for x in (u['heading_context'],u['inherited_clause_context'],u['quote']) if x))
        if passage!=expected:errors.append('source_context_changed:'+uid)
    byq={q['id']:q for q in qs}
    for q in qs:
        u=units[q['unit_id']];s=slots.get(q['slot_id'],{})
        if s.get('unit_id')!=q['unit_id'] or s.get('source_sha256')!=q['source_sha256'] or s.get('component_id')!=q['component_id']:
            errors.append('slot_source_component_binding:'+q['id'])
        if q['component_id']!=members[q['unit_id']] or q['canonical_family']!=u['family'] or q['source_quote_sha256']!=u['quote_sha256']:
            errors.append('question_source_metadata:'+q['id'])
        if not q.get('source_relative_only') or q.get('current_law_certified') is not False:errors.append('unsupported_current_law_claim:'+q['id'])
        bind(q['unit_id'],q['positive_passage'])
        if len(tok.encode(q['query'],q['positive_passage']).ids)>384:errors.append('positive_pair384:'+q['id'])
        for pdf in u['pdf_bindings']:
            p=ROOT/'data/laws/unified37/v1'/pdf['path'];hashes[str(p)]=sha_bytes(p.read_bytes())
            if hashes[str(p)]!=pdf['sha256'] or any(n<1 or n>pdf['page_count'] for n in u['physical_pages']):errors.append('pdf_source_or_page:'+q['id'])
    for n in ns:
        q=byq[n['query_id']];u=units[n['candidate_unit_id']]
        bind(n['candidate_unit_id'],n['candidate_passage'])
        if members[n['candidate_unit_id']]!=n['candidate_component_id'] or u['family']!=n['candidate_family'] or u['source_sha256']!=n['candidate_source_sha256']:
            errors.append('negative_source_metadata:'+q['id'])
        if n['candidate_component_id']==q['component_id']:errors.append('negative_same_component:'+q['id'])
        if len(tok.encode(q['query'],n['candidate_passage']).ids)>384:errors.append('negative_pair384:'+q['id'])
    qr=load_jsonl(REVIEW/'question-reviews.jsonl');nr=load_jsonl(REVIEW/'negative-reviews.jsonl')
    errors+=validate_reviews(qs,ns,qr,nr)
    for r in nr:
        if r.get('question_sha256')!=digest(byq[r['query_id']]):errors.append('stale_negative_question_review:'+r['query_id'])
    olddocs={q.get('instrument_id') or q['canonical_family'].split('::')[0] for q in prior}
    newdocs={q['instrument_id'] for q in qs}
    if olddocs&newdocs or len(newdocs)!=10:errors.append('new_batch_not10_previously_missing_instruments')
    return dict(errors=sorted(set(errors)),questions=qs,negatives=ns,source_hashes=hashes)


def main():
    r=verify()
    print(json.dumps(dict(gate='PASS_SOURCE_RELATIVE_TRAIN_DATA_ADMISSION' if not r['errors'] else 'HOLD_NOT_TRAIN_READY',
        errors=r['errors'],new_questions=len(r['questions']),new_negatives=len(r['negatives']),
        model_training_authorized=False),ensure_ascii=True,indent=2))
    raise SystemExit(bool(r['errors']))


if __name__=='__main__':main()
