"""Restore the PDF-verified clause 4 heading without changing the old edition."""
import json
from pathlib import Path
from tools.data.all33_answer_units import ROOT, sha_bytes, load_jsonl, write_stage
from tools.data.missing12_relation_scopes import root_headings, extract_root_bound_units


def restore(text):
    anchor = 'Thời gian kiểm tra không quá 10 phút.'
    heading = '4. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra kiến thức pháp luật theo mô phỏng đạt yêu cầu:\r\n'
    if text.count(anchor) != 1 or heading.strip() in text:
        raise ValueError('correction_anchor_changed')
    offset = text.index(anchor)
    return text[:offset] + heading + text[offset:], offset, heading


def main():
    source = ROOT/'data/laws/unified37/v1/sources/markdown/TT-65-2024-BCA.md'
    pdf = ROOT/'data/laws/unified37/v1/sources/pdfs/99cb46231e3f555ae7c8949ff89445412cbfebc91452aa64b4c783b4252990e0.pdf'
    image = ROOT/'tmp/pdfs/missing12-review/TT65-page4.png'
    out = ROOT/'reports/missing12-source-corrections-v1/TT-65-2024-BCA'
    if out.exists():
        raise ValueError('immutable_output_exists')
    original = source.read_bytes()
    if sha_bytes(original) != '6817f5bab769650f9a26e31de884514a8319c3a5b2f70c84a2cc19d5865cedcf':
        raise ValueError('unexpected_source_revision')
    if sha_bytes(pdf.read_bytes()) != pdf.stem:
        raise ValueError('pdf_changed')
    text = original.decode('utf-8-sig')
    revised, offset, heading = restore(text)
    assert revised[:offset] + revised[offset+len(heading):] == text
    data = revised.encode('utf-8')
    registry = load_jsonl(ROOT/'reports/all33-coverage-v2/01-registry/source-files.jsonl')
    row = dict(next(r for r in registry if r['instrument_id'] == 'TT-65-2024-BCA'))
    row.update(source_id='TT-65-2024-BCA::clause4-restored-v1', markdown_path=str((out/'TT-65-2024-BCA.md').resolve()), markdown_sha256=sha_bytes(data))
    units = extract_root_bound_units(row, revised, root_headings(revised))
    if any(revised[u['char_start']:u['char_end']] != u['raw_quote'] for u in units):
        raise ValueError('source_span_mismatch')
    receipt = dict(operation='insert_missing_heading_only', original_source_sha256=sha_bytes(original),
                   new_source_sha256=sha_bytes(data), insert_at_decoded_char_offset=offset, inserted_text=heading,
                   physical_pdf_page=4, visual_reviewer='Codex /root', review_kind='self_review',
                   pdf_sha256=sha_bytes(pdf.read_bytes()), image_sha256=sha_bytes(image.read_bytes()),
                   original_source_modified=False, authoring_authorized=False, train_admitted=False)
    # write_stage pins actual bytes and refuses overwriting an existing stage.
    write_stage(out, {'correction-receipt.json':receipt, 'answer-units.jsonl':units,
                      'source-registry-overlay.jsonl':[row],
                      'summary.json':dict(gate='SOURCE_RESTORED_RELATION_REVIEW_PENDING', source_span_errors=0,
                                          authoring_authorized=0, train_admissions=0)},
                schema='tt65-clause4-heading-restoration-v1', inputs=[source,pdf,image,Path(__file__)], passed=False)
    (out/'TT-65-2024-BCA.md').write_bytes(data)
    # Include the new edition in the existing stage manifest using actual output bytes.
    manifest = json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    manifest['files'].append({'path':'TT-65-2024-BCA.md','sha256':sha_bytes(data)})
    (out/'manifest.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
    print(json.dumps(receipt,ensure_ascii=False))


if __name__ == '__main__':
    main()
