"""Bounded line-ID recovery for failed pages only; all outputs are proposals."""
import base64
import hashlib
import json
import os
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from traffic_corpus.ingestion.gemini_ocr_review import _json_request, _parse_json_content
from traffic_corpus.ingestion.line_ocr_review import make_packet, prompt_for_packet, validate_line_review
from traffic_corpus.ingestion.ocr_v2 import _page_png
from tools.ops.ocr_review_budget import reserve_call, settle_call
from tools.ops.run_source_ocr_review_wave import BASE, JOBS


def main():
    output=BASE/'review-wave-v3-line-binding'
    prior=BASE/'review-wave-v2/checkpoint.json'
    previous=json.loads(prior.read_text(encoding='utf-8'))
    if output.exists():
        raise FileExistsError('Create-only recovery revision')
    assert previous['gate']=='STOP_NOT_MET_PAGE_REVIEW_COVERAGE'
    # Reconcile the old running process's receipts before carrying its budget.
    old_prior=json.loads((BASE/'review-wave-v1/checkpoint.json').read_text(encoding='utf-8'))
    charge=old_prior['reserved_tokens']
    for packet_file in (prior.parent/'receipts').glob('*.packet.json'):
        response_file=packet_file.with_name(packet_file.name.replace('.packet.json','.response.json'))
        usage=json.loads(response_file.read_text(encoding='utf-8')).get('usage',{}) if response_file.exists() else {}
        tokens=usage.get('total_tokens')
        charge+=max(10000,tokens) if type(tokens) is int and tokens>=0 else 10000
    state=dict(gate='RUNNING',prior_checkpoint_sha256=hashlib.sha256(prior.read_bytes()).hexdigest(),
               reserved_requests=previous['reserved_requests'],reserved_tokens=max(charge,previous['reserved_tokens']),
               request_limit=previous['request_limit'],token_reservation_limit=previous['token_reservation_limit'],
               reported_new_tokens=0,results=[],train_admitted=0,manual_review_required=True)
    output.mkdir(parents=True)
    lock=threading.Lock()
    def checkpoint():
        tmp=output/'checkpoint.tmp'
        tmp.write_text(json.dumps(state,indent=2)+'\n',encoding='utf-8')
        tmp.replace(output/'checkpoint.json')
    checkpoint()
    with sqlite3.connect((Path(os.environ['APPDATA'])/'9router/db/data.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        key_row=db.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()
    if key_row is None:
        state['gate']='STOP_PROVIDER_AUTH_MISSING'
        checkpoint()
        return 1
    specs={doc:(source,filename) for _,doc,source,filename in JOBS}
    prepared=[]
    for job in previous['jobs']:
        source,filename=specs[job['doc_id']]
        pdf=BASE/'S1-discovery-v6/raw'/source/filename
        assert hashlib.sha256(pdf.read_bytes()).hexdigest()==job['source_sha256']
        for page in job['failed_pages']:
            assert type(page) is int and 1<=page<=job['pages']
            path=next(Path(p) for p in job['prepared_inputs'] if Path(p).name==f'{page:04d}.json')
            assert hashlib.sha256(path.read_bytes()).hexdigest()==job['prepared_inputs'][str(path)]
            row=json.loads(path.read_text(encoding='utf-8'))
            assert row['doc_id']==job['doc_id'] and row['page']==page
            image=_page_png(pdf,page,dpi=160)
            packet=make_packet(job['doc_id'],page,row['text'],image,job['source_sha256'])
            prepared.append(packet)
    assert len(prepared)==23
    def review(packet):
        folder=output/packet['doc_id']/f"p{packet['page']:04d}"
        folder.mkdir(parents=True)
        (folder/'source-packet.json').write_text(json.dumps(packet,ensure_ascii=False),encoding='utf-8')
        result=dict(doc_id=packet['doc_id'],page=packet['page'],packet_id=packet['packet_id'],status='blocked')
        for attempt in range(1,3):
            payload=dict(model='ag/gemini-3.8-flash-low',stream=False,temperature=0,max_tokens=6000,
                         response_format={'type':'json_object'},messages=[{'role':'user','content':[
                             {'type':'text','text':prompt_for_packet(packet)},
                             {'type':'image_url','image_url':{'url':'data:image/png;base64,'+packet['image_png_base64']}}]}])
            try:
                with lock:
                    reserve_call(state)
                    checkpoint()
                (folder/f'attempt-{attempt}.request.json').write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
                response=_json_request('http://127.0.0.1:20128/v1/chat/completions',method='POST',payload=payload,
                                       api_key=key_row[0],timeout=180)
                (folder/f'attempt-{attempt}.response.json').write_text(json.dumps(response,ensure_ascii=False),encoding='utf-8')
                with lock:
                    settle_call(state,(response.get('usage') or {}).get('total_tokens'))
                    checkpoint()
                if response.get('model')!='gemini-3.8-flash-n':
                    raise ValueError('unexpected provider response model')
                parsed=_parse_json_content(response['choices'][0]['message']['content'])
                valid=validate_line_review(parsed,packet)
                record=dict(**valid,reviewer='Gemini',requested_model=payload['model'],actual_model=response['model'],
                            usage=response.get('usage',{}),status='source_review_proposal_not_clean_certified')
                (folder/'validated-proposals.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                result.update(status='valid_proposal_pending_manual_review',attempt=attempt,issues=len(valid['issues']),
                              protected_changes=sum(i['protected_change'] for i in valid['issues']))
                break
            except Exception as error:
                result.update(error_type=type(error).__name__,error=str(error),attempt=attempt)
                (folder/f'attempt-{attempt}.error.json').write_text(json.dumps(dict(type=type(error).__name__,message=str(error))),encoding='utf-8')
                if state.get('budget_exhausted'):
                    break
        with lock:
            state['results'].append(result)
            checkpoint()
        print(json.dumps({k:result[k] for k in ['doc_id','page','status','attempt']}),flush=True)
        return result
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(review,prepared))
    valid=sum(r['status']=='valid_proposal_pending_manual_review' for r in results)
    state.update(gate='STOP_REVIEW_WAVE_BUDGET' if state.get('budget_exhausted') else
                 'PASS_LINE_BINDING_PROPOSALS_PENDING_SOURCE_REVIEW' if valid==len(results) else 'STOP_NOT_MET_LINE_PROTOCOL',
                 valid_pages=valid,total_pages=len(results))
    checkpoint()
    print(json.dumps({k:state[k] for k in ['gate','valid_pages','total_pages','reserved_requests','reserved_tokens']}),flush=True)


if __name__=='__main__':
    main()
