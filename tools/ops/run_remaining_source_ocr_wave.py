"""Create-only remaining-source line review; no clean/train admission or edits."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import threading
import tempfile
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz

from traffic_corpus.ingestion.gemini_ocr_review import _json_request, _parse_json_content
from traffic_corpus.ingestion.line_ocr_review import make_packet, prompt_for_packet, validate_line_review
from traffic_corpus.ingestion.ocr_v2 import _page_png
from tools.ops.ocr_review_budget import reserve_call, settle_call
from tools.ops.run_source_ocr_review_wave import BASE


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def atomic_checkpoint(path, state):
    """Publish atomically; retain prior snapshot and failed temp for diagnosis.

    Windows readers/antivirus can briefly deny replacement. Only access/sharing
    errors get bounded retries; disk-full, missing paths and other errors escape.
    """
    path=Path(path)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,
                                     prefix=path.name+'.',suffix='.tmp',delete=False) as handle:
        temporary=Path(handle.name)
        handle.write(json.dumps(state,ensure_ascii=False,indent=2)+'\n')
        handle.flush()
        os.fsync(handle.fileno())
    for attempt in range(5):
        try:
            os.replace(temporary,path)
            return
        except OSError as error:
            transient=(getattr(error,'winerror',None) in (5,32,33)
                       or isinstance(error,PermissionError) and error.errno in (13,1))
            if not transient or attempt==4:
                raise
            time.sleep(.05*(2**attempt))


def contained(path, root):
    path=Path(path).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError('Path escapes expected scope')
    return path


def build_tasks(ledger_path, runs_root):
    """Read-only preflight: select only the thirteen ledger PDF attachments."""
    ledger_path=Path(ledger_path).resolve(); runs_root=Path(runs_root).resolve()
    ledger=read(ledger_path)
    attachments=[a for source in ledger['sources'] for a in source['attachments']]
    if type(ledger.get('physical_pdf_count')) is not int or ledger['physical_pdf_count']!=13 or len(attachments)!=13:
        raise ValueError('Expected exactly thirteen physical PDFs')
    indexed={}
    for manifest in runs_root.glob('*/run_manifest.json'):
        manifest=contained(manifest,runs_root); data=read(manifest)
        if data.get('status')!='complete': continue
        for doc in data.get('documents',[]):
            if type(doc.get('reviewed_pages')) is int and doc['reviewed_pages']==0:
                indexed.setdefault(doc.get('source_sha256'),[]).append((manifest,doc))
    tasks=[]; hashes=set(); docs=set()
    for attachment in attachments:
        pdf=contained(ledger_path.parent/attachment['relative_path'],ledger_path.parent/'raw')
        sha=attachment['sha256']
        if type(sha) is not str or not re.fullmatch('[0-9a-f]{64}',sha) or sha in hashes or not pdf.is_file() or digest(pdf)!=sha:
            raise ValueError('Changed, duplicated, or invalid PDF hash')
        hashes.add(sha)
        matches=indexed.get(sha,[])
        if len(matches)!=1: raise ValueError('Require one complete unreviewed raw manifest per PDF')
        manifest,doc=matches[0]; doc_id=doc.get('doc_id'); pages=doc.get('pages')
        if type(doc_id) is not str or not re.fullmatch(r'[A-Za-z0-9_-]+',doc_id) or doc_id in docs or type(pages) is not int or pages<1:
            raise ValueError('Invalid document/page identity')
        docs.add(doc_id)
        with fitz.open(pdf) as physical:
            if len(physical)!=pages: raise ValueError('Physical PDF page count mismatch')
        folder=contained(manifest.parent/'raw_candidates'/doc_id,runs_root)
        rows=[]
        for path in folder.glob('*.json'):
            path=contained(path,folder); row=read(path)
            if row.get('doc_id')!=doc_id or type(row.get('page')) is not int or type(row.get('text')) is not str:
                raise ValueError('Raw document/page identity mismatch')
            rows.append((row['page'],path))
        if sorted(p for p,_ in rows)!=list(range(1,pages+1)):
            raise ValueError('Missing, duplicate, or invalid raw pages')
        for page,path in sorted(rows):
            tasks.append(dict(doc_id=doc_id,page=page,source_pdf=str(pdf),source_sha256=sha,
                              raw_path=str(path),raw_sha256=digest(path),manifest_path=str(manifest),
                              manifest_sha256=digest(manifest),ledger_path=str(ledger_path),ledger_sha256=digest(ledger_path)))
    return tasks


def provider_failure(error):
    return (isinstance(error,(TimeoutError,)) or
            isinstance(error,urllib.error.URLError) and isinstance(error.reason,TimeoutError) or
            isinstance(error,urllib.error.HTTPError) and error.code in (401,403,429,503))


def resume_budget(folder, prior):
    """Reconcile receipts conservatively; never refund snapshot reservations."""
    requests=list(Path(folder).glob('*/*/attempt-*.request.json'))
    tokens=prior.get('starting_reserved_tokens',2440000); pending=0; receipt_errors=0
    wrong_model=bool(prior.get('model_identity_failed'))
    for request in sorted(requests,key=lambda p:p.stat().st_mtime_ns):
        response=request.with_name(request.name.replace('.request.json','.response.json'))
        usage=(read(response).get('usage') or {}).get('total_tokens') if response.exists() else None
        tokens+=max(10000,usage) if type(usage) is int and usage>=0 else 10000
        pending+=not response.exists()
        error=request.with_name(request.name.replace('.request.json','.error.json'))
        if response.exists():
            receipt_errors=0
            wrong_model=wrong_model or read(response).get('model')!='gemini-3.8-flash-n'
        elif error.exists() and read(error).get('provider_failure') is True:
            receipt_errors+=1
    errors=max(prior.get('provider_consecutive_errors',0),receipt_errors)
    return dict(reserved_requests=max(prior['reserved_requests'],prior.get('starting_reserved_requests',245)+len(requests)),
                reserved_tokens=max(prior['reserved_tokens'],tokens),
                provider_consecutive_errors=errors,pending_receipt_calls=pending,
                unknown_usage_requests=max(prior.get('unknown_usage_requests',0),pending),
                provider_unavailable=bool(prior.get('provider_unavailable')) or errors>=3,
                model_identity_failed=wrong_model)


def cached_review(root, task, packet):
    """Fresh validation of raw provider bytes; old accepted flags are ignored."""
    folder=contained(Path(root)/task['doc_id']/f"p{task['page']:04d}",root)
    binding=folder/'source-binding.json'; source=folder/'source-packet.json'
    if not binding.exists(): return None
    if json.dumps(read(binding),sort_keys=True)!=json.dumps(task,sort_keys=True): raise ValueError('Cached source binding changed')
    if not source.exists() or json.dumps(read(source),sort_keys=True)!=json.dumps(packet,sort_keys=True): return None
    for path in sorted(list(folder.glob('attempt-*.response.json'))+[folder/'cache.response.json'],reverse=True):
        if not path.exists(): continue
        path=contained(path,root)
        try:
            response=read(path)
            if response.get('model')!='gemini-3.8-flash-n': continue
            valid=validate_line_review(_parse_json_content(response['choices'][0]['message']['content']),packet)
            provenance=dict(response_path=str(path.resolve()),response_sha256=digest(path),
                            source_packet_path=str(source.resolve()),source_packet_sha256=digest(source),
                            source_binding_path=str(binding.resolve()),source_binding_sha256=digest(binding))
            return valid,response,provenance
        except (ValueError,KeyError,TypeError,IndexError): continue
    return None


def ensure_no_worker():
    command="Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match 'tools.ops.run_remaining_source_ocr_wave|run_remaining_source_ocr_wave.py' } | Select-Object -ExpandProperty ProcessId"
    result=subprocess.run(['powershell','-NoProfile','-Command',command],capture_output=True,text=True,check=True)
    pids=[int(line.strip()) for line in result.stdout.splitlines() if line.strip().isdigit()]
    if any(pid!=os.getpid() for pid in pids): raise ValueError('Another remaining OCR worker is active')


def main(argv=None):
    args=argparse.ArgumentParser(); args.add_argument('--preflight-only',action='store_true')
    args.add_argument('--resume-from'); args.add_argument('--output-name',default='remaining-image-review-v1'); options=args.parse_args(argv)
    tasks=build_tasks(BASE/'S1-discovery-v4/source-ledger.json',BASE/'ocr-runs')
    metrics=dict(physical_pdfs=len({t['source_sha256'] for t in tasks}),pages=len(tasks),
                 ledger_sha256=tasks[0]['ledger_sha256'],raw_page_bindings=len(tasks))
    if len(tasks)!=931: raise ValueError('Expected 931 remaining pages')
    if options.preflight_only:
        print(json.dumps(metrics)); return 0
    resume=contained(BASE/options.resume_from,BASE) if options.resume_from else None
    prior_path=(resume/'checkpoint.json') if resume else BASE/'review-wave-v3-line-binding/checkpoint.json'; prior=read(prior_path)
    ensure_no_worker()
    if resume:
        if prior.get('gate')=='RUNNING' and not (resume/'INTERRUPTION.md').is_file(): raise ValueError('RUNNING resume requires interruption evidence')
        carried=resume_budget(resume,prior)
    else:
        if prior.get('gate')!='PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW': raise ValueError('Prior wave gate not met')
        carried={k:prior.get(k,0) for k in ('reserved_requests','reserved_tokens','provider_consecutive_errors')}
    if any(type(prior.get(k)) is not int for k in ('reserved_requests','reserved_tokens')) or prior['reserved_requests']<245 or prior['reserved_tokens']<2440000:
        raise ValueError('Prior cumulative budget invalid')
    if not re.fullmatch(r'remaining-image-review-v[1-9][0-9]*',options.output_name): raise ValueError('Invalid output edition name')
    output=contained(BASE/options.output_name,BASE); output.mkdir(parents=True,exist_ok=False)
    state=dict(gate='RUNNING',**metrics,prior_checkpoint_sha256=digest(prior_path),
               **carried,starting_reserved_requests=carried['reserved_requests'],starting_reserved_tokens=carried['reserved_tokens'],
               request_limit=1500,token_reservation_limit=15000000,reported_new_tokens=prior.get('reported_new_tokens',0),
               execution_pid=os.getpid(),resume_from=str(resume) if resume else None,
               results=[],train_admitted=0,manual_review_required=True)
    lock=threading.Lock()
    def write(path,data):
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def checkpoint():
        atomic_checkpoint(output/'checkpoint.json',state)
    checkpoint()
    try:
        with sqlite3.connect((Path(os.environ['APPDATA'])/'9router/db/data.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            row=db.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()
        key=row[0] if row else None
    except (KeyError,sqlite3.Error):
        key=None
        state['provider_auth_error']=True
    if not key: state['provider_unavailable']=True
    def review(task):
        result=dict(doc_id=task['doc_id'],page=task['page'],status='blocked',attempt=0)
        folder=output/task['doc_id']/f"p{task['page']:04d}"
        try:
            with lock:
                stopped=state.get('provider_unavailable') or state.get('budget_exhausted') or state.get('model_identity_failed')
            if stopped and not (resume and (resume/task['doc_id']/f"p{task['page']:04d}"/'source-binding.json').exists()):
                return result
            for path_key,hash_key in [('source_pdf','source_sha256'),('raw_path','raw_sha256'),('manifest_path','manifest_sha256'),('ledger_path','ledger_sha256')]:
                if digest(task[path_key])!=task[hash_key]: raise ValueError('Preflight file binding changed')
            raw=read(task['raw_path'])
            if raw['doc_id']!=task['doc_id'] or type(raw['page']) is not int or raw['page']!=task['page']: raise ValueError('Raw identity changed')
            packet=make_packet(task['doc_id'],task['page'],raw['text'],_page_png(Path(task['source_pdf']),task['page'],dpi=160),task['source_sha256'])
            folder.mkdir(parents=True); write(folder/'source-binding.json',task); write(folder/'source-packet.json',packet)
            cached=cached_review(resume,task,packet) if resume else None
            if cached:
                valid,response,provenance=cached
                write(folder/'cache.response.json',response); write(folder/'cache-provenance.json',provenance)
                write(folder/'validated-proposals.json',dict(**valid,reviewer='Gemini',requested_model='ag/gemini-3.8-flash-low',actual_model=response['model'],cache_provenance=provenance))
                result.update(status='valid_proposal_pending_manual_review',issues=len(valid['issues']),cache_revalidated=True)
                return result
            for attempt in range(1,3):
                with lock:
                    if state.get('provider_unavailable') or state.get('budget_exhausted') or state.get('model_identity_failed'): break
                    reserve_call(state); checkpoint()
                result['attempt']=attempt
                payload=dict(model='ag/gemini-3.8-flash-low',stream=False,temperature=0,max_tokens=6000,response_format={'type':'json_object'},messages=[{'role':'user','content':[{'type':'text','text':prompt_for_packet(packet)},{'type':'image_url','image_url':{'url':'data:image/png;base64,'+packet['image_png_base64']}}]}])
                write(folder/f'attempt-{attempt}.request.json',payload)
                received=False
                try:
                    response=_json_request('http://127.0.0.1:20128/v1/chat/completions',method='POST',payload=payload,api_key=key,timeout=180)
                    received=True
                    write(folder/f'attempt-{attempt}.response.json',response)
                    with lock:
                        state['provider_consecutive_errors']=0
                        settle_call(state,(response.get('usage') or {}).get('total_tokens')); checkpoint()
                    if response.get('model')!='gemini-3.8-flash-n':
                        with lock:
                            state['model_identity_failed']=True; checkpoint()
                        raise ValueError('Unexpected response model')
                    valid=validate_line_review(_parse_json_content(response['choices'][0]['message']['content']),packet)
                    write(folder/'validated-proposals.json',dict(**valid,reviewer='Gemini',requested_model=payload['model'],actual_model=response['model']))
                    result.update(status='valid_proposal_pending_manual_review',issues=len(valid['issues'])); break
                except Exception as error:
                    # Only safe classification is persisted: provider exceptions may contain headers/body secrets.
                    safe=dict(error_type=type(error).__name__,http_status=getattr(error,'code',None),provider_failure=bool(provider_failure(error)))
                    write(folder/f'attempt-{attempt}.error.json',safe)
                    with lock:
                        if not received:
                            settle_call(state,None)
                        if provider_failure(error):
                            state['provider_consecutive_errors']+=1
                            if state['provider_consecutive_errors']>=3: state['provider_unavailable']=True
                        checkpoint()
                    result.update(safe)
        except Exception as error:
            result['local_error_type']=type(error).__name__
        finally:
            with lock:
                state['results'].append(result); checkpoint()
        return result
    with ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(review,tasks))
    valid=sum(r['status']=='valid_proposal_pending_manual_review' for r in state['results'])
    state.update(valid_pages=valid,blocked_pages=[dict(doc_id=r['doc_id'],page=r['page']) for r in state['results'] if r['status']=='blocked'])
    state['gate']=('STOP_MODEL_IDENTITY' if state.get('model_identity_failed') else 'STOP_PROVIDER_UNAVAILABLE_QUOTA_NOT_PROVEN' if state.get('provider_unavailable') else 'STOP_REVIEW_WAVE_BUDGET' if state.get('budget_exhausted') else 'PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW' if valid==len(tasks) else 'STOP_NOT_MET_LINE_PROTOCOL')
    checkpoint()
    (output/'REPORT.md').write_text('# Remaining OCR image review\n\n'+f"Gate: {state['gate']}\n\nValid proposals: {valid}/{len(tasks)}; blocked: {len(state['blocked_pages'])}.\n\nCumulative requests: {state['reserved_requests']}/1500; reserved tokens: {state['reserved_tokens']}/15000000.\n\nManual PDF review required; train admitted: 0. Provider unavailability does not prove exhausted quota.\n\nBlocked page identities and file/hash provenance: checkpoint.json and per-page receipts.\n",encoding='utf-8')
    print(json.dumps({k:state[k] for k in ('gate','valid_pages','pages','reserved_requests','reserved_tokens')}))
    return 0 if valid==len(tasks) else 1


if __name__=='__main__':
    raise SystemExit(main())
