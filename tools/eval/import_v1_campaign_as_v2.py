"""Copy the frozen v1 case/corpus bytes into a v2 revision with explicit pins."""
import hashlib,json,shutil
from pathlib import Path
VERSION='calibrated-evidence-trial-v2'; LEGACY='current-parent-legacy-reference'
CODE_FILES=('tools/__init__.py','traffic_rag/__init__.py','traffic_rag/runtime/__init__.py','tools/eval/calibrated_evidence_trial_v2.py','tools/eval/calibrated_evidence_protocol.py','tools/eval/calibrated_assessments.py','tools/eval/paired_evidence_assessments.py','traffic_rag/runtime/claim_group_policy.py','traffic_rag/runtime/evidence_augmentation.py','traffic_rag/runtime/evidence_role_pack.py','traffic_rag/runtime/query_intent_audit.py','traffic_rag/runtime/proposition_review.py','traffic_rag/runtime/answer_completeness.py','traffic_rag/runtime/semantic_coverage.py','traffic_rag/runtime/intent_origin_correspondence.py')
CODE_FILES += ('tools/eval/frozen_legacy_v2/__init__.py','tools/eval/frozen_legacy_v2/legal_candidate_verifier.py','tools/eval/frozen_legacy_v2/role_aware_numeric_guard_v2.py','tools/eval/frozen_legacy_v2/conditional_contradiction_guard.py','tools/eval/frozen_legacy_v2/source_verification.py','tools/eval/frozen_legacy_v2/legal_claims.py','tools/eval/frozen_legacy_v2/legal_candidate_selector.py','tools/eval/frozen_legacy_v2/legal_candidate_gate.py','tools/eval/frozen_legacy_v2/role_aware_numeric_guard.py','tools/eval/frozen_legacy_v2/source_manifest.json')

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'reports/calibrated-evidence-policy-v1'
DST=ROOT/'data/laws/eval/calibrated-evidence-policy-v2'
REV=DST/'revisions/v1-import'
def digest_bytes(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v): return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def write(p,v): p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def main():
    if DST.exists(): shutil.rmtree(DST)
    REV.mkdir(parents=True)
    files={'protocol.json':SRC/'protocol.json','calibration.json':SRC/'calibration.json','heldout/cases.json':SRC/'heldout/cases.json','source/corpus.jsonl':SRC/'source/corpus.jsonl'}
    for name,src in files.items():
        dst=REV/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
    protocol=json.loads((REV/'protocol.json').read_text(encoding='utf8'))
    corpus_sha=digest_bytes(REV/'source/corpus.jsonl')
    sides={}
    for split,file in [('calibration','calibration.json'),('heldout','heldout/cases.json')]:
        cases=json.loads((REV/file).read_text(encoding='utf8')); raw={}
        for c in cases:
            raw[c['id']]={'version':'evidence-augmentation-sidecar-v2','case_id':c['id'],'corpus_sha256':corpus_sha,'original_sources_sha256':digest(c['original_sources']),'addition_ids':[],'relations':[]}
        sides[split]=raw;write(REV/f'sidecars/{split}.json',raw)
    ident={'version':VERSION,'campaign_id':'calibrated-evidence-policy-v2-v1-import','attempt_cap':500,'planned_attempts':432,'stages':6,'protocol_sha256':digest_bytes(REV/'protocol.json'),'corpus_sha256':corpus_sha}
    ident['split_identity_sha256']=digest({k:protocol['hashes'][k] for k in ('calibration_sha256','heldout_cases_sha256')})
    write(DST/'campaign.json',ident)
    file_sha={name:digest_bytes(REV/name) for name in (*files,'sidecars/calibration.json','sidecars/heldout.json')}
    code_sha={name:digest_bytes(ROOT/name) for name in CODE_FILES}
    manifest={'version':VERSION,'campaign_id':ident['campaign_id'],'revision_id':'v1-import','parent_revision_id':None,'campaign_identity_sha256':digest(ident),'file_sha256':file_sha,'code_sha256':code_sha,'config':{'dispatch_eligible':False,'provider':'antigravity','model':'gemini-3.7-flash-medium','max_output_tokens':3072,'timeout_seconds':60},'legacy_reference':LEGACY}
    manifest['manifest_sha256']=digest(manifest);write(REV/'manifest.json',manifest)
    print(json.dumps({'root':str(DST),'revision':'v1-import','calibration':24,'heldout':48,'dispatch_eligible':False}))
if __name__=='__main__':main()
