"""Create-only source-bound table/form inventory. Detector results are not fidelity proof."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import re
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INDEX = ROOT / 'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def norm(value):
    return ' '.join((value or '').split())


def markdown_tables(text):
    tables, current, fenced = [], [], False
    def finish():
        if current:
            separators = [r for r in current if r['cells'] and all(re.fullmatch(r':?-{3,}:?', c) for c in r['cells'])]
            expected = len(separators[0]['cells']) if len(separators) == 1 else None
            tables.append({'rows': list(current), 'separator_count': len(separators), 'expected_columns': expected,
                'ragged_lines': [r['line'] for r in current if expected is not None and len(r['cells']) != expected],
                'grid_sha256': sha(encode([r['cells'] for r in current]))})
            current.clear()
    for number, line in enumerate(text.splitlines() + [''], 1):
        if line.lstrip().startswith('```'):
            fenced = not fenced
            finish()
            continue
        if not fenced and line.lstrip().startswith('|'):
            cells = re.split(r'(?<!\\)\|', line.strip())
            if cells and not cells[0]: cells.pop(0)
            if cells and not cells[-1]: cells.pop()
            current.append({'line': number, 'cells': [norm(c) for c in cells], 'line_sha256': sha(line.encode('utf-8'))})
        else:
            finish()
    return tables


def compute():
    parent_manifest = json.loads((INDEX / 'manifest.json').read_text(encoding='utf-8'))
    for name, expected in parent_manifest['outputs'].items():
        assert sha((INDEX / name).read_bytes()) == expected, name
    parent_visual = json.loads((INDEX / 'visual-review-manifest.json').read_text(encoding='utf-8'))
    for name, expected in parent_visual['files'].items():
        assert sha((INDEX / name).read_bytes()) == expected, name
    visual = json.loads((HERE / 'visual-review.json').read_text(encoding='utf-8'))
    entries = [json.loads(x) for x in (INDEX / 'index.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    inputs = {}
    for path in [INDEX / 'index.jsonl', INDEX / 'manifest.json', INDEX / 'visual-review-manifest.json', HERE / 'visual-review.json']:
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    for path in sorted((HERE / 'review-pages').glob('*.png')):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    pdf_cache, table_inventory, rows = {}, [], []
    for entry in entries:
        pdf_path = ROOT / entry['pdf']['path']
        assert sha(pdf_path.read_bytes()) == entry['pdf']['sha256']
        inputs[pdf_path.relative_to(ROOT).as_posix()] = entry['pdf']['sha256']
        md_path = INDEX / entry['selected_markdown_binding']['scoped_text_path']
        md_raw = md_path.read_bytes()
        assert sha(md_raw) == entry['selected_markdown_binding']['scoped_text_sha256']
        inputs[md_path.relative_to(ROOT).as_posix()] = sha(md_raw)
        md = md_raw.decode('utf-8')
        tables = markdown_tables(md)
        doc = pdf_cache.setdefault(str(pdf_path), fitz.open(pdf_path))
        page_records, native_tables = [], []
        for p in range(entry['pdf']['start_page'], entry['pdf']['end_page'] + 1):
            page = doc[p-1]
            native = page.get_text()
            record = {'physical_page': p, 'native_text_nonempty': bool(native.strip()),
                'image_count': len(page.get_images()), 'vector_drawing_count': len(page.get_drawings()),
                'native_table_detection': 'not_observable_scan' if not native.strip() else 'heuristic_not_fidelity'}
            found = page.find_tables().tables if native.strip() else []
            record['detected_tables'] = len(found)
            for number, table in enumerate(found):
                grid = [[norm(cell) for cell in row] for row in table.extract()]
                native_tables.append({'physical_page': p, 'table_number': number,
                    'bbox': list(table.bbox), 'rows': table.row_count, 'columns': table.col_count,
                    'grid': grid, 'grid_sha256': sha(encode(grid)), 'role': 'native_pdf_detector_candidate_not_authoritative_grid'})
            page_records.append(record)
        native_text = '\n'.join(doc[p-1].get_text() for p in range(entry['pdf']['start_page'], entry['pdf']['end_page']+1))
        normalized_native, normalized_md = norm(native_text), norm(md)
        field_checks = []
        appendix = entry['source_appendix']
        if entry['source_doc'] == 'TT-17-2026-BXD' and appendix in ('Phụ lục VI', 'Phụ lục VII'):
            fields = ['Kính gửi:', 'Tôi là:', 'Ngày tháng năm sinh:', 'Số Căn cước công dân hoặc căn cước:', 'Hộ chiếu', 'Số Chứng chỉ:', 'Lý do xin cấp lại:', 'Bản điện tử:', 'Bản giấy:', 'NGƯỜI LÀM ĐƠN', 'Ghi chú:'] if appendix.endswith(' VI') else ['Xác nhận ông (bà)', 'CCCD/CC.', 'Đã hoàn thành chương trình đào tạo lái xe hạng:', 'Thời gian học:', 'NGƯỜI ĐỨNG ĐẦU CƠ SỞ ĐÀO TẠO', 'Hướng dẫn ghi:']
            field_checks = [{'label': f, 'native_present': f in normalized_native, 'markdown_present': f in normalized_md} for f in fields]
        ragged = sum(len(t['ragged_lines']) for t in tables)
        is_tt17 = entry['source_doc'] == 'TT-17-2026-BXD'
        findings, quarantine = [], []
        decision = 'UNVERIFIED_TABLE_OR_FORM_CONTENT'
        if field_checks and all(f['native_present'] and f['markdown_present'] for f in field_checks):
            decision = 'PASS_FIELD_LABEL_INVENTORY_ONLY'
            findings.append('Bounded form field labels exist in native source and selected Markdown; visual form structure reviewed. No full content or physical-layout certification.')
        elif (is_tt17 and appendix == 'Phụ lục II') or (not is_tt17 and appendix == 'Phụ lục số 05'):
            decision = 'QUARANTINE_DIAGRAM_DEPENDENT_SCOPE'
            findings.append('Visual source includes diagrams; Markdown has no image reference or equivalent diagram serialization.')
            quarantine.append('diagram-dependent answers; text-only propositions require separate evidence checks')
            if is_tt17:
                assert '3,0' not in md and not re.search(r'!\[|<img', md)
                findings.append('Source p12 geometry labels 3,0m; that dimension is absent from selected text.')
        elif ragged:
            decision = 'QUARANTINE_RAGGED_MARKDOWN_TABLES'
            findings.append('GFM header/body widths disagree with separator columns; exact lines and hashes retained.')
            quarantine.extend(f'markdown_table_block_{i+1}' for i,t in enumerate(tables) if t['ragged_lines'])
        else:
            quarantine.append('table/form content not independently certified')
            findings.append('Inventory completed, but heuristic native table detection and consistent Markdown widths do not prove source grid fidelity.')
        body_grid_check = None
        if not is_tt17 and appendix == 'Phụ lục số 06':
            actual = [r['cells'] for t in tables for r in t['rows'] if r['cells'] and re.fullmatch(r'[1-8]',r['cells'][0])]
            expected = visual['tt19_appendix06_table']['rows']
            body_grid_check = {'source_visual_reference': 'visual-review.json#/tt19_appendix06_table',
                'expected_rows': len(expected), 'actual_rows': len(actual), 'exact_body_grid_equal': actual == expected,
                'leaf_columns': 4, 'merged_header_structure_represented_correctly': False}
            assert actual == expected
            findings.append('Eight data rows match the bounded visual source grid; merged group/leaf header is malformed in Markdown.')
        table_inventory.append({'edge_id': entry['edge_id'], 'pdf_tables': native_tables, 'markdown_tables': tables})
        rows.append({'edge_id': entry['edge_id'], 'source_doc': entry['source_doc'], 'source_appendix': appendix,
            'pdf': entry['pdf'], 'markdown_source_sha256': entry['selected_markdown_binding']['source_sha256'],
            'markdown_scope_sha256': entry['selected_markdown_binding']['scoped_text_sha256'],
            'full_scope_text_method': entry['full_scoped_extraction']['method'],
            'native_page_inventory': page_records, 'native_table_candidates': len(native_tables),
            'markdown_table_runs': len(tables), 'markdown_ragged_lines': ragged,
            'markdown_image_references': len(re.findall(r'!\[|<img', md)),
            'form_field_checks': field_checks, 'body_grid_check': body_grid_check,
            'decision': decision, 'findings': findings, 'quarantined_scopes': quarantine,
            'table_fidelity_certified': False, 'full_payload_content_certified': False,
            'relation_closure_complete': False, 'train_admitted': False})
    summary = {'schema': 'appendix-table-form-structural-audit-v1', 'reviewer': 'Codex /root/closure_bxd_audit',
        'provider_calls': 0, 'operations_audited': len(rows), 'decisions': dict(Counter(r['decision'] for r in rows)),
        'native_pdf_table_detector_candidates': sum(r['native_table_candidates'] for r in rows),
        'markdown_table_runs': sum(r['markdown_table_runs'] for r in rows),
        'ragged_markdown_lines': sum(r['markdown_ragged_lines'] for r in rows),
        'full_table_fidelity_certified': 0, 'train_admitted': 0, 'C3_complete': False,
        'gate': 'PASS_STRUCTURAL_AUDIT_WITH_SCOPED_QUARANTINE_NOT_PAYLOAD_CERTIFICATION'}
    outputs = {'audit.jsonl': (''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows)).encode('utf-8'),
        'detected-table-inventory.json': encode(table_inventory), 'summary.json': encode(summary),
        'input-manifest.json': encode({'inputs': inputs})}
    return outputs, summary


def main():
    outputs, summary = compute()
    outputs['manifest.json'] = encode({'schema': 'appendix-structure-audit-manifest-v1',
        'builder_sha256': sha(Path(__file__).read_bytes()), 'outputs': {name:sha(data) for name,data in outputs.items()}})
    for name,data in outputs.items():
        path=HERE/name
        if path.exists() and path.read_bytes()!=data: raise ValueError('REFUSE_OVERWRITE_NEW_REVISION_REQUIRED '+name)
    for name,data in outputs.items(): (HERE/name).write_bytes(data)
    print(json.dumps(summary, ensure_ascii=True))


if __name__ == '__main__': main()
