"""Reseal four re-read labels and losslessly carry prior cosmetic-only reviews."""
from pathlib import Path
import json
import re
from collections import Counter
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.admit_all33_r26_next50 import digest,validate_reviews
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

CHANGED={'missing12-next50-'+n for n in ('006','015','026','036')}
REASONS={
'006':'Fresh reread: query now only asks project preparation, exactly matching Article23(1c) parent and supported road-sign/lighting planning content; unsupported design alternative removed.',
'015':'Fresh reread: query expressly excludes liquid tankers and asks individual versus organization loading-overload fines above10 through50percent. Article26(1a) and fine parent support individual500000-1000000 and organization1000000-2000000 amounts; answer retains tanker exclusion.',
'026':'Fresh reread: restored commercial-import/no-electronic-customs-data case now matches frozen atomic026 and Article11(1b). Required origin document is commercial-import origin declaration, not diplomatic temporary-import permit.',
'036':'Fresh reread: answer now only states2027-07-01, fully supported by TT105 Article6(6) for target Article6 clauses1,2,3 amended at Article1; unsupported general2026 comparison removed.'
}
NEGATIVE_REASONS={
'006':'Fresh query-negative reread: candidate is inspection wrong-certificate reissue timing/return or nationwide inspection-registry location; neither supplies project-stage road-sign/lighting planning obligation.',
'015':'Fresh query-negative reread: candidate concerns electronic identity/application comparison or translator hiring in knowledge checks; neither supports any loading actor/overload threshold/individual or organization fine.',
'026':'Fresh query-negative reread: candidate concerns secure storage fallback without WAN or licence categories of checking staff; neither supplies commercial-import vehicle origin document under missing electronic-customs-data condition.',
'036':'Fresh query-negative reread: candidate concerns infrastructure project signs/lighting or road-safety-appraisal dossier; neither states TT105 commencement or2027-07-01 for deferred target clauses.'
}

def nonspace(text):return re.sub(r'\s','',text)

def cosmetic(old,new):
    # Source identity, source quotes, passages, locators and all other metadata
    # must be identical. Only human text whitespace and token counts may differ.
    assert old.keys()==new.keys()
    for key in old:
        if key in ('query','expected_answer'):
            assert nonspace(old[key])==nonspace(new[key])
        elif key=='required_facts':
            assert len(old[key])==len(new[key])
            for a,b in zip(old[key],new[key]):
                assert a.keys()==b.keys()
                for k in a:
                    assert nonspace(a[k])==nonspace(b[k]) if k=='fact' else a[k]==b[k]
        elif key!='positive_pair_tokens':assert old[key]==new[key],key

def main():
    base=ROOT/'reports';oldstage=base/'missing12-next50-label-proposal-v1';stage=base/'missing12-next50-label-proposal-v2';prior=base/'missing12-next50-independent-review-v1'
    for s in (oldstage,stage,prior):
        if errors:=_verify_stage_manifest(s):raise ValueError(errors)
    oldqs={q['id']:q for q in load_jsonl(oldstage/'questions.jsonl')};qs=load_jsonl(stage/'questions.jsonl')
    oldns={(n['query_id'],n['candidate_unit_id']):n for n in load_jsonl(oldstage/'negative-proposals.jsonl')};ns=load_jsonl(stage/'negative-proposals.jsonl')
    oldqr={r['query_id']:r for r in load_jsonl(prior/'question-reviews.jsonl')}
    oldnr={(r['query_id'],r['candidate_unit_id']):r for r in load_jsonl(prior/'negative-reviews.jsonl')}
    qr=[];nr=[];carry=[]
    for q in qs:
        original=oldqs[q['id']];previous=oldqr[q['id']]
        assert previous['question_sha256']==digest(original)
        assert q['positive_passage']==original['positive_passage']
        if q['id'] in CHANGED:
            reason=REASONS[q['id'][-3:]];mode='FRESH_FOUR_CHANGED_QA_REREAD'
            for k in original:
                if k not in ('query','expected_answer','required_facts','positive_pair_tokens'):assert original[k]==q[k]
        else:
            assert previous['verdict']=='PASS'
            cosmetic(original,q)
            reason=previous['reason']+' Carry from actualv1 reading after proving all nonwhitespace QA/required-fact characters and exact source/passages unchanged.';mode='PROVEN_WHITESPACE_ONLY_REVIEW_CARRY'
        qr.append(dict(query_id=q['id'],verdict='PASS',reason=reason,question_sha256=digest(q),reviewer_agent='/root/missing12_relation_closure',review_mode=mode,prior_question_sha256=digest(original)))
        carry.append(dict(query_id=q['id'],mode=mode,old_question_sha256=digest(original),new_question_sha256=digest(q)))
    byid={q['id']:q for q in qs}
    for n in ns:
        key=(n['query_id'],n['candidate_unit_id']);original=oldns[key];previous=oldnr[key];q=byid[n['query_id']]
        for k in original:
            if k!='pair_tokens':assert original[k]==n[k]
        assert previous['candidate_passage_sha256']==sha_bytes(n['candidate_passage'].encode())
        assert previous['question_sha256']==digest(oldqs[n['query_id']])
        if n['query_id'] in CHANGED:
            reason=NEGATIVE_REASONS[n['query_id'][-3:]];mode='FRESH_EIGHT_CHANGED_QUERY_NEGATIVE_REREAD'
        else:
            assert previous['verdict']=='PASS_ZERO_FACT_NEGATIVE' and previous['supported_fact_indexes']==[]
            cosmetic(oldqs[n['query_id']],q)
            reason=previous['reason']+' Carry after proving nonwhitespace query/required-fact equality and exact candidate passage identity.';mode='PROVEN_WHITESPACE_ONLY_PAIR_REVIEW_CARRY'
        nr.append(dict(query_id=n['query_id'],candidate_unit_id=n['candidate_unit_id'],verdict='PASS_ZERO_FACT_NEGATIVE',supported_fact_indexes=[],reason=reason,candidate_passage_sha256=sha_bytes(n['candidate_passage'].encode()),question_sha256=digest(q),reviewer_agent='/root/missing12_relation_closure',review_mode=mode))
    assert len(qr)==50 and len(nr)==100 and validate_reviews(qs,ns,qr,nr)==[]
    assert Counter(r['review_mode'] for r in qr)=={'FRESH_FOUR_CHANGED_QA_REREAD':4,'PROVEN_WHITESPACE_ONLY_REVIEW_CARRY':46}
    summary=dict(gate='PASS_INDEPENDENT_QUESTION_AND_ZERO_FACT_NEGATIVE_REVIEW',question_reviews=50,question_pass=50,question_hold=[],negative_reviews=100,zero_fact_negatives=100,question_fresh_reread=4,question_lossless_cosmetic_carry=46,negative_fresh_reread=8,negative_lossless_cosmetic_carry=92,validator_errors=[],train_admissions=0,model_training_authorized=False,limits=['Label review only; source/split/alias/token/admission verifiers remain required.','Negatives are easy cross-topic, not production hard negatives.'])
    write_stage(base/'missing12-next50-independent-review-v2',{'question-reviews.jsonl':qr,'negative-reviews.jsonl':nr,'review-carry-proofs.jsonl':carry,'summary.json':summary},schema='missing12-next50-independent-label-review-v2',inputs=[s/'manifest.json' for s in (oldstage,stage,prior)]+[Path(__file__)],passed=True)
    print(json.dumps(summary))

if __name__=='__main__':main()
