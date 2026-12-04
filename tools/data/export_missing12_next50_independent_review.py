"""Seal actual agent reading of 50 QA/positives and 100 negative pairings."""
from pathlib import Path
import json
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.admit_all33_r26_next50 import digest,validate_reviews
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest

REASONS = [
"Article14(1a) parent and text support infrastructure construction project/design/construction procedures in road protection area.",
"Article15(1a) includes urban projects with road and shared technical infrastructure in combined investment.",
"Article16(1b) expressly excepts infrastructure with no remaining installation capacity; polarity preserved.",
"Article19(1) lists road law, fire prevention, construction maintenance, other relevant law and this decree.",
"Article22(1b) contains all five requested airport/port/rail heads; query excludes previously trained urban/bus connectivity.",
"HOLD: query adds design-stage alternative while positive paragraph Article23(1c) only binds project preparation/appraisal/approval. Restrict query to supplied stage.",
"Article33(1) explicitly gives construction project/design dossiers for specified road-safety appraisal.",
"Article13(1) names automobile actor, windshield-design condition and 200000-400000 fine; edition retained.",
"Article14(2a) and fine parent support motorcycle missing registration without valid certified-copy/credit-receipt substitute and fine2-3million.",
"Article19(1) names special-use-machine driver without compulsory civil-liability insurance certificate and fine400000-600000.",
"Article17(2a) and parent support automobile loose soil/waste uncovered or spilling and driver fine2-4million.",
"Article18(1) warning applies to age at least14 below16 operating motorcycle; asked subset explicit.",
"Article20(1) passenger automobile driver failing standing/lying/sitting guidance attracts fine100000-200000.",
"Article21(2a) and parent bind non-liquid-tanker overload above10 through30 percent to driver fine800000-1000000.",
"Article26(1a) binds loading actor overload above10 through50 percent to individual500000-1000000 and organization1000000-2000000 fines; answer excludes liquid-tanker threshold.",
"TT47 Article3(2) first-inspection exemption removes vehicle presentation while registry prepares certificate/sticker file.",
"TT47 Article4(1) supports nationwide registry choice; query does not assert unconditional outside-premises inspection.",
"TT47 Article6(1) gives one dossier and direct or named online submission channel.",
"TT47 Article13(1) covers incorrect information/damage/loss reissuance and expressly waives vehicle reinspection.",
"TT47 Article15(1) supports same-day reissue upon dossier receipt and collection of erroneous certificate/sticker.",
"TT79 Article3(1) gives lawful origin and technical/environmental registration standards.",
"TT79 Article5(1) assigns extra-hours/holiday registration decision and public notice to provincial police director when necessary.",
"TT79 Article6(1) heading binds owner to truthful declarations and legality responsibility.",
"TT79 Article7(1a) gives new/ownership-change/replacement registration certificate deadline two working days after complete valid dossier.",
"TT79 Article9(1) no-digital-signature branch requires print/sign/fullname; individual query excludes organization-stamp condition.",
"HOLD: source supports diplomatic temporary-import permit, but question changes frozen atomic026 commercial-import-origin fact. Restore approved commercial focus or review an authorized claim/novelty derivative.",
"TT79 Article13(2) supports tax-authority notice carrying fee-exemption information where electronic data unavailable.",
"TT65 Article5(1a) places Ministry WAN endpoint server at Traffic Police Department.",
"TT65 Article5(1b) supports whole-room camera coverage, storage, security and preventing unauthorized outside access.",
"TT65 Article5(1c) gives secure storage-device fallback when check-location computer lacks WAN.",
"TT65 Article5(2) conjunctively requires motorcycleA and automobile licences; question asks only licence categories.",
"Original-edition TT65 Article7(4a) gives minimum two-working-day advance notice after complete valid dossier.",
"TT105 Article2 quoted target Article7(5) supports electronic identity/app extraction and comparison against application.",
"TT105 Article2 quoted Article7(7) permits authority or applicant to hire translator for foreign applicant unable to read/write Vietnamese.",
"TT105 Article2 quoted Article7(8) gives separate oral question-answer and paper multiple-choice for ethnic-minority A1 holder with all points deducted and unable to read/write Vietnamese.",
"HOLD: positive Article6(6) supports2027-07-01 but required answer additionally asserts general2026-07-01 commencement absent from this positive. Remove comparison or separately bind commencement evidence.",
"Historical TT13 Article12(1) quoted Article3(8) gives residence/head-office traffic police or police managing won plate; explicit version separates TT51 broader rule.",
"Historical TT13 Article12(2) quoted Article3(9) gives assigned police station for county without commune unit.",
"TT13 Article12(4) quoted Article4(4a) permits previously delegated commune vehicle registration for local domestic owners subject to target clauses1,2 exceptions.",
"TT13 Article12(5) quoted Article4(5a) names adjacent already-delegated commune as cluster registration support when capacity exceeded.",
"TT51 Article1(1a) quoted Article3(8) broadens residence branch to registration bodies within province/city plus police managing won plate.",
"TT51 Article1(1b) quoted Article3(9) permits domestic owners to select traffic police or commune/ward/special-zone police in province/city under Article4(4).",
"TT51 Article1(2b) quoted Article4(4) excludes confiscated-origin vehicles from commune jurisdiction; polarity correct.",
"ND238 Article2 inserted Article6(1a) warns automobile driver with child simultaneously under10 and under1.35m without restraint; query excludes passenger transport business exception.",
"ND238 Article7 target Article20(5dd) lists paper-contract vehicle picking up/carrying persons absent signed passenger list.",
"ND238 Article7 target Article20(5g) lists workers picked up/dropped at wrong contractual place; answer retains clause8 exception and avoids fixed-premises branch as asked answer.",
"ND238 Article7 target Article20(5l) lists driver-image data falsification for passenger-business/internal transport vehicles as alternative to missing/nonfunctional device.",
"ND241 Article21 inserted Article52a(2) gives one-time state-budget concession-value payment when existing investor/operator expands rest stop.",
"ND241 Article21 inserted Article52a(3) ties expansion operating term to PPP highway contract term in clause3 negotiation branch; answer limits to that case.",
"ND241 Article21 inserted Article52a(4) applies land-use-project investor-selection law after failed clause2/3 negotiations."
]

SUBJECTS = [
"infrastructure construction procedures","combined urban infrastructure investment","exhausted shared-infrastructure installation capacity","shared-infrastructure governing law","airport/port/rail connectivity","project road-sign/lighting planning","road-safety-appraisal dossier","windshield fine","missing motorcycle registration fine","special-machine insurance fine","spilling loose-cargo driver fine","under16 motorcycle warning","passenger-position guidance fine","non-tanker driver overload fine","loader individual/entity overload fines","first-inspection exemption without presentation","nationwide registry choice","first-inspection submission channels","reissue without reinspection","same-day wrong-certificate reissue and return","lawful-origin registration conditions","extra-hours registration decision","owner legality responsibility","registration two-day deadline","portal print/signature","diplomatic temporary-import origin permit","tax exemption notice","WAN server endpoint","camera security","secure storage fallback","staff licence categories","two-day check notice","electronic identity comparison","foreign applicant translator hiring","ethnic-minority A1 check method","deferred2027 commencement","TT13 won-plate office choice","TT13 assigned police station","TT13 delegated commune jurisdiction","TT13 adjacent commune support","TT51 won-plate office choice","TT51 domestic office choice","commune confiscated-vehicle exclusion","child-restraint warning","contract passenger-list violation","contract worker location violation","driver-image falsification","rest-stop concession payment","PPP operating-term alignment","failed-negotiation investor selection"
]

def main():
    stage=ROOT/'reports/missing12-next50-label-proposal-v1'
    if errors:=_verify_stage_manifest(stage):raise ValueError(errors)
    qs=load_jsonl(stage/'questions.jsonl');ns=load_jsonl(stage/'negative-proposals.jsonl')
    assert len(qs)==len(REASONS)==len(SUBJECTS)==50 and len(ns)==100
    byid={q['id']:q for q in qs};bytext={q['positive_passage']:i for i,q in enumerate(qs)}
    qr=[]
    for q,reason in zip(qs,REASONS):
        assert len(q['required_facts'])==1 and q['required_facts'][0]['fact']==q['expected_answer']
        qr.append(dict(query_id=q['id'],verdict='HOLD' if reason.startswith('HOLD:') else 'PASS',reason=reason,question_sha256=digest(q),reviewer_agent='/root/missing12_relation_closure'))
    nr=[]
    for n in ns:
        q=byid[n['query_id']];i=bytext[n['candidate_passage']]
        assert n['candidate_passage_sha256']==sha_bytes(n['candidate_passage'].encode())
        nr.append(dict(query_id=n['query_id'],candidate_unit_id=n['candidate_unit_id'],verdict='PASS_ZERO_FACT_NEGATIVE',supported_fact_indexes=[],reason='Read this query against full candidate passage: it establishes '+SUBJECTS[i]+'. It supplies no complete actor/condition/action/value fact for the queried answer: '+q['expected_answer']+' Generic words, polarity or isolated numbers do not supply the required rule.',candidate_passage_sha256=n['candidate_passage_sha256'],question_sha256=digest(q),reviewer_agent='/root/missing12_relation_closure'))
    errors=validate_reviews(qs,ns,qr,nr)
    assert set(errors)=={'question_semantic_hold:missing12-next50-'+x for x in ('006','026','036')},errors
    summary=dict(gate='HOLD_THREE_QUESTION_SCOPE_CORRECTIONS_REQUIRED',question_reviews=50,question_pass=47,question_hold=[r['query_id'] for r in qr if r['verdict']=='HOLD'],negative_reviews=100,zero_fact_negatives=100,review_method='Read all50QA and fullpositive passages with locators, then all100 query-negative associations; each negative is an exact previously read positive-passage string, independently compared against both paired queries. No automatic topic-based PASS.',validator_errors=errors,train_admissions=0)
    write_stage(ROOT/'reports/missing12-next50-independent-review-v1',{'question-reviews.jsonl':qr,'negative-reviews.jsonl':nr,'summary.json':summary},schema='missing12-next50-independent-label-review-v1',inputs=[stage/'manifest.json',stage/'questions.jsonl',stage/'negative-proposals.jsonl',Path(__file__)],passed=False)
    print(json.dumps(summary))

if __name__=='__main__':main()
