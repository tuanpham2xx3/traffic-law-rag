"""Re-extract exact R2 scopes after the PDF-verified Article5 restoration."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,write_stage,sha_bytes
from tools.data.missing12_relation_scopes import root_headings,extract_root_bound_units


def main():
    correction=ROOT/'reports/missing12-source-corrections-v1/TT-105-2026-BCA'
    path=correction/'TT-105-2026-BCA.md';data=path.read_bytes();text=data.decode('utf-8-sig')
    receipt=json.loads((correction/'correction-receipt.json').read_text(encoding='utf-8'))
    if sha_bytes(data)!=receipt['new_source_sha256']:raise ValueError('source_revision_changed')
    reg=load_jsonl(ROOT/'reports/all33-coverage-v2/01-registry/source-files.jsonl')
    source=dict(next(r for r in reg if r['instrument_id']=='TT-105-2026-BCA'))
    source.update(source_id='TT-105-2026-BCA::heading-restored-v1',markdown_path=str(path.resolve()),markdown_sha256=sha_bytes(data))
    hs=root_headings(text);units=extract_root_bound_units(source,text,hs);scopes=[]
    for i,h in enumerate(hs):
        end=hs[i+1].start() if i+1<len(hs) else len(text);quote=text[h.start():end]
        scopes.append({'scope_id':source['source_id']+'::outer_article_'+h.group('number'),'source_id':source['source_id'],
                       'instrument_id':source['instrument_id'],'source_md':source['markdown_path'],
                       'source_sha256':source['markdown_sha256'],'source_char_start':h.start(),'source_char_end':end,
                       'source_quote_sha256':sha_bytes(quote.encode()),'outer_article':h.group('number'),
                       'outer_heading':h.group(),'exact_source_scope':quote,'semantic_reviewed':False,'authoring_authorized':False})
    write_stage(ROOT/'reports/missing12-tt105-scopes-v2',{'source-scopes.jsonl':scopes,'answer-units.jsonl':units,
                'source-registry-overlay.jsonl':[source],'summary.json':{'gate':'SOURCE_REVISION_REEXTRACTED_REVIEW_PENDING',
                'root_articles':len(scopes),'units':len(units),'source_span_errors':sum(text[u['char_start']:u['char_end']]!=u['raw_quote'] for u in units),
                'authoring_authorized':0,'train_admissions':0}},schema='tt105-heading-restored-scope-revision-v2',
                inputs=[correction/'manifest.json',path,Path(__file__)],passed=False)
    print('7 root articles; exact new source scopes and unit offsets written; authoring not authorized')


if __name__=='__main__':main()
