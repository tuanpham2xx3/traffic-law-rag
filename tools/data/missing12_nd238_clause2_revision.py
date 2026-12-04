"""Restore the visually confirmed amendment item lost at the page2 boundary."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,load_jsonl,sha_bytes,write_stage
from tools.data.all33_wave_authoring_preflight import _verify_stage_manifest
from tools.data.missing12_relation_scopes import root_headings,extract_root_bound_units


def restore(text):
    anchor='"l) Buộc cung cấp, cập nhật, truyền dẫn, lưu trữ, quản lý thông tin'
    insert='2. Sửa đổi, bổ sung điểm l như sau:\r\n\r\n'
    if text.count(anchor)!=1 or insert.strip() in text:raise ValueError('missing_item_anchor_changed')
    start=text.index(anchor)
    return text[:start]+insert+text[start:],start,insert


def main():
    prior=ROOT/'reports/missing12-source-corrections-v1/ND-238-2026'
    errors=_verify_stage_manifest(prior)
    if errors:raise ValueError(errors)
    source=prior/'ND-238-2026.md';old=source.read_bytes();text=old.decode('utf-8-sig')
    revised,offset,insert=restore(text);data=revised.encode()
    if revised[:offset]+revised[offset+len(insert):]!=text:raise ValueError('extra_body_change')
    row=dict(load_jsonl(prior/'source-registry-overlay.jsonl')[0])
    pdf=ROOT/'data/laws/unified37/v1'/row['pdf_bindings'][0]['path']
    image=ROOT/'tmp/pdfs/missing12-review/ND238-page2.png'
    if sha_bytes(pdf.read_bytes())!=row['pdf_bindings'][0]['sha256']:raise ValueError('pdf_changed')
    out=ROOT/'reports/missing12-source-corrections-v2/ND-238-2026'
    if out.exists():raise ValueError('immutable_output_exists')
    row.update(source_id='ND-238-2026::item2-and-semicolon-restored-v2',
               markdown_path=str((out/'ND-238-2026.md').resolve()),markdown_sha256=sha_bytes(data))
    headings=root_headings(revised);units=extract_root_bound_units(row,revised,headings)
    if [h.group('number') for h in headings]!=[str(i) for i in range(1,22)]:raise ValueError('outer_article_sequence_changed')
    if any(revised[u['char_start']:u['char_end']]!=u['raw_quote'] for u in units):raise ValueError('new_unit_offsets_invalid')
    matched=[u for u in units if u.get('article')=='1' and u.get('clause')=='2']
    if len(matched)!=1 or '"l) Buộc cung cấp' not in matched[0]['raw_quote']:
        raise ValueError('new_item2_not_separate')
    scopes=[]
    for i,h in enumerate(headings):
        end=headings[i+1].start() if i+1<len(headings) else len(revised)
        scopes.append(dict(scope_id=row['source_id']+'::outer_article_'+h.group('number'),
            instrument_id=row['instrument_id'],source_id=row['source_id'],source_md=row['markdown_path'],
            source_sha256=row['markdown_sha256'],source_char_start=h.start(),source_char_end=end,
            source_quote_sha256=sha_bytes(revised[h.start():end].encode()),outer_article=h.group('number'),
            outer_heading=h.group(),exact_source_scope=revised[h.start():end],authoring_authorized=False))
    receipt=dict(operation='insert_missing_amendment_item_heading_only',previous_source_sha256=sha_bytes(old),
        revised_source_sha256=sha_bytes(data),decoded_char_offset=offset,inserted_text=insert,
        physical_pdf_page=2,pdf_sha256=sha_bytes(pdf.read_bytes()),image_sha256=sha_bytes(image.read_bytes()),
        visual_reviewer='Codex /root',review_kind='self_review',prior_semicolon_correction_preserved=True,
        previous_offsets_reused=False,original_source_modified=False,authoring_authorized=False)
    write_stage(out,{'correction-receipt.json':receipt,'answer-units.jsonl':units,
                     'source-scopes.jsonl':scopes,'source-registry-overlay.jsonl':[row]},
        schema='nd238-amendment-item2-restoration-v2',inputs=[prior/'manifest.json',source,pdf,image,Path(__file__)],passed=False)
    (out/'ND-238-2026.md').write_bytes(data)
    manifest=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    manifest['files'].append(dict(path='ND-238-2026.md',sha256=sha_bytes(data),size_bytes=len(data)))
    (out/'manifest.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(dict(source_units=len(units),outer_articles=len(scopes),item2_separately_bound=True,
                         source_span_errors=0,authoring_authorized=0)))


if __name__=='__main__':main()
