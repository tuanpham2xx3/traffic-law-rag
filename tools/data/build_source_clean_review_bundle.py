"""Combine only source-checked pilot drafts into one manual review queue."""
import hashlib
import json
from pathlib import Path
from scripts.build_source_ocr_review_html import build_payload, HTML_TEMPLATE
from scripts.build_source_ocr_review_html import _frontmatter_and_body


def validate_source_pdf(markdown: Path, expected_sha: str) -> dict:
    metadata,_=_frontmatter_and_body(markdown.read_text(encoding='utf-8'))
    pdf=Path(metadata.get('source_pdf') or '')
    if (metadata.get('source_sha256')!=expected_sha or not pdf.is_file()
            or hashlib.sha256(pdf.read_bytes()).hexdigest()!=expected_sha):
        raise ValueError('PDF source identity mismatch')
    return dict(doc_id=metadata['doc_id'],pdf=str(pdf.resolve()),sha256=expected_sha,page_count=metadata['page_count'])


def main():
    root=Path.cwd().resolve()
    base=root/'reports/reranker-balanced-v1/source-expansion-v1'
    output=base/'manual-review-pilot-v2'
    if output.exists():
        raise FileExistsError(output)
    rows=[]
    inputs={}
    bindings=[]
    for folder in ['clean-pilot-nd176-v3','clean-pilot-tt155-v1']:
        parent=base/folder
        manifest_path=parent/'manifest.json'
        manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
        assert manifest['gate']=='READY_FOR_MANUAL_REVIEW_PILOT_ONLY' and manifest['train_admitted']==0
        for filename,expected in manifest['outputs'].items():
            assert hashlib.sha256((parent/filename).read_bytes()).hexdigest()==expected
            if filename.endswith('.md'):
                bindings.append(validate_source_pdf(parent/filename,manifest['source_sha256']))
        inputs[str(manifest_path.relative_to(root))]=hashlib.sha256(manifest_path.read_bytes()).hexdigest()
        rows.extend(json.loads(line) for line in (parent/'review-queue.jsonl').read_text(encoding='utf-8').splitlines())
    assert len(rows)==12 and len({(r['doc_id'],r['page']) for r in rows})==12
    output.mkdir()
    queue=output/'review-queue.jsonl'
    queue.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    manifest=dict(schema_version='source-clean-review-pilot-v1',source_files=2,pages=12,review_queue=12,
                  output_root=str(output),gate='PILOT_PENDING_MANUAL_REVIEW',train_admitted=0,inputs=inputs,pdf_bindings=bindings)
    manifest_path=output/'manifest.json'
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    html=output/'ocr-review.html'
    payload=build_payload(root,queue,manifest_path,html)
    assert len(payload['pages'])==12
    for page in payload['pages'].values():
        assert page['pdf_href'] and page['text'] and type(page['page']) is int and 1<=page['page']<=6
    data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    html.write_text(HTML_TEMPLATE.replace('/*DATA*/',data),encoding='utf-8')
    print(json.dumps(dict(output=str(html),pages=12,source_files=2,train_admitted=0)))


if __name__=='__main__':
    main()
