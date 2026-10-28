"""Recover pagewise without losing valid reviews or resetting the wave budget."""
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from traffic_corpus.ingestion import gemini_ocr_review as api
from traffic_corpus.ingestion.ocr_v2 import _page_png
from tools.data.source_ocr_patches import build_review_draft
from tools.ops.run_source_ocr_review_wave import BASE, JOBS
from tools.ops.ocr_review_budget import reserve_call, settle_call


def main():
    output=BASE/'review-wave-v2'
    if output.exists():
        raise FileExistsError('Create-only revision; preserve the prior checkpoint and budget.')
    prior=BASE/'review-wave-v1/checkpoint.json'
    previous=json.loads(prior.read_text(encoding='utf-8'))
    output.mkdir(parents=True)
    (output/'receipts').mkdir()
    state=dict(gate='RUNNING',prior_checkpoint_sha256=hashlib.sha256(prior.read_bytes()).hexdigest(),
               reserved_requests=previous['reserved_requests'],reserved_tokens=previous['reserved_tokens'],
               request_limit=previous['request_limit'],token_reservation_limit=previous['token_reservation_limit'],
               reported_new_tokens=0,jobs=[],train_admitted=0)
    lock=threading.Lock()
    def checkpoint():
        temporary=output/'checkpoint.tmp'
        temporary.write_text(json.dumps(state,indent=2)+'\n',encoding='utf-8')
        temporary.replace(output/'checkpoint.json')
    checkpoint()
    with sqlite3.connect((Path(os.environ['APPDATA'])/'9router/db/data.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        key=db.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()[0]
    base_request=api._json_request
    def recorded_request(url,**kwargs):
        if kwargs.get('payload') is None:
            return base_request(url,**kwargs)
        with lock:
            reserve_call(state)
            checkpoint()
        receipt=output/'receipts'/uuid.uuid4().hex
        packet=kwargs['payload']
        receipt.with_suffix('.packet.json').write_text(json.dumps(packet,ensure_ascii=False),encoding='utf-8')
        try:
            response=base_request(url,**kwargs)
        except Exception as error:
            receipt.with_suffix('.error.json').write_text(json.dumps(dict(type=type(error).__name__,message=str(error))),encoding='utf-8')
            raise
        receipt.with_suffix('.response.json').write_text(json.dumps(response,ensure_ascii=False),encoding='utf-8')
        tokens=(response.get('usage') or {}).get('total_tokens')
        with lock:
            settle_call(state,tokens)
            checkpoint()
        return response
    api._json_request=recorded_request
    config=api.ReviewerConfig(api_key=key,model='ag/gemini-3.8-flash-low',
                              expected_response_model='gemini-3.8-flash-n',timeout_seconds=180,max_retries=0)
    reviewer=api.NineRouterOcrReviewer(config)
    any_missing=False
    for short,doc_id,source_id,filename in JOBS:
        raw=BASE/'ocr-runs'/f'source-expansion-{short}-v1'
        original_manifest=json.loads((raw/'run_manifest.json').read_text(encoding='utf-8'))
        doc=original_manifest['documents'][0]
        pdf=BASE/'S1-discovery-v6/raw'/source_id/filename
        assert hashlib.sha256(pdf.read_bytes()).hexdigest()==doc['source_sha256']
        assert doc['doc_id']==doc_id and type(doc['pages']) is int
        prepared=(BASE/'ocr-runs/source-expansion-nd156-reviewed-v1/raw_candidates'/doc_id) if short=='nd156' else raw/'raw_candidates'/doc_id
        paths=sorted(prepared.glob('*.json'))
        pages=[json.loads(p.read_text(encoding='utf-8')) for p in paths]
        assert all(type(p['page']) is int and p['doc_id']==doc_id for p in pages)
        assert [p['page'] for p in pages]==list(range(1,doc['pages']+1))
        run=output/doc_id
        (run/'raw_candidates'/doc_id).mkdir(parents=True)
        for p in paths:
            shutil.copy2(p,run/'raw_candidates'/doc_id/p.name)
        job=dict(doc_id=doc_id,pages=doc['pages'],status='running',source_sha256=doc['source_sha256'],
                 prepared_inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        state['jobs'].append(job)
        checkpoint()
        reviews,errors=[],[]
        def review(page):
            try:
                image=_page_png(pdf,page['page'],dpi=160)
                return reviewer.review_page(doc_id=doc_id,page=page['page'],text=page['text'],
                                            extract_method=page['method'],deterministic_findings=page.get('deterministic_findings',[]),image_png=image)
            except Exception as error:
                return dict(doc_id=doc_id,page=page['page'],error_type=type(error).__name__,error=str(error))
        with ThreadPoolExecutor(max_workers=3) as executor:
            for result in executor.map(review,pages):
                (errors if result.get('error') else reviews).append(result)
        for filename,rows in [('gemini_reviews.jsonl',reviews),('rejected_responses.jsonl',errors)]:
            (run/filename).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
        manifest=dict(status='complete' if not errors else 'incomplete',documents=[dict(doc,reviewed_pages=len(reviews))],
                      pages=len(pages),reviewed_pages=len(reviews),review_model=config.model,
                      expected_response_model=config.expected_response_model,paddle_config={'dpi':160},
                      raw_parent=str(raw),prepared_parent=str(prepared),request_receipts=str(output/'receipts'))
        (run/'run_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        job.update(status=manifest['status'],reviewed_pages=len(reviews),failed_pages=[r['page'] for r in errors],
                   cache_hits=sum(r.get('cache_hit') is True for r in reviews))
        if errors:
            any_missing=True
        else:
            job['draft']=build_review_draft(run,run,output/(doc_id+'-draft'))
        checkpoint()
        print(json.dumps({k:job[k] for k in ['doc_id','status','reviewed_pages','failed_pages','cache_hits']}),flush=True)
    state['gate']=('STOP_REVIEW_WAVE_BUDGET' if state.get('budget_exhausted') else
                   'STOP_NOT_MET_PAGE_REVIEW_COVERAGE' if any_missing else 'PASS_IMAGE_REVIEW_WAVE_PENDING_SOURCE_CLEANUP')
    checkpoint()
    print(json.dumps(state),flush=True)


if __name__=='__main__':
    main()
