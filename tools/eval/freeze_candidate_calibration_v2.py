"""Freeze AI-adjudicated candidate calibration metadata without promoting it."""
import hashlib, json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'reports/calibrated-evidence-policy-v2/campaign-intake'

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def canonical(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()

def main():
    candidate=BASE/'candidate-review.jsonl'
    rows=[json.loads(line) for line in candidate.open(encoding='utf8')]
    if len(rows)!=24 or any(r.get('review_decision')!='pass' for r in rows): raise SystemExit('calibration_not_ready')
    for r in rows:
        r['provenance']='AI-adjudicated-gemini-via-9router'
        r['independent_adjudication']=False
    body={
      'version':'calibrated-evidence-candidate-calibration-v2',
      'campaign_id':'calibrated-evidence-policy-v2-candidate',
      'status':'frozen_for_review',
      'formal_proof':False,
      'eligible_for_independent_pilot':False,
      'shadow_only':True,
      'may_override_guard':False,
      'split':'calibration_candidate',
      'case_count':len(rows),
      'source_artifact_sha256':sha(candidate),
      'corpus_path':'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl',
      'corpus_sha256':sha(ROOT/'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'),
      'provenance':{'generator':'gemini-via-9router','reviewer':'gemini-via-9router','independent':False,'human_adjudication':False},
      'frozen_at':datetime.now(timezone.utc).isoformat(),
      'notes':'Candidate calibration only. Must not be used as independent heldout or formal legal proof.'
    }
    body['manifest_sha256']=hashlib.sha256(canonical(body)).hexdigest()
    out=BASE/'calibration-manifest-v2.json'; out.write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    data=BASE/'calibration-cases-v2.jsonl'; data.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    print(json.dumps({'manifest':str(out),'cases':len(rows),'formal_proof':False,'manifest_sha256':body['manifest_sha256']}))
if __name__=='__main__': main()
