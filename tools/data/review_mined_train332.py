"""Hash-bound Codex review of the50-item TRAIN-only retrieval slate."""
from __future__ import annotations
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
IN=ROOT/'reports/train332-negative-mining-v2'
OUT=ROOT/'reports/train332-mined-negative-review-v2'
ACCEPT={
1:'The candidate gives a reduction rule for shorter coupling distances, not the45-ton ceiling for distance at least3.7m.',
3:'Surrendering a revoked permit does not state the age-limit or not-permitted-to-circulate grounds for revocation.',
4:'The candidate describes channels and generic recipients; it does not establish the three named target recipients.',
6:'This is a civilian expired-licence application item, not a military-licence loss confirmation.',
7:'A revocation ground is not the required decision, recipient, website-publication and GMS-notification workflow.',
9:'The dossier introduction gives submission channels, not the number, size or age of photos.',
10:'Advance payments for death/injury do not establish the5-percent property-compensation reduction for failure to notify.',
11:'An amended article title about education duties does not establish the student conduct-classification criterion.',
13:'A mobile emissions facility exemption does not establish the shared-area non-obstruction requirement for a fixed facility.',
14:'Excluding lifting/pressure equipment services does not establish the VAT and certificate-fee exclusions.',
15:'A transitional course provision refers to effectiveness but gives no effective date.',
16:'Revocation grounds and a3-day decision period do not establish the axle-load trigger for requesting a circulation permit.',
17:'Fee payment channels and collector obligations do not establish asset value or the amount of registration tax recorded in the database.',
19:'Ministerial plan approval does not establish the publication websites or5-working-day publication deadline.',
22:'Track shoes, road protection and carriage on another vehicle do not establish a circulation-permit requirement or its form.',
23:'Passing tests for an examiner card does not establish full course attendance as the prerequisite to sit those tests.',
25:'The2025 transition for pilot four-wheel operators is different from the2026 deadline and condition asked.',
27:'Explaining compulsory versus voluntary insurance terms is not separate accounting for premiums, commission, compensation and costs.',
28:'Local economic-technical norms do not state the three target policies, tender/order categories and ordering procedures.',
29:'The mobile-facility rule states no15-square-metre requirement for a fixed facility.',
30:'A registration facility setting ordinary prices below a ceiling does not establish the50-percent same-day retest ceiling.',
34:'Course-transition rules contain no three-year file-retention period.',
37:'Recognizing vehicle types does not establish teaching dangers and consequences of disobeying road-safety rules.',
38:'Cuc data retention10years and DAT3years differ from the50-year So retention rule asked.',
39:'A three-axle group and21-ton threshold do not support the two-axle group below1metre and11-ton threshold.',
40:'Dossier sale prices do not identify the responsible collector or the two Auction Law references.',
41:'Bus-terminal siting is a different facility from the parking-area demand locations asked.',
42:'Combining indefinite and time-limited licences does not establish PET/licence data matching or electronic-identity validity.',
43:'Driver-card login is distinct from checking the operational state of monitoring equipment, steering, tyres, brakes, lights, horn and posted information.',
45:'A route-application request form does not provide the non-owned-vehicle contractual evidence required.',
46:'The list of excluded expense types does not establish that extra offsite charges are determined from actual costs and applicable rules.',
48:'Using DAT and course results for training management/completion does not establish audit/inspection use or supply to authorities when requested.',
50:'A general night/overtime allowance item gives none of the monetary caps, shift lengths or monthly caps asked.',
}
REJECT={
2:('REJECT_UNCERTAIN_ROLE_OVERLAP','Auction organizations/auctioneers may overlap a broad reading of participant organizations/individuals; do not certify zero support.'),
5:('REJECT_PARTIAL_SUPPORT','Checking safe cargo arrangement supports part of the target cargo-safety fact.'),
8:('REJECT_POSITIVE_ALIAS_AND_TARGET_SOURCE_DEFECT','This candidate states the electronic-workflow fact; the old target positive was incorrectly bound to the data-sharing clause. Repair the target source and actor.'),
12:('REJECT_UNCERTAIN_PARTIAL_SUPPORT','The central-budget management clause may support part of the generic budget-law fact even though it does not identify local allocation authorities.'),
18:('REJECT_UNCERTAIN_PARTIAL_SUPPORT','The candidate also requires previously licensed organizations to apply for a new priority-device permit under a different condition.'),
20:('REJECT_UNCERTAIN_PARTIAL_SUPPORT','Revocation at vehicle end-of-life may support the lifetime-bound part of the target permit duration.'),
21:('REJECT_PARTIAL_SUPPORT','The candidate expressly identifies the same commander and mobilization of civilians/equipment, supporting part of the requested authority fact.'),
24:('REJECT_UNCERTAIN_PARTIAL_SUPPORT','Access-security and permission rules may partially overlap the target data-security obligation.'),
26:('REJECT_PARTIAL_SUPPORT','The intelligent-traffic definition supports part of the infrastructure-management purpose; it is not a zero-support candidate.'),
31:('REJECT_FORM_TEMPLATE','An immigration request form is a template, including when introduced by an amendment article; do not admit it as a new hard operative-law negative.'),
32:('REJECT_WEAK_UNIT','This is an article heading, and its after-budget-payment wording overlaps the target; it is not a reliable zero-fact hard negative.'),
33:('REJECT_FORM_TEMPLATE','This is an empty circulation-route form; distinguish its template role from its parent amendment article.'),
35:('REJECT_UNCERTAIN_PARTIAL_SUPPORT','The generic fee-payment obligation could overlap part of the payment fact; it establishes neither receipt timing nor photo location.'),
36:('REJECT_PARTIAL_SUPPORT','The candidate expressly names the mobilizing commander and civilians/equipment, answering part of the target authority fact.'),
44:('REJECT_PARTIAL_SUPPORT','The certificate-content list supplies part of the content requirement, even though it does not establish the Electronic Transactions Law obligation.'),
47:('REJECT_FORM_TEMPLATE','This is an empty education/employment history form, not an operative training-method provision.'),
49:('REJECT_FORM_TEMPLATE','This is an empty vehicle-dimensions/weight form, not an operative height or cargo-securing rule.'),
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def run():
 if OUT.exists():raise FileExistsError(OUT)
 slate=[json.loads(s) for s in (IN/'review-slate50.jsonl').read_text(encoding='utf-8').splitlines() if s.strip()]
 if len(slate)!=50 or set(ACCEPT)&set(REJECT) or set(ACCEPT)|set(REJECT)!=set(range(1,51)):raise ValueError('review_coverage')
 receipts=[]
 for i,r in enumerate(slate,1):
  verdict='PASS_ZERO_FACT_NEGATIVE' if i in ACCEPT else REJECT[i][0]
  reason=ACCEPT[i] if i in ACCEPT else REJECT[i][1]
  receipts.append({'review_id':r['review_id'],'query_id':r['query_id'],'slate_index':i,'query_sha256':hashlib.sha256(r['query'].encode()).hexdigest(),'fact_revision_sha256':digest(r['required_facts']),'candidate_passage_sha256':hashlib.sha256(r['candidate_text'].encode()).hexdigest(),'candidate_chunk_id':r['candidate_chunk_id'],'runtime_rank':r['rank'],'verdict':verdict,'label':0 if i in ACCEPT else None,'facts_supported':[False]*len(r['required_facts']) if i in ACCEPT else None,'per_fact_reasons':[{'fact_index':j,'supported':False,'reason':reason+' Target fact: '+f['fact']} for j,f in enumerate(r['required_facts'])] if i in ACCEPT else [],'reason':reason,'reviewer':'Codex /root','independent_review':False,'provider_calls':0})
 OUT.mkdir(parents=True)
 (OUT/'reviews.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in receipts),encoding='utf-8')
 summary={'reviewed':len(receipts),'accepted_zero_fact_negatives':len(ACCEPT),'rejected_or_uncertain':len(REJECT),'independent_review':False,'provider_calls':0,'new_target_positive_defects_found':['wave8b-026']}
 (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
 m={'inputs':{str(p):sha(p) for p in [IN/'manifest.json',IN/'review-slate50.jsonl',Path(__file__).resolve()]},'outputs':{p.name:sha(p) for p in OUT.iterdir() if p.is_file()}}
 (OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(summary))
if __name__=='__main__':run()
