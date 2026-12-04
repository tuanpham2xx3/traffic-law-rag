"""Create-only bounded appendix index; source bytes and parent manifest stay untouched."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CORPUS = ROOT / 'data/laws/unified37/v1'
BASE = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
PAGE = re.compile(r'<!--\s*tc_page\s*:\s*(\d+)[^>]*-->')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def js(path):
    return json.loads(path.read_text(encoding='utf-8'))


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def compute():
    sources = [json.loads(x) for x in (CORPUS / 'sources.jsonl').read_text(encoding='utf-8').splitlines() if x.strip()]
    definitions = [
        ('TT-17-2026-BXD', 'TT-17-2026-BXD-PART1', ['I','II','III','IV','V','VI','VII','VIII','IX'], [1,12,14,28,31,35,36,37,71], 72),
        ('TT-19-2026-BXD', 'TT-19-2026-BXD-PART1', ['01','02','03','04','05','06'], [7,9,10,13,15,16], 17),
    ]
    edges = js(BASE / 'bxd-wave-v1/relations.json')['edges']
    rows, outputs, inputs = [], {}, {}
    for path in [CORPUS / 'sources.jsonl', BASE / 'bxd-wave-v1/relations.json']:
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    for instrument, source_id, identifiers, starts, count in definitions:
        source = next(x for x in sources if x['source_id'] == source_id)
        md_path = CORPUS / source['markdown_path']
        pdf_binding = source['pdf_bindings'][0]
        pdf_path = CORPUS / pdf_binding['path']
        raw_md = md_path.read_bytes()
        assert sha(raw_md) == source['markdown_sha256']
        assert sha(pdf_path.read_bytes()) == pdf_binding['sha256']
        for path in [md_path, pdf_path]:
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        text = raw_md.decode('utf-8')
        markers = {int(m.group(1)): m for m in PAGE.finditer(text)}
        reader = PdfReader(str(pdf_path))
        assert len(reader.pages) == count
        page_texts = [p.extract_text() or '' for p in reader.pages]
        for index, (identifier, start) in enumerate(zip(identifiers, starts)):
            end = starts[index+1]-1 if index+1 < len(starts) else count
            heading = f'Phụ lục {identifier}' if instrument.startswith('TT-17') else f'Phụ lục số {identifier}'
            matches = list(re.finditer(r'(?m)^' + re.escape(heading) + r'\s*$', text))
            assert len(matches) == 1, (source_id, heading, len(matches))
            h = matches[0]
            heading_page = max(int(m.group(1)) for m in PAGE.finditer(text, 0, h.start()))
            assert heading_page == start, (heading, heading_page, start)
            char_start = markers[start].start()
            char_end = markers[end+1].start() if end+1 in markers else len(text)
            md_scope = text[char_start:char_end]
            assert heading in md_scope
            native = '\n\f\n'.join(page_texts[start-1:end])
            native_nonempty = any(x.strip() for x in page_texts[start-1:end])
            if instrument.startswith('TT-17'):
                assert next(x.strip() for x in page_texts[start-1].splitlines() if x.strip()) == heading
            edge = next(x for x in edges if x['source_doc'] == instrument and x.get('appendix_source') == heading)
            name = instrument + '-appendix-' + identifier
            md_name = 'payload-text/' + name + '.selected-markdown.txt'
            native_name = 'payload-text/' + name + '.pdf-native.txt'
            outputs[md_name] = md_scope.encode('utf-8')
            outputs[native_name] = native.encode('utf-8')
            row = {
                'edge_id': edge['edge_id'], 'source_doc': instrument, 'source_id': source_id,
                'source_appendix': heading, 'operation': edge['operation'],
                'source_provision': edge['source_provision'], 'target_doc': edge['target_doc'],
                'target_provisions': edge['target_provisions'],
                'pdf': {'path': pdf_path.relative_to(ROOT).as_posix(), 'sha256': pdf_binding['sha256'], 'page_count': count,
                        'start_page': start, 'end_page': end, 'coordinate_system': 'physical_pdf_part_local',
                        'boundary_status': 'verified_heading_boundaries_only',
                        'boundary_evidence': 'Codex visual review of source page tops; TT17 also exact native heading; last pages checked'},
                'native_extraction': {'extractor': 'pypdf', 'text_path': native_name, 'sha256': sha(outputs[native_name]),
                                      'nonempty': native_nonempty, 'empty_extraction_is_not_blank_page': not native_nonempty,
                                      'fidelity_certified': False},
                'selected_markdown_binding': {'path': md_path.relative_to(ROOT).as_posix(), 'source_sha256': source['markdown_sha256'],
                    'heading_exact_matches': 1, 'heading_page_marker': heading_page, 'character_start': char_start,
                    'character_end': char_end, 'scoped_text_path': md_name, 'scoped_text_sha256': sha(outputs[md_name]),
                    'status': 'exact_selected_markdown_slice_bound_to_visual_pdf_heading_pages',
                    'content_fidelity_certified': False, 'source_approval_in_registry': source.get('source_approval')},
                'full_scoped_extraction': {'text_path': native_name if native_nonempty else md_name,
                    'sha256': sha(outputs[native_name] if native_nonempty else outputs[md_name]),
                    'method': 'pdf_native_text' if native_nonempty else 'existing_selected_markdown_ocr',
                    'note': 'Entire physical-page scope; no truncation. Empty native extraction on TT19 uses pinned existing OCR, never labeled native or newly reviewed OCR.'},
                'table_fidelity_certified': False, 'relation_closure_complete': False, 'train_admitted': False,
            }
            rows.append(row)
    for path in sorted((HERE / 'boundary-images').glob('*.png')):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    assert len(rows) == 15
    summary = {'schema': 'appendix-payload-index-v1', 'reviewer': 'Codex /root/closure_bxd_audit', 'provider_calls': 0,
        'rows': len(rows), 'verified_heading_page_boundaries': 15, 'exact_selected_markdown_scope_bindings': 15,
        'nonempty_native_pdf_scopes': sum(x['native_extraction']['nonempty'] for x in rows),
        'existing_ocr_fallback_scopes': sum(not x['native_extraction']['nonempty'] for x in rows),
        'table_fidelity_certified': 0, 'relation_closure_complete': False, 'train_admitted': 0,
        'gate': 'PASS_BOUNDED_APPENDIX_LOCATOR_AND_TEXT_INDEX_ONLY',
        'limitations': ['Heading/page boundaries and exact text-slice hashes only; no whole-payload OCR/table fidelity certification.',
            'TT19 native extraction empty; pinned selected OCR fallback is explicitly labeled.',
            'Global reverse relation, Gold/heldout and split gates remain closed.']}
    outputs['index.jsonl'] = (''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows)).encode('utf-8')
    outputs['summary.json'] = json_bytes(summary)
    outputs['input-manifest.json'] = json_bytes({'inputs': inputs})
    return outputs, summary


def main():
    outputs, summary = compute()
    outputs['manifest.json'] = json_bytes({'schema': 'appendix-payload-index-manifest-v1',
        'outputs': {name: sha(data) for name, data in outputs.items()},
        'builder_sha256': sha(Path(__file__).read_bytes())})
    for name, data in outputs.items():
        path = HERE / name
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f'REFUSE_OVERWRITE_NEW_REVISION_REQUIRED {name}')
    for name, data in outputs.items():
        path = HERE / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(json.dumps(summary, ensure_ascii=True))


if __name__ == '__main__':
    main()
