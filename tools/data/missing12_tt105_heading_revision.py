"""Restore one visually verified missing heading into a new source edition."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT,sha_bytes
from tools.data.missing12_relation_scopes import root_headings


def main():
    source=ROOT/'data/laws/unified37/v1/sources/markdown/TT-105-2026-BCA.md'
    pdf=ROOT/'data/laws/unified37/v1/sources/pdfs/d22c0dcb1c215caa02ed9694fcd0e3876a22e1c6d3d8474dda68a4a4a56b20a8.pdf'
    image=ROOT/'tmp/pdfs/missing12-review/TT105-page5.png'
    out=ROOT/'reports/missing12-source-corrections-v1/TT-105-2026-BCA'
    if out.exists():raise ValueError('immutable_output_exists')
    original=source.read_bytes();text=original.decode('utf-8-sig')
    if sha_bytes(original)!='bb9500120157f6fceaa2c9c9954d0bf60795dbf5cc93a855da8293ffe9595723':raise ValueError('unexpected_source_revision')
    if sha_bytes(pdf.read_bytes())!='d22c0dcb1c215caa02ed9694fcd0e3876a22e1c6d3d8474dda68a4a4a56b20a8':raise ValueError('pdf_changed')
    anchor='Ban hành kèm theo Thông tư này Phụ lục biểu mẫu (Mẫu số 01, Mẫu số 02)'
    if text.count(anchor)!=1 or 'Điều 5. Phụ lục biểu mẫu' in text:raise ValueError('correction_anchor_changed')
    offset=text.index(anchor);insert='## Điều 5. Phụ lục biểu mẫu\r\n'
    revised=text[:offset]+insert+text[offset:]
    if revised.replace(insert,'',1)!=text:raise ValueError('unexpected_extra_change')
    headings=root_headings(revised)
    if [m.group('number') for m in headings]!=[str(i) for i in range(1,8)]:raise ValueError('root_headings_not_1_to_7')
    out.mkdir(parents=True)
    result=revised.encode('utf-8');(out/'TT-105-2026-BCA.md').write_bytes(result)
    receipt={'schema':'source-heading-restoration-v1','source_path':str(source),'original_source_sha256':sha_bytes(original),
             'new_source_sha256':sha_bytes(result),'insert_at_decoded_char_offset':offset,'inserted_text':insert,
             'pdf_path':str(pdf),'pdf_sha256':sha_bytes(pdf.read_bytes()),'physical_pdf_page':5,
             'visual_review_image_sha256':sha_bytes(image.read_bytes()),'visual_reviewer':'Codex /root',
             'visual_observation':'PDF p5 displays Điều 5. Phụ lục biểu mẫu immediately before Ban hành kèm theo...',
             'operation':'insert_missing_heading_only','original_source_modified':False,'normative_body_changed':False,
             'new_root_articles':[m.group('number') for m in headings],'train_admitted':False,
             'followup':'Re-extract derived source units and rejudge affected Article4/Article5 scopes; do not copy old offsets to new edition.'}
    payload=(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode('utf-8');(out/'correction-receipt.json').write_bytes(payload)
    manifest={'schema':'source-heading-restoration-manifest-v1','files':[{'path':'TT-105-2026-BCA.md','sha256':sha_bytes(result)},
               {'path':'correction-receipt.json','sha256':sha_bytes(payload)}],
              'inputs':[{'path':str(p.resolve()),'sha256':sha_bytes(p.read_bytes())} for p in (source,pdf,image,Path(__file__))],
              'train_admitted':False,'source_correction_verified':True}
    (out/'manifest.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print(json.dumps(receipt,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
