"""Worker read twelve deliberately difficult candidate passages; not all114."""
import json
from pathlib import Path
from tools.data.question_pool_campaign import digest,sha
root=Path(__file__).parent
packets={p['id']:p for p in json.loads((root/'packets.json').read_text(encoding='utf-8'))}
reasons={
 's500_0010':'Candidate concerns ministerial authority over driver training and military/police training. It gives neither facility-emissions condition review nor use of calibrated emissions meters.',
 's500_0472':'Candidate restraint rule is expressly for open unroofed trucks with cargo above sideboards, not motorcycle/moped/nonmotorized cargo. It does not establish any requested vehicle-specific restraint, danger, view or lights/plate duty. Shared restraint words alone are not equivalent scope.',
 's500_0199':'Candidate is application-submission/checking procedure for vehicle circulation permits. It contains no police duty to remedy infrastructure hazards or alternatively recommend action by road managers.',
 's500_0448':'Same permit-dossier passage does not describe infrastructure information/hazard handling or the remedy-versus-recommend alternative; no requested fact is supported.',
 'wave-b-06':'Candidate governs motorcycle cargo packing/restraint/view/lights. It contains no auction opening prices, plate digit constraints or auction-repeat conditions; mentioning plates does not support an auction fact.',
 'authoring-v3-02':'Candidate grants emergency mobilization powers during traffic missions. It states no day/night/half-shift allowance amounts, working durations, clock-time window or monthly caps.',
 's500_0098':'Candidate gives driving-course completion checks and attendance/distance requirements. It does not state extra inspection labour costs, actual hours or customer confirmation.',
 's500_0102':'Candidate lists costs excluded from inspection service prices. Its bare mention of certificate issuance fee does not identify any of the three certificate categories requested.',
 's500_0109':'Candidate sets cargo-length limits and refers to vehicle technical inspection certificates as dimensional evidence. It does not concern facility operating-eligibility certificates, revocation, return duty or recipient.',
 'authoring-wave-10':'Candidate emergency-mobilization clause contains no auction-plate exception reference or Article38 clause1 pointc. No requested reference fact is supported.',
 's500_0425':'Candidate truck cargo-height/restraint provision grants no road-inspector authority and states no military/police inspection exclusion. Technical certificate mention is not jurisdiction evidence.',
 'coverage_309dd7981b2d544d':'Candidate preserves previously passed examination components during a transition. It does not identify any minister regulating training form/content/program/time or military/police exceptions.'}
reviews=[]
for q,reason in reasons.items():
    p=packets[q+'::repair-negative::1']
    reviews.append({'id':p['id'],'packet_sha256':digest(p),'fact_revision_sha256':p['fact_revision_sha256'],
       'reviewer':'Codex /root/gemini_batch_recovery','support':'none','supported_fact_indices':[],
       'uncertain':False,'needs_external_context':False,'verified_negative':True,'reason':reason,
       'independence_limit':'Reviewer authored review harness and operator repair; independent of Gemini labels, not all data preparation.'})
out=root/'independent-sample.json';assert not out.exists()
out.write_text(json.dumps({'reviews':reviews,'sample_size':12,'selection':'Purposive difficult strata: actor context, OR alternative, threshold, conditional, generic atomic split, certificate object and exception authority.',
  'packets_sha256':sha(root/'packets.json'),'false_negative_found':False,'all114_independently_certified':False,'train_admitted':False},ensure_ascii=False,indent=2),encoding='utf-8')
print('12 actual candidate reads recorded; no observed false-negative in sample')
