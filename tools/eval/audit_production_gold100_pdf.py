"""Pin real PDF bytes/page ranges for Gold100; never infer legal approval."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
import httpx
import fitz
from tools.eval.audit_live_citations_pdf import _resolve,metadata_failures

def main():
    p=argparse.ArgumentParser();p.add_argument('--draft-dir',type=Path,required=True);a=p.parse_args();root=a.draft_dir
    target=root/'pdf-source-audit.json'
    if target.exists():raise ValueError('immutable_pdf_audit')
    rows=json.loads((root/'source-selection.json').read_text(encoding='utf-8'))[:80]
    ids=[r['source']['chunk_id'] for r in rows];documents={};out=[]
    cache=root/'pdfs';cache.mkdir(exist_ok=True)
    with httpx.Client(timeout=45,follow_redirects=True) as client:
        resolved,missing=_resolve(client,'https://apipl.tuanpq.com',ids)
        for row in rows:
            source=row['source'];detail=resolved.get(source['chunk_id']);errors=[]
            record={'id':row['id'],'citation_id':source['chunk_id'],'visual_review':'pending'}
            if not detail:errors.append('unresolved');record['errors']=errors;out.append(record);continue
            errors.extend(metadata_failures(source['chunk_id'],detail));url=detail.get('pdf_url','')
            if urlsplit(url).hostname!='pdf.tuanpq.com':errors.append('unexpected_pdf_origin');record['errors']=errors;out.append(record);continue
            if url not in documents:
                response=client.get(url);response.raise_for_status();raw=response.content
                if not raw.startswith(b'%PDF-'):raise ValueError('pdf_magic')
                digest=hashlib.sha256(raw).hexdigest();file=cache/(digest+'.pdf')
                if not file.exists():file.write_bytes(raw)
                document=fitz.open(stream=raw,filetype='pdf');documents[url]=(document,digest,file)
            document,digest,file=documents[url]
            start,end=source['page_start'],source['page_end']
            if not 1<=start<=end<=len(document):errors.append('source_page_bounds')
            if detail.get('page_start')!=start:errors.append('resolver_page_mismatch')
            page_text='\n'.join(document[i].get_text() for i in range(start-1,min(end,len(document)))) if not errors else ''
            record.update(pdf_url=url,pdf_page_url=url+'#page='+str(start),pdf_sha256=digest,pdf_file=str(file),page_start=start,page_end=end,page_count=len(document),source_text_sha256=source['text_sha256'],extracted_pdf_text=page_text,text_layer_present=bool(page_text.strip()),errors=errors)
            out.append(record)
        for document,_,_ in documents.values():document.close()
    data={'rows':out,'documents':len(documents),'resolved':len(resolved),'missing':missing,'bounds_metadata_failures':sum(bool(r['errors']) for r in out),'legal_or_visual_approval':False}
    with target.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps({k:v for k,v in data.items() if k!='rows'}))

if __name__=='__main__':main()
