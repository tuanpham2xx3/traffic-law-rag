"""Restore one PDF-confirmed punctuation mark in an immutable source edition."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage,normalized
from tools.data.missing12_relation_scopes import root_headings,extract_root_bound_units


def correct(text):
    old='"điểm e, điểm g khoản 7,"'
    new='"điểm e, điểm g khoản 7;"'
    if text.count(old)!=1:raise ValueError('punctuation_anchor_not_unique')
    start=text.index(old)
    return text[:start]+new+text[start+len(old):],start,old,new


def main():
    registry=ROOT/'reports/all33-coverage-v2/01-registry/source-files.jsonl'
    row=dict(next(r for r in load_jsonl(registry) if r['instrument_id']=='ND-238-2026'))
    source=ROOT/'data/laws/unified37/v1'/row['markdown_path']
    pdf=ROOT/'data/laws/unified37/v1'/row['pdf_bindings'][0]['path']
    image=ROOT/'tmp/pdfs/missing12-review/ND-238-2026-page13.png'
    target_image=ROOT/'tmp/pdfs/missing12-review/ND-168-2024-page73.png'
    old_data=source.read_bytes();old_text=old_data.decode('utf-8-sig')
    if sha_bytes(old_data)!=row['markdown_sha256'] or sha_bytes(pdf.read_bytes())!=row['pdf_bindings'][0]['sha256']:
        raise ValueError('pinned_source_changed')
    text,start,old,new=correct(old_text);data=text.encode()
    if len(text)!=len(old_text) or sum(a!=b for a,b in zip(text,old_text))!=1:
        raise ValueError('correction_not_one_character')
    out=ROOT/'reports/missing12-source-corrections-v1/ND-238-2026'
    if out.exists():raise ValueError('immutable_output_exists')
    row.update(source_id='ND-238-2026::semicolon-restored-v1',markdown_path=str((out/'ND-238-2026.md').resolve()),markdown_sha256=sha_bytes(data))
    units=extract_root_bound_units(row,text,root_headings(text))
    if any(text[u['char_start']:u['char_end']]!=u['raw_quote'] for u in units):raise ValueError('source_spans_invalid')
    target_units=load_jsonl(ROOT/'reports/all33-coverage-v2-r26-reviewed-extra-facts/02-answer-units/answer-units.jsonl')
    matches=[u for u in target_units if u['instrument_id']=='ND-168-2024' and u.get('article')=='32' and u.get('clause')=='18' and u.get('point')=='đ']
    if len(matches)!=1 or 'điểm e, điểm g khoản 7;' not in normalized(matches[0]['raw_quote']):
        raise ValueError('corrected_anchor_not_target_bound')
    target=matches[0];target_source=ROOT/'data/laws/unified37/v1'/target['source_md']
    target_bytes=target_source.read_bytes()
    if sha_bytes(target_bytes)!=target['source_sha256'] or target_bytes.decode('utf-8-sig')[target['char_start']:target['char_end']]!=target['raw_quote']:
        raise ValueError('target_witness_changed')
    receipt=dict(operation='replace_single_punctuation_from_source_pdf',old_phrase=old,new_phrase=new,
        original_source_sha256=sha_bytes(old_data),new_source_sha256=sha_bytes(data),decoded_char_start=start,
        physical_pdf_page=13,pdf_sha256=sha_bytes(pdf.read_bytes()),visual_reviewer='Codex /root',review_kind='self_review',
        source_page_image_sha256=sha_bytes(image.read_bytes()),target_page_image_sha256=sha_bytes(target_image.read_bytes()),
        observation='ND238 PDF p13 item12 quotes a semicolon after khoản7; ND168 PDF p73 Article32 clause18 pointđ also uses a semicolon.',
        target_unit_id=target['unit_id'],target_quote_sha256=target['quote_sha256'],
        anchor_alignment='EXACT_AFTER_PDF_CONFIRMED_CORRECTION',original_source_modified=False,
        authoring_authorized=False,train_admitted=False)
    write_stage(out,{'correction-receipt.json':receipt,'answer-units.jsonl':units,
                     'source-registry-overlay.jsonl':[row]},schema='nd238-pdf-punctuation-correction-v1',
                inputs=[registry,source,pdf,image,target_image,target_source,Path(__file__)],passed=False)
    (out/'ND-238-2026.md').write_bytes(data)
    manifest=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    manifest['files'].append(dict(path='ND-238-2026.md',sha256=sha_bytes(data),size_bytes=len(data)))
    (out/'manifest.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(receipt,ensure_ascii=True))


if __name__=='__main__':main()
