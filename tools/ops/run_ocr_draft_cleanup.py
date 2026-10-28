"""Bounded image cleanup of selected current drafts, never raw-OCR admission.

The packet text is the CURRENT DRAFT. Original raw text is retained separately;
these receipts must not be passed to the raw-only line overlay adapter.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz

from tools.data.overlay_ocr_review_drafts import load_drafts, verify_file
from tools.ops.ocr_review_budget import reserve_call, settle_call
from tools.ops.run_remaining_source_ocr_wave import atomic_checkpoint, digest, read, provider_failure, resume_budget
from traffic_corpus.ingestion.gemini_ocr_review import _json_request, _parse_json_content
from traffic_corpus.ingestion.line_ocr_review import make_packet, prompt_for_packet, validate_line_review
from traffic_corpus.ingestion.ocr_v2 import _page_png

MODEL = 'ag/gemini-3.8-flash-low'
ACTUAL = 'gemini-3.8-flash-n'
SCHEMA = 'ocr-current-draft-cleanup-v1'
DEFAULT_PROMPT_VERSION = 'ocr-line-review-vi-v3'
NUMERIC_ONLY = {'ledger_numeric_protected_edit', 'numeric_protected_edit_requires_source_review'}


def text_sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def load_selection(path, expected_sha):
    verify_file(path, expected_sha)
    selection = read(path)
    if selection.get('schema_version') != 'ocr-draft-cleanup-selection-v1':
        raise ValueError('Wrong cleanup selection contract')
    roots, selected = selection.get('roots'), selection.get('pages')
    if type(roots) is not list or not roots or type(selected) is not list or not selected:
        raise ValueError('Pinned roots and selected pages required')
    inputs = {str(Path(path).resolve()): expected_sha}
    for pin, sha in selection.get('inputs', {}).items():
        verify_file(pin, sha); inputs[str(Path(pin).resolve())] = sha
    rows = {}
    for spec in roots:
        root = Path(spec['root']).resolve()
        manifest, docs = load_drafts(root, spec['manifest_sha256'])
        inputs[str(root/'manifest.json')] = spec['manifest_sha256']
        for name, sha in manifest['outputs'].items(): inputs[str(root/name)] = sha
        inputs.update(manifest['inputs'])
        for doc, pages in docs.items():
            if doc in rows: raise ValueError('Duplicate source document')
            rows[doc] = (root, pages)
    # Audits are explicit evidence for heuristic-selected pages; numeric-only
    # findings do not make a page eligible for another provider call.
    flag_index = {}
    allowed_sources={str((root/doc/name).resolve()):(doc,len(pages))
        for doc,(root,pages) in rows.items() for name in ('review-draft.md','page-ledger.jsonl')}
    for pin in selection.get('finding_files', []):
        p = verify_file(pin['path'], pin['sha256']).resolve()
        inputs[str(p)] = pin['sha256']
        for line in p.read_text(encoding='utf-8').splitlines():
            flag = json.loads(line)
            if flag.get('reason') in NUMERIC_ONLY: continue
            if type(flag.get('page')) is not int: continue
            source = Path(flag['source']).resolve()
            if str(source) not in allowed_sources:raise ValueError('Finding source is outside pinned drafts')
            doc,page_count=allowed_sources[str(source)]
            if not 1<=flag['page']<=page_count or flag.get('doc_id',doc)!=doc:
                raise ValueError('Finding page/document mismatch')
            flag_index.setdefault((doc, flag['page']), set()).add(flag['reason'])
    tasks, seen = [], set()
    for chosen in selected:
        doc, page, reasons = chosen.get('doc_id'), chosen.get('page'), chosen.get('reasons')
        if type(doc) is not str or type(page) is not int or type(reasons) is not list or not reasons or any(type(r) is not str for r in reasons):
            raise ValueError('Invalid selected page/reasons')
        if (doc, page) in seen or doc not in rows or not 1 <= page <= len(rows[doc][1]):
            raise ValueError('Duplicate or absent selected page')
        seen.add((doc, page)); root, pages = rows[doc]; row = pages[page-1]
        unresolved = row.get('unresolved')
        if type(unresolved) is not int or unresolved < 0: raise ValueError('Invalid unresolved count')
        actual = set(flag_index.get((doc, page), set()))
        if unresolved or str(row.get('status', '')).startswith('blocked'):
            actual.add('unresolved_or_blocked')
        if not set(reasons) <= actual or not set(reasons)-NUMERIC_ONLY:
            raise ValueError('Selection is not supported by non-numeric findings/current unresolved state')
        pdf = verify_file(row['source_pdf'], row['source_sha256'])
        with fitz.open(pdf) as physical:
            if len(physical) != len(pages): raise ValueError('Physical PDF page count mismatch')
        md=root/doc/'review-draft.md';ledger=root/doc/'page-ledger.jsonl'
        tasks.append(dict(doc_id=doc, page=page, source_pdf=str(pdf.resolve()), source_sha256=row['source_sha256'],
            root=str(root), root_manifest_sha256=digest(root/'manifest.json'), current_draft_text=row['text'],
            draft_path=str(md),draft_sha256=digest(md),page_ledger_path=str(ledger),page_ledger_sha256=digest(ledger),
            current_draft_sha256=text_sha(row['text']), original_raw_text=row['raw_text'],
            original_raw_sha256=text_sha(row['raw_text']), reasons=sorted(set(reasons))))
    return tasks, inputs


def prior_state(path, expected_sha):
    verify_file(path, expected_sha); prior = read(path)
    if prior.get('gate') not in ('PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW', 'STOP_NOT_MET_LINE_PROTOCOL',
        'PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW','STOP_NOT_MET_CLEANUP_PROTOCOL','STOP_TRANCHE_LIMIT'):
        raise ValueError('Final prior protocol checkpoint required')
    if prior.get('request_limit') != 1500 or prior.get('token_reservation_limit') != 15000000:
        raise ValueError('Cumulative budget contract mismatch')
    for key in ('reserved_requests', 'reserved_tokens'):
        if type(prior.get(key)) is not int or prior[key] < 0: raise ValueError('Invalid prior counters')
    carried = resume_budget(Path(path).parent, prior)
    if carried.get('provider_unavailable') or carried.get('model_identity_failed') or prior.get('budget_exhausted'):
        raise ValueError('Prior provider/model/budget is blocked')
    return prior, carried


def validate_task(task):
    verify_file(Path(task['root'])/'manifest.json', task['root_manifest_sha256'])
    verify_file(task['source_pdf'], task['source_sha256'])
    verify_file(task['draft_path'],task['draft_sha256'])
    verify_file(task['page_ledger_path'],task['page_ledger_sha256'])
    for name in ('current_draft', 'original_raw'):
        if text_sha(task[name+'_text']) != task[name+'_sha256']:
            raise ValueError('Cleanup text binding mismatch')


def build_page_result(task, packet, response):
    validate_task(task)
    if packet['text'] != task['current_draft_text'] or packet['source_pdf_sha256'] != task['source_sha256']:
        raise ValueError('Packet is not bound to the current draft')
    if response.get('model') != ACTUAL: raise ValueError('Model identity mismatch')
    valid = validate_line_review(_parse_json_content(response['choices'][0]['message']['content']), packet)
    if valid['doc_id'] != task['doc_id'] or valid['page'] != task['page']:
        raise ValueError('Cleanup page identity mismatch')
    text = task['current_draft_text']; issues = []
    for issue in sorted(valid['issues'], key=lambda i:i['start'], reverse=True):
        if text[issue['start']:issue['end']] != issue['original']: raise ValueError('Current draft span mismatch')
        apply = valid['verdict'] != 'uncertain' and issue['confidence'] >= .95
        issues.append(dict(issue, status='applied_to_unapproved_cleanup_draft' if apply else 'unresolved'))
        if apply: text = text[:issue['start']]+issue['replacement']+text[issue['end']:]
    unresolved = sum(i['status'] == 'unresolved' for i in issues)+int(valid['verdict']=='uncertain')
    return dict(schema_version=SCHEMA, **task, packet_id=packet['packet_id'], proposed_text=text,
        packet_prompt_version=packet['prompt_version'],
        proposed_text_sha256=text_sha(text), issues=issues, unresolved=unresolved,
        verdict=valid['verdict'], reviewer='Gemini', requested_model=MODEL, actual_model=ACTUAL,
        packet_text_role='current_draft_not_original_raw', manual_review_required=True,
        train_admitted=0, clean_certified=False, status='blocked_uncertain_or_low_confidence' if unresolved else 'proposal_pending_source_review')


def no_other_worker():
    command = "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python' -and $_.CommandLine -match 'tools.ops.run_(remaining_source_ocr_wave|legacy_source_ocr_revalidation|ocr_draft_cleanup)' } | Select-Object -ExpandProperty ProcessId"
    value = subprocess.run(['powershell','-NoProfile','-Command',command],capture_output=True,text=True,check=True)
    if any(int(x)!=os.getpid() for x in value.stdout.splitlines() if x.strip().isdigit()):
        raise ValueError('Another OCR provider worker is active')


def cached_result(folder,task,packet):
    """Fresh raw-response validation; old result flags are never trusted."""
    if not folder.exists():return None
    binding=folder/'draft-binding.json';source=folder/'source-packet.json'
    if not binding.exists() or not source.exists():return None
    if json.dumps(read(binding),sort_keys=True)!=json.dumps(task,sort_keys=True):return None
    if json.dumps(read(source),sort_keys=True)!=json.dumps(packet,sort_keys=True):return None
    from traffic_corpus.ingestion.gemini_ocr_review import OcrReviewError
    for path in sorted(list(folder.glob('attempt-*.response.json'))+[folder/'cache.response.json'],reverse=True):
        if not path.is_file():continue
        try:
            response=read(path);result=build_page_result(task,packet,response)
            result['cache_provenance']=dict(response_path=str(path.resolve()),response_sha256=digest(path),
                binding_sha256=digest(binding),packet_sha256=digest(source))
            return result,response
        except (OcrReviewError,ValueError,KeyError,TypeError,IndexError):continue
    return None


def run(selection, selection_sha, prior_path, prior_sha, output, *, execute=False,max_new_requests=None,resume_from=None,
        prompt_version=DEFAULT_PROMPT_VERSION):
    selection, prior_path, output = map(lambda p:Path(p).resolve(), (selection, prior_path, output))
    tasks, inputs = load_selection(selection, selection_sha)
    prior, carried = prior_state(prior_path, prior_sha)
    if prompt_version not in ('ocr-line-review-vi-v2','ocr-line-review-vi-v3'):
        raise ValueError('Unsupported cleanup prompt revision')
    if max_new_requests is not None and (type(max_new_requests) is not int or max_new_requests<1):
        raise ValueError('Positive tranche request limit required')
    resume=Path(resume_from).resolve() if resume_from else None
    if resume and resume!=prior_path.parent:raise ValueError('Resume must match pinned prior checkpoint directory')
    inputs[str(prior_path)] = prior_sha
    if output.exists() or any(Path(p).is_relative_to(output) for p in inputs) or any(output.is_relative_to(Path(t['root'])) for t in tasks):
        raise ValueError('Cleanup output must be a separate new revision')
    summary = dict(schema_version=SCHEMA, prompt_version=prompt_version,gate='PREFLIGHT_ONLY_NO_API', pages=len(tasks), inputs=inputs,
        prior_gate=prior['gate'], prior_blocked_pages=prior.get('blocked_pages', []),
        **carried, aggregate_gate='BLOCKED_PENDING_SOURCE_REVIEW', manual_review_required=True,train_admitted=0,clean_certified=False)
    if not execute: return summary
    no_other_worker()
    for path, sha in inputs.items(): verify_file(path, sha)
    with sqlite3.connect((Path(os.environ['APPDATA'])/'9router/db/data.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        row = db.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()
    if not row: raise ValueError('Provider auth missing')
    api_key = row[0]; output.mkdir(parents=True,exist_ok=False)
    state = dict(summary, gate='RUNNING', request_limit=1500,token_reservation_limit=15000000,
        starting_reserved_requests=carried['reserved_requests'],starting_reserved_tokens=carried['reserved_tokens'],
        reported_new_tokens=prior.get('reported_new_tokens',0),execution_pid=os.getpid(),results=[],max_new_requests=max_new_requests)
    lock=threading.Lock()
    def checkpoint(): atomic_checkpoint(output/'checkpoint.json',state)
    def write(path,data): path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    checkpoint()
    def review(task):
        result=dict(doc_id=task['doc_id'],page=task['page'],status='blocked',attempt=0)
        try:
            validate_task(task)
            packet=make_packet(task['doc_id'],task['page'],task['current_draft_text'],_page_png(Path(task['source_pdf']),task['page'],dpi=160),task['source_sha256'],prompt_version=prompt_version)
            folder=output/task['doc_id']/f"p{task['page']:04d}";folder.mkdir(parents=True,exist_ok=False)
            write(folder/'draft-binding.json',task);write(folder/'source-packet.json',packet)
            cached=cached_result(resume/task['doc_id']/f"p{task['page']:04d}",task,packet) if resume else None
            if cached:
                page_result,response=cached;write(folder/'cache.response.json',response);write(folder/'page-result.json',page_result)
                result.update(status=page_result['status'],unresolved=page_result['unresolved'],cache_revalidated=True)
                return
            for attempt in range(1,3):
                with lock:
                    if any(state.get(k) for k in ('provider_unavailable','model_identity_failed','budget_exhausted')): break
                    if max_new_requests is not None and state['reserved_requests']-state['starting_reserved_requests']>=max_new_requests:
                        state['tranche_limit_reached']=True;break
                    reserve_call(state);checkpoint()
                result['attempt']=attempt
                payload=dict(model=MODEL,stream=False,temperature=0,max_tokens=6000,response_format={'type':'json_object'},messages=[dict(role='user',content=[dict(type='text',text=prompt_for_packet(packet)),dict(type='image_url',image_url={'url':'data:image/png;base64,'+packet['image_png_base64']})])])
                write(folder/f'attempt-{attempt}.request.json',payload);received=False
                try:
                    response=_json_request('http://127.0.0.1:20128/v1/chat/completions',method='POST',payload=payload,api_key=api_key,timeout=180)
                    received=True;write(folder/f'attempt-{attempt}.response.json',response)
                    with lock:
                        settle_call(state,(response.get('usage') or {}).get('total_tokens'));state['provider_consecutive_errors']=0
                        if response.get('model')!=ACTUAL: state['model_identity_failed']=True
                        checkpoint()
                    page_result=build_page_result(task,packet,response);write(folder/'page-result.json',page_result)
                    result.update(status=page_result['status'],unresolved=page_result['unresolved']);break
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
    state['valid_pages']=sum(r['status']=='proposal_pending_source_review' for r in state['results'])
    state['blocked_pages']=[dict(doc_id=r['doc_id'],page=r['page']) for r in state['results'] if r['status']!='proposal_pending_source_review']
    state['gate']=('STOP_MODEL_IDENTITY' if state.get('model_identity_failed') else 'STOP_PROVIDER_UNAVAILABLE_QUOTA_NOT_PROVEN' if state.get('provider_unavailable') else 'STOP_REVIEW_WAVE_BUDGET' if state.get('budget_exhausted') else 'STOP_TRANCHE_LIMIT' if state.get('tranche_limit_reached') else 'PASS_CLEANUP_PROPOSALS_PENDING_SOURCE_REVIEW' if state['valid_pages']==len(tasks) else 'STOP_NOT_MET_CLEANUP_PROTOCOL')
    checkpoint();return state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('selection','prior-checkpoint','output'):parser.add_argument('--'+name,type=Path,required=True)
    for name in ('selection-sha256','prior-sha256'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--max-new-requests',type=int);parser.add_argument('--resume-from',type=Path)
    parser.add_argument('--prompt-version',choices=('ocr-line-review-vi-v2','ocr-line-review-vi-v3'),default=DEFAULT_PROMPT_VERSION)
    parser.add_argument('--execute',action='store_true');args=parser.parse_args()
    result=run(args.selection,args.selection_sha256,args.prior_checkpoint,args.prior_sha256,args.output,execute=args.execute,
        max_new_requests=args.max_new_requests,resume_from=args.resume_from,prompt_version=args.prompt_version)
    print(json.dumps({k:result.get(k) for k in ('gate','pages','valid_pages','reserved_requests','reserved_tokens')}))


if __name__=='__main__':main()
