"""Exact span candidate for mixed TT65 chunk; does not alter base text/index."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def build(chunk, design):
    text = chunk['text']
    preimage = design['preimage']
    if chunk['chunk_id'] != preimage['chunk_id'] or hashlib.sha256(text.encode()).hexdigest() != preimage['text_sha256']:
        raise ValueError('Chunk preimage differs')
    split = design['split_boundary']['offset_codepoints']
    left, right = design['children']
    right_body = right['text']
    heading = design['split_boundary'].get('new_source_heading_required')
    if heading and right_body.startswith(heading + '\n'):
        right_body = right_body[len(heading)+1:]
    if text[:split] != left['text'] or text[split:] != '\n\n' + right_body:
        raise ValueError('Span boundary differs')
    spans = [dict(start=0,end=split,provision=left['provision'],text=left['text']),
             dict(start=split+2,end=len(text),provision=right['provision'],text=right_body)]
    reconstructed = spans[0]['text'] + '\n\n' + spans[1]['text']
    return {'schema':'source-verified-span-overlay-v1','old_chunk_id':chunk['chunk_id'],
        'spans':spans,'separator':'\n\n','source_heading':design['split_boundary'].get('new_source_heading_required'),
        'reconstructed_text_sha256':hashlib.sha256(reconstructed.encode()).hexdigest(),
        'current_law_admitted':False,'live_runtime_changed':False,
        'note':'Each span requires separate citation/provision temporal evidence; original chunk stays unchanged.'}


def main():
    directory=ROOT/'reports/current-law-v1'
    design=json.loads((directory/'tt65-clause4-metadata-repair-design.json').read_text(encoding='utf-8'))
    corpus=ROOT/design['preimage']['corpus_path']
    if hashlib.sha256(corpus.read_bytes()).hexdigest()!=design['preimage']['corpus_sha256']:
        raise ValueError('Corpus pin differs')
    pdf=ROOT/design['source']['pdf']
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!=design['source']['sha256']:
        raise ValueError('Source hash differs')
    rows=[json.loads(line) for line in corpus.read_text(encoding='utf-8').splitlines() if line.strip()]
    chunk=next(row for row in rows if row['chunk_id']==design['preimage']['chunk_id'])
    overlay=build(chunk,design)
    (directory/'tt65-span-overlay-candidate.json').write_text(json.dumps(overlay,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'spans':2,'body_changes':0,'promoted':False}))


if __name__=='__main__':
    main()
