"""Dispatch one already-reserved stage batch to the pinned Daytona worker."""
import argparse, hashlib, json, secrets, os, re
from pathlib import Path
from tools.eval import calibrated_evidence_trial_v2 as trial
from tools.eval import calibrated_evidence_transport_v2 as transport
from tools.eval.run_calibrated_canary_v2 import _compatible_worker_copy, _usage_projection
from tools.deploy.daytona_fs import _client

SANDBOX='75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7'
WORKER='/home/daytona/traffic-rag/incoming/semantic_shadow_worker.py'

def authenticate_reserved_job(loaded,ledger,candidate):
    """Reconstruct the entire pending job and its verified dependency context.

    This authorizes codec membership only; durable dispatch claims remain the
    once-only export authority. Neither candidate flags nor saved inputs alone
    establish authentication.
    """
    try:
        if not isinstance(candidate,dict): raise ValueError()
        stage=candidate.get('stage'); split=loaded['split']; revision=loaded['manifest']['revision_id']
        if stage not in trial.STAGES or candidate.get('split')!=split or candidate.get('revision_id')!=revision:
            raise ValueError()
        case=next((c for c in loaded['cases'] if c['id']==candidate.get('case_id')),None)
        if case is None: raise ValueError()
        selection=loaded['manifest']['config'].get('case_ids')
        if selection is not None and case['id'] not in selection: raise ValueError()
        jid=trial._job_id(split,case['id'],stage)
        row=ledger.lookup(revision,jid)
        if not row or row['outcome'] is not None: raise ValueError()
        prior,dependency_ids,blocked=trial._prior(case,stage,loaded,ledger)
        if blocked: raise ValueError()
        inputs,proposal,deps,blocked=trial._construct(case,stage,loaded,ledger,prior)
        aid=trial._hash([loaded['identity']['campaign_id'],revision,jid,inputs['input_sha256']])
        rebuilt=trial._envelope(campaign_id=loaded['identity']['campaign_id'],revision_id=revision,
            attempt_id=aid,job_id=jid,case_id=case['id'],split=split,stage=stage,
            input_sha256=inputs['input_sha256'],assessment_version=trial.VERSION_V2,inputs=inputs)
        if (blocked or deps!=dependency_ids or row['attempt_id']!=aid or row['stage']!=stage
            or row['input_sha256']!=inputs['input_sha256'] or row['inputs']!=inputs
            or row['proposal']!=proposal or row['dependency_attempt_ids']!=deps
            or trial._json(candidate)!=trial._json(rebuilt)): raise ValueError()
        return dict(job=rebuilt,newly_reserved=True,trusted_context=trial._context(loaded,case,prior))
    except Exception:
        raise transport.TransportError('transport_authentication') from None


def verify_worker_pin(raw, approved_sha256):
    if (not isinstance(approved_sha256,str) or not re.fullmatch('[0-9a-f]{64}',approved_sha256)
        or hashlib.sha256(raw).hexdigest()!=approved_sha256):
        raise transport.TransportError('worker_pin_mismatch')
    return approved_sha256


def project_batch_usage(row, max_output_tokens):
    _,usage,validity=_usage_projection(row.get('usage'),row.get('elapsed_ms'),row.get('id'))
    output=usage.get('completion_tokens') if usage else None
    if validity!='observed_valid' or output is None:
        raise transport.TransportError('batch_usage_unverified')
    if type(max_output_tokens) is not int or max_output_tokens<=0 or output>max_output_tokens:
        raise transport.TransportError('batch_output_cap')
    return usage


def dispatch(root, revision, split, stage, artifact_dir=None, *, approved_worker_sha256=None):
    loaded=trial.load_revision(root,revision,split); ledger=trial._ledger(root,loaded); jobs=[]; s=None; rj=ro=rw=None; claimed=False; persisted=False
    try:
        for case in loaded['cases']:
            jid=trial._job_id(split,case['id'],stage); row=ledger.lookup(revision,jid)
            if not row or row['outcome'] is not None: continue
            inputs=row['inputs'] if isinstance(row['inputs'],dict) else trial._parse(row['inputs'])
            jobs.append(trial._envelope(campaign_id=loaded['identity']['campaign_id'],revision_id=revision,
                attempt_id=row['attempt_id'],job_id=jid,case_id=case['id'],split=split,stage=stage,
                input_sha256=row['input_sha256'],assessment_version=trial.VERSION_V2,inputs=inputs))
        if not jobs: return {'status':'no_pending_jobs','jobs':0}
        def auth(candidate):
            return authenticate_reserved_job(loaded,ledger,candidate)
        cfg=loaded['manifest']['config']; expected={k:cfg[k] for k in ('provider','model','max_output_tokens','timeout_seconds')}; expected['schema_version']=cfg.get('schema_version','semantic-shadow-worker-v1')
        if not isinstance(approved_worker_sha256,str) or not re.fullmatch('[0-9a-f]{64}',approved_worker_sha256):
            raise transport.TransportError('worker_pin_required')
        s=_client().get(SANDBOX); worker_raw=s.fs.download_file(WORKER); sha=verify_worker_pin(worker_raw,approved_worker_sha256); codec=hashlib.sha256(Path(transport.__file__).read_bytes()).hexdigest()
        wire,manifest=transport.serialize_jobs(jobs,authenticate_job=auth,expected_config=expected,worker_sha256=sha,codec_sha256=codec)
        tag='calibrated-batch-'+secrets.token_hex(8); rj=f'/home/daytona/traffic-rag/incoming/{tag}-jobs.json'; ro=f'/home/daytona/traffic-rag/incoming/{tag}-results.json'; rw=f'/home/daytona/traffic-rag/incoming/{tag}-worker.py'
        s.fs.upload_file(worker_raw,rw)
        verify_worker_pin(s.fs.download_file(rw),approved_worker_sha256)
        ledger.claim_dispatch([j['attempt_id'] for j in jobs]); claimed=True
        s.fs.upload_file(wire,rj)
        cmd=("bash -c 'set -e; echo "+sha+"  "+rw+" | sha256sum -c - >/dev/null; set -a; source /home/daytona/traffic-rag/secrets/runtime-antigravity.env; set +a; export PYTHONDONTWRITEBYTECODE=1; export PYTHONPATH=/home/daytona/traffic-rag/app/current; exec /home/daytona/traffic-rag/venv/bin/python -B "+rw+" --jobs "+rj+" --output "+ro+"'")
        result=s.process.exec(cmd,timeout=300)
        raw=s.fs.download_file(ro)
        if artifact_dir is None: artifact_dir=root/'batch-artifacts'
        artifact_dir=Path(artifact_dir); artifact_dir.mkdir(parents=True,exist_ok=True)
        artifact=(artifact_dir/f'{split}-{stage}-{tag}-results.json').resolve()
        with artifact.open('xb') as output:
            output.write(raw); output.flush(); os.fsync(output.fileno())
        if os.name!='nt':
            directory_fd=os.open(str(artifact.parent),os.O_RDONLY)
            try: os.fsync(directory_fd)
            finally: os.close(directory_fd)
        persisted=True
        batch=transport.strict_json(raw)
        adapted=_compatible_worker_copy(batch,allow_legacy_success_error_class=False,allow_legacy_object_response=True)
        for row in adapted['results']:
            row['usage']=project_batch_usage(row,expected['max_output_tokens'])
        parsed=transport.parse_results(trial._json(adapted),manifest,authenticate_job=auth); trial.ingest_stage(root,revision,stage,parsed['results'],split=split)
        return {'status':'ingested','jobs':len(jobs),'rows':len(parsed['results']),'ok':sum(r['status']=='ok' for r in parsed['results']),'exit_code':getattr(result,'exit_code',0)}
    except Exception:
        # Once dispatch is claimed, every unresolved row must become terminal.
        # The raw artifact above is retained when available; no retry occurs.
        pending=[]
        for job in jobs if claimed else []:
            row=ledger.lookup(revision,job['job_id'])
            if row and row['outcome'] is None:
                pending.append(dict(version=trial.VERSION,revision_id=revision,
                    attempt_id=row['attempt_id'],job_id=job['job_id'],stage=stage,
                    input_sha256=row['input_sha256'],assessment_version=trial.VERSION_V2,
                    status='failed',payload=None,error='external_failure'))
        if pending:
            trial.ingest_stage(root,revision,stage,pending,split=split)
        raise
    finally:
        if s:
            for path in (rj,rw,ro if persisted else None):
                if path:
                    try: s.fs.delete_file(path)
                    except Exception: pass
        ledger.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('root',type=Path); ap.add_argument('revision'); ap.add_argument('split'); ap.add_argument('stage'); ap.add_argument('--approved-worker-sha256',required=True); a=ap.parse_args()
    try: print(json.dumps(dispatch(a.root.resolve(),a.revision,a.split,a.stage,approved_worker_sha256=a.approved_worker_sha256),ensure_ascii=False))
    except Exception: print(json.dumps({'status':'error','class':'batch_dispatch_failed'})); raise SystemExit(1)
