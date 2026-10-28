"""Bounded OCR image-review wave; each completed document has its own checkpoint.

Run from the repo root. Credentials stay in process memory. Failure stops this
wave with its artifacts intact; it never changes production or train data.
"""
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1')
OUTPUT=BASE/'review-wave-v1'
JOBS=[('nd156','ND-156-2024','nd-156-2024','156-nd.signed.pdf'),
      ('tt73','TT-73-2024-BCA','tt-73-2024-bca','73-bca.pdf'),
      ('nd67','ND-67-2023','nd-67-2023','67-cp.signed.pdf')]


def main():
    if OUTPUT.exists():
        raise FileExistsError('Create-only wave; resume requires a new revision with prior budget carried.')
    OUTPUT.mkdir(parents=True)
    state=dict(gate='RUNNING',started=datetime.now(timezone.utc).isoformat(),
               request_limit=300,token_reservation_limit=3000000,reserved_requests=0,
               reserved_tokens=0,jobs=[],train_admitted=0)
    def checkpoint():
        (OUTPUT/'checkpoint.json').write_text(json.dumps(state,indent=2)+'\n',encoding='utf-8')
    checkpoint()
    db=Path(os.environ['APPDATA'])/'9router/db/data.sqlite'
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as connection:
        row=connection.execute('SELECT key FROM apiKeys WHERE isActive=1 LIMIT 1').fetchone()
    if not row:
        state['gate']='STOP_PROVIDER_AUTH_MISSING'
        checkpoint()
        return 1
    env=dict(os.environ,OCR_REVIEW_API_KEY=row[0],OCR_REVIEW_MODEL='ag/gemini-3.8-flash-low',
             OCR_REVIEW_EXPECTED_RESPONSE_MODEL='gemini-3.8-flash-n',OCR_REVIEW_TIMEOUT_SECONDS='180',
             OCR_REVIEW_MAX_RETRIES='0',PYTHONUTF8='1')
    for short,doc_id,source_id,filename in JOBS:
        raw=BASE/'ocr-runs'/f'source-expansion-{short}-v1'
        manifest_path=raw/'run_manifest.json'
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        assert manifest['status']=='complete' and len(manifest['documents'])==1
        doc=manifest['documents'][0]
        pdf=BASE/'S1-discovery-v6/raw'/source_id/filename
        assert doc['doc_id']==doc_id and hashlib.sha256(pdf.read_bytes()).hexdigest()==doc['source_sha256']
        pages=doc['pages']
        assert type(pages) is int and pages>0
        if state['reserved_requests']+pages+1>state['request_limit'] or state['reserved_tokens']+pages*10000>state['token_reservation_limit']:
            state['gate']='STOP_REVIEW_WAVE_BUDGET'
            checkpoint()
            return 1
        state['reserved_requests']+=pages+1
        state['reserved_tokens']+=pages*10000
        run_id=f'source-expansion-{short}-reviewed-v1'
        job=dict(doc_id=doc_id,pages=pages,status='running',raw_manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest(),run_id=run_id)
        state['jobs'].append(job)
        checkpoint()
        command=[sys.executable,'-m','traffic_corpus.ingestion.ocr_v2','--pdf',str(pdf),'--doc-id',doc_id,
                 '--run-id',run_id,'--runs-root',str(BASE/'ocr-runs'),'--reuse-raw-dir',str(raw),
                 '--gemini-review','--review-workers','3','--dpi','160']
        print(json.dumps(dict(start=doc_id,pages=pages)),flush=True)
        try:
            with (OUTPUT/f'{short}.log').open('w',encoding='utf-8') as log:
                result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT,
                                      timeout=max(900,pages*180//3+600))
            job['exit_code']=result.returncode
        except subprocess.TimeoutExpired:
            job['exit_code']=-1
        reviewed=BASE/'ocr-runs'/run_id
        run_path=reviewed/'run_manifest.json'
        job['review_manifest']=str(run_path)
        if job['exit_code']!=0:
            job['status']='failed'
            state['gate']='STOP_REVIEW_WAVE_INCOMPLETE'
            checkpoint()
            print(json.dumps(state),flush=True)
            return 1
        completed=json.loads(run_path.read_text(encoding='utf-8'))
        assert completed['status']=='complete' and completed['reviewed_pages']==pages
        job['status']='reviewed_not_clean_certified'
        job['usage']=completed['documents'][0].get('usage',{})
        job['review_manifest_sha256']=hashlib.sha256(run_path.read_bytes()).hexdigest()
        draft=OUTPUT/(short+'-draft')
        with (OUTPUT/f'{short}-patches.log').open('w',encoding='utf-8') as log:
            patched=subprocess.run([sys.executable,'-m','tools.data.source_ocr_patches','--raw-run',str(reviewed),
                                    '--reviewed-run',str(reviewed),'--output',str(draft)],stdout=log,stderr=subprocess.STDOUT)
        job['draft_exit_code']=patched.returncode
        if patched.returncode!=0:
            state['gate']='STOP_REVIEW_PACKET_MISMATCH'
            checkpoint()
            return 1
        job['draft_manifest']=str(draft/'manifest.json')
        checkpoint()
        print(json.dumps(dict(completed=doc_id,usage=job['usage'])),flush=True)
    state['gate']='PASS_IMAGE_REVIEW_WAVE_PENDING_SOURCE_CLEANUP'
    state['finished']=datetime.now(timezone.utc).isoformat()
    checkpoint()
    print(json.dumps(state),flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
