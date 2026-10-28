"""New image-review receipts for an explicitly pinned 37-page legacy selection.

Create-only outputs; no production, clean certification, or training admission.
Default CLI only preflights. --execute is required to make provider requests.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz

from traffic_corpus.ingestion.gemini_ocr_review import _json_request, _parse_json_content
from traffic_corpus.ingestion.line_ocr_review import make_packet, prompt_for_packet, validate_line_review
from traffic_corpus.ingestion.ocr_v2 import _page_png
from tools.ops.ocr_review_budget import reserve_call, settle_call
from tools.ops.run_remaining_source_ocr_wave import (
    atomic_checkpoint, digest, read, ensure_no_worker, provider_failure, resume_budget,
)

MODEL='ag/gemini-3.8-flash-low'
ACTUAL='gemini-3.8-flash-n'
BINDINGS=[('source_pdf','source_sha256'),('raw_path','raw_sha256'),
          ('manifest_path','manifest_sha256'),('ledger_path','ledger_sha256')]


def verify_task(task):
    """Verify byte bindings and physical/source identities before any request."""
    if type(task) is not dict or type(task.get('doc_id')) is not str:
        raise ValueError('Invalid task')
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]+',task['doc_id']) or type(task.get('page')) is not int or task['page']<1:
        raise ValueError('Invalid task document/page')
    for name,sha in BINDINGS:
        if type(task.get(sha)) is not str or not re.fullmatch('[0-9a-f]{64}',task[sha]) or digest(task[name])!=task[sha]:
            raise ValueError('Task hash mismatch: '+name)
    raw=read(task['raw_path'])
    if raw.get('doc_id')!=task['doc_id'] or type(raw.get('page')) is not int or raw['page']!=task['page'] or type(raw.get('text')) is not str or type(raw.get('method')) is not str:
        raise ValueError('Raw document/page mismatch')
    manifest=read(task['manifest_path'])
    docs=[d for d in manifest.get('documents',[]) if d.get('doc_id')==task['doc_id'] and d.get('source_sha256')==task['source_sha256']]
    # A failed AI-review run can still bind a complete raw PDF/page inventory.
    # Review completion is not used as evidence of raw or semantic correctness.
    if manifest.get('status') not in ('complete','incomplete') or len(docs)!=1 or type(docs[0].get('pages')) is not int:
        raise ValueError('Raw manifest identity mismatch')
    raw_rows=[read(p) for p in Path(task['raw_path']).parent.glob('*.json')]
    if (any(r.get('doc_id')!=task['doc_id'] or type(r.get('page')) is not int for r in raw_rows)
            or sorted(r['page'] for r in raw_rows)!=list(range(1,docs[0]['pages']+1))):
        raise ValueError('Raw page inventory incomplete')
    with fitz.open(task['source_pdf']) as pdf:
        if len(pdf)!=docs[0]['pages'] or task['page']>len(pdf):
            raise ValueError('Physical page identity mismatch')
    ledger_path=Path(task['ledger_path']).resolve()
    attachments=[a for s in read(ledger_path).get('sources',[]) for a in s.get('attachments',[])]
    matches=[a for a in attachments if a.get('sha256')==task['source_sha256'] and
             (ledger_path.parent/a['relative_path']).resolve()==Path(task['source_pdf']).resolve()]
    if len(matches)!=1:
        raise ValueError('Source ledger PDF identity mismatch')
    return raw


def load_selection(path, expected_sha256):
    if digest(path)!=expected_sha256:
        raise ValueError('Selection hash mismatch')
    selection=read(path)
    tasks=selection.get('tasks')
    if selection.get('schema_version')!='legacy-ocr-revalidation-selection-v1' or type(tasks) is not list or len(tasks)!=37:
        raise ValueError('Require pinned 37-page selection')
    for input_path,sha in selection.get('inputs',{}).items():
        if digest(input_path)!=sha:raise ValueError('Selection provenance input changed')
    if len({(t.get('doc_id'),t.get('page')) for t in tasks})!=37:
        raise ValueError('Duplicate task identity')
    for task in tasks:verify_task(task)
    return tasks


def prior_state(path, expected_sha256):
    path=Path(path).resolve()
    if path.parent.name!='remaining-image-review-v4' or digest(path)!=expected_sha256:
        raise ValueError('Require pinned final v4 checkpoint')
    prior=read(path)
    if prior.get('gate') not in ('PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW','STOP_NOT_MET_LINE_PROTOCOL'):
        raise ValueError('Prior v4 final protocol gate required')
    for name in ['reserved_requests','reserved_tokens']:
        if type(prior.get(name)) is not int or prior[name]<0:
            raise ValueError('Invalid prior budget')
    if prior.get('request_limit')!=1500 or prior.get('token_reservation_limit')!=15000000:
        raise ValueError('Prior budget limits differ')
    carried=resume_budget(path.parent,prior)
    if carried.get('provider_unavailable') or carried.get('model_identity_failed') or prior.get('budget_exhausted'):
        raise ValueError('Prior provider/model/budget gate locked')
    return prior,carried


def ensure_no_legacy_worker():
    command="Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match 'tools.ops.run_legacy_source_ocr_revalidation|run_legacy_source_ocr_revalidation.py' } | Select-Object -ExpandProperty ProcessId"
    result=subprocess.run(['powershell','-NoProfile','-Command',command],capture_output=True,text=True,check=True)
    if any(int(line.strip())!=os.getpid() for line in result.stdout.splitlines() if line.strip().isdigit()):
        raise ValueError('Another legacy OCR worker is active')


def run(selection_path,selection_sha256,prior_path,prior_sha256,output,*,execute=False):
    selection_path,prior_path,output=map(lambda p:Path(p).resolve(),[selection_path,prior_path,output])
    if (output.exists() or any(p.is_relative_to(output) for p in [selection_path,prior_path])
            or output.is_relative_to(prior_path.parent)):
        raise ValueError('Output must be a new separate revision')
    tasks=load_selection(selection_path,selection_sha256)
    prior,carried=prior_state(prior_path,prior_sha256)
    summary=dict(gate='PREFLIGHT_ONLY_NO_API',pages=37,selection_sha256=selection_sha256,
                 prior_checkpoint_sha256=prior_sha256,prior_gate=prior['gate'],
                 prior_blocked_pages=prior.get('blocked_pages',[]),aggregate_gate='BLOCKED_PENDING_SOURCE_REVIEW',
                 **carried,manual_review_required=True,train_admitted=0)
    if not execute:return summary
    ensure_no_worker()
    ensure_no_legacy_worker()
    # Check final hashes again immediately before reading credentials/creating output.
    if digest(selection_path)!=selection_sha256 or digest(prior_path)!=prior_sha256:
        raise ValueError('Pinned inputs changed during preflight')
    with sqlite3.connect((Path(os.environ['APPDATA'])/'9router/db/data.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        row=db.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()
    if not row:raise ValueError('Provider auth missing')
    key=row[0]
    output.mkdir(parents=True,exist_ok=False)
    state=dict(summary,gate='RUNNING',request_limit=1500,token_reservation_limit=15000000,
               starting_reserved_requests=carried['reserved_requests'],starting_reserved_tokens=carried['reserved_tokens'],
               reported_new_tokens=prior.get('reported_new_tokens',0),execution_pid=os.getpid(),results=[])
    lock=threading.Lock()
    def checkpoint():atomic_checkpoint(output/'checkpoint.json',state)
    def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    checkpoint()
    def review(task):
        result=dict(doc_id=task['doc_id'],page=task['page'],status='blocked',attempt=0)
        try:
            raw=verify_task(task)
            packet=make_packet(task['doc_id'],task['page'],raw['text'],_page_png(Path(task['source_pdf']),task['page'],dpi=160),task['source_sha256'])
            folder=output/task['doc_id']/f"p{task['page']:04d}";folder.mkdir(parents=True,exist_ok=False)
            write(folder/'source-binding.json',task);write(folder/'source-packet.json',packet)
            for attempt in range(1,3):
                with lock:
                    if state.get('provider_unavailable') or state.get('model_identity_failed') or state.get('budget_exhausted'):break
                    reserve_call(state);checkpoint()
                result['attempt']=attempt
                payload=dict(model=MODEL,stream=False,temperature=0,max_tokens=6000,response_format={'type':'json_object'},messages=[dict(role='user',content=[dict(type='text',text=prompt_for_packet(packet)),dict(type='image_url',image_url={'url':'data:image/png;base64,'+packet['image_png_base64']})])])
                write(folder/f'attempt-{attempt}.request.json',payload)
                received=False
                try:
                    response=_json_request('http://127.0.0.1:20128/v1/chat/completions',method='POST',payload=payload,api_key=key,timeout=180)
                    received=True
                    write(folder/f'attempt-{attempt}.response.json',response)
                    with lock:
                        settle_call(state,(response.get('usage') or {}).get('total_tokens'))
                        state['provider_consecutive_errors']=0
                        if response.get('model')!=ACTUAL:state['model_identity_failed']=True
                        checkpoint()
                    if response.get('model')!=ACTUAL:raise ValueError('Model identity mismatch')
                    valid=validate_line_review(_parse_json_content(response['choices'][0]['message']['content']),packet)
                    write(folder/'validated-proposals.json',dict(**valid,reviewer='Gemini',requested_model=MODEL,actual_model=ACTUAL))
                    result.update(status='valid_proposal_pending_manual_review',issues=len(valid['issues']));break
                except Exception as error:
                    safe=dict(error_type=type(error).__name__,http_status=getattr(error,'code',None),provider_failure=bool(provider_failure(error)))
                    write(folder/f'attempt-{attempt}.error.json',safe)
                    with lock:
                        if not received:settle_call(state,None)
                        if safe['provider_failure']:
                            state['provider_consecutive_errors']+=1
                            if state['provider_consecutive_errors']>=3:state['provider_unavailable']=True
                        checkpoint()
                    result.update(safe)
        except Exception as error:result['local_error_type']=type(error).__name__
        finally:
            with lock:state['results'].append(result);checkpoint()
    with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(review,tasks))
    valid=sum(r['status']=='valid_proposal_pending_manual_review' for r in state['results'])
    state.update(valid_pages=valid,blocked_pages=[dict(doc_id=r['doc_id'],page=r['page']) for r in state['results'] if r['status']=='blocked'])
    state['gate']=('STOP_MODEL_IDENTITY' if state.get('model_identity_failed') else 'STOP_PROVIDER_UNAVAILABLE_QUOTA_NOT_PROVEN' if state.get('provider_unavailable') else 'STOP_REVIEW_WAVE_BUDGET' if state.get('budget_exhausted') else 'PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW' if valid==37 else 'STOP_NOT_MET_LINE_PROTOCOL')
    checkpoint()
    return state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['selection','prior-checkpoint','output']:parser.add_argument('--'+name,type=Path,required=True)
    for name in ['selection-sha256','prior-sha256']:parser.add_argument('--'+name,required=True)
    parser.add_argument('--execute',action='store_true')
    a=parser.parse_args();result=run(a.selection,a.selection_sha256,a.prior_checkpoint,a.prior_sha256,a.output,execute=a.execute)
    print(json.dumps(result))


if __name__=='__main__':main()
