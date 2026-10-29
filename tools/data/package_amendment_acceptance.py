"""Consolidate immutable advisory outputs into a HIGH-risk human review bundle."""
import hashlib
import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from tools.data.run_amendment_final_review import BASE, OUT, load, validate
from tools.data.amendment_review_columns import render_columns, VIEWER_SCRIPT, VIEWER_CSS, BODY_ROOT, same_source_document
from tools.data.verify_amendment_targets import original_article_sections
from tools.data.amendment_content_diff import content_diff, basic_resolution
from tools.data.amendment_review_columns import tvpl_panel

OUTPUT = BASE / 'final-acceptance-v13'


def source_link(path, page=None):
    path = Path(path).resolve()
    root = Path.cwd().resolve()
    if not path.is_relative_to(root):
        return None
    if path.suffix.lower() == '.bin' and path.read_bytes()[:5] == b'%PDF-':
        raw = path.read_bytes()
        folder = OUTPUT / 'source-pdfs'
        folder.mkdir(exist_ok=True)
        path = (folder / (hashlib.sha256(raw).hexdigest()[:16] + '.pdf')).resolve()
        if not path.exists():
            path.write_bytes(raw)
    return '/' + quote(path.relative_to(root).as_posix()) + (f'#page={page}' if page else '')


def main():
    output = OUTPUT
    output.mkdir(exist_ok=False)
    packets = load(OUT / 'packets.json')
    display_bindings = []
    for packet in packets:
        if packet['comparison_text']:
            continue
        if packet['document'] == 'TT-13-2025-BCA':
            source = Path('tmp/appendix-before/TT-13-2025-BCA-P1.clean.md')
            text = source.read_text(encoding='utf8')
            import re
            number = re.search(r'(\d+)/73', packet['provision'])[1]
            matches = list(re.finditer(r'(?m)^Mẫu số\s+' + number + r'/73\b', text))
            if len(matches) != 1:
                raise ValueError('tt13_historical_form_not_unique')
            start = matches[0].start()
            after = re.search(r'(?m)^Mẫu số\s+', text[matches[0].end():])
            end = matches[0].end() + after.start() if after else len(text)
            packet['comparison_text'] = text[start:end]
            packet['comparison_source_note'] = 'OCR lịch sử trước đợt sửa phụ lục, ngoài manifest hiện tại; chỉ để đối chiếu, chưa nghiệm thu lại. Không phải bản clean đã chốt.'
        elif packet['document'] == 'ND-220-2026':
            source = BASE.parent / 'nd/official-ND-220-2026/official-text.txt'
            text = source.read_text(encoding='utf8')
            packet['comparison_text'] = text
            packet['comparison_source_note'] = 'Chưa có OCR được gắn trong manifest. Đây là toàn văn text trích DOCX chính thức để tra cứu, chưa căn chỉnh riêng phụ lục/mẫu; không phải OCR.'
        else:
            continue
        raw = source.read_bytes()
        folder = output / 'display-source-snapshots'
        folder.mkdir(exist_ok=True)
        copy_path = folder / (hashlib.sha256(raw).hexdigest()[:16] + source.suffix)
        if not copy_path.exists():
            copy_path.write_bytes(raw)
        display_bindings.append({'packet_id': packet['id'], 'original_path': str(source),
            'snapshot_path': str(copy_path), 'sha256': hashlib.sha256(raw).hexdigest(),
            'note': packet['comparison_source_note'], 'used_for_model_review': False, 'admitted': False})
    registry = load(BASE / 'integrated-v10/audit/normalized-registry.json')
    edges = {e['edge_id']: e for e in registry['edges']}
    target_packets = {p['edge_id']: p for p in load(BASE / 'target-diff-triage-v1/diff-triage.json')}
    reviews = []
    usage = 0
    failed = []
    merged_batches = []
    for index in range(0, len(packets), 6):
        name = f'batch-{index // 6 + 1:02d}'
        batch = packets[index:index + 6]
        candidates = [OUT / (name + suffix + '.json') for suffix in ('', '-recovery', '-recovery2')]
        selected = None
        available = []
        for path in candidates:
            if not path.exists():
                continue
            result = load(path)
            available.append((path, result))
            usage += result.get('usage', {}).get('total_tokens', 0)
            rows, errors = validate(result, batch)
            if result.get('ok') and not errors:
                selected = [{**row, 'review_provenance': {'raw_path': str(path),
                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'aggregation': 'complete_batch'}} for row in rows]
        if selected is None:
            merged = []
            for packet in batch:
                valid_rows = []
                for path, result in available:
                    payload = result.get('response')
                    raw_rows = payload if isinstance(payload, list) else payload.get('reviews', []) if isinstance(payload, dict) else []
                    for row in raw_rows:
                        if isinstance(row, dict) and row.get('id') == packet['id']:
                            _, errors = validate({'response': [row]}, [packet])
                            if not errors:
                                valid_rows.append({**row, 'review_provenance': {'raw_path': str(path),
                                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'aggregation': 'per_item_from_preserved_responses'}})
                if valid_rows:
                    chosen = valid_rows[-1]
                    if len({r['risk'] for r in valid_rows}) > 1:
                        chosen = {**chosen, 'risk': 'high', 'aggregation_disagreement': True}
                    merged.append(chosen)
            if len(merged) == len(batch):
                selected = merged
                merged_batches.append(name)
        if selected is None:
            failed.extend(p['id'] for p in batch)
            selected = [{'id': p['id'], 'risk': 'high', 'category': 'review_provider_unresolved',
                'reason': 'No validated provider response; this is not a confirmed source defect.',
                'next_check': 'Resume bounded provider review with the pinned packet.', 'exact_quote': p['source_text']} for p in batch]
        reviews.extend(selected)
    by_id = {r['id']: r for r in reviews}
    groups = defaultdict(list)
    for packet in packets:
        review = by_id[packet['id']]
        edge = edges.get(packet['id'], {})
        evidence = edge.get('evidence', {})
        locations = packet.get('location_candidates') or []
        links = []
        for target in target_packets.get(packet['id'], {}).get('original_candidates', []):
            url = source_link(target['source_pdf'])
            if url:
                links.append({'label': 'PDF gốc của đoạn đích — chưa xác minh trang', 'url': url})
        for location in locations[:2]:
            url = source_link(location['source_pdf'], location.get('physical_page_candidate'))
            if url:
                links.append({'label': 'PDF ứng viên — cần xác minh vị trí', 'url': url})
        if evidence.get('snapshot_path'):
            url = source_link(evidence['snapshot_path'], (edge.get('physical_pages') or [None])[0])
            if url:
                links.append({'label': 'Nguồn điều khoản sửa đổi', 'url': url})
        viewer_pdf = BASE / 'pdf-viewer-sources-v1' / packet['document'] / 'official.pdf'
        if viewer_pdf.exists():
            binding = load(viewer_pdf.with_name('binding.json'))
            if hashlib.sha256(viewer_pdf.read_bytes()).hexdigest() != binding['snapshot_sha256']:
                raise ValueError('viewer_pdf_drift')
            links.append({'label': 'PDF chính thức — chưa xác minh trang của mẫu', 'url': source_link(viewer_pdf)})
        row = {'packet': packet, 'review': review, 'links': links,
            'disposition': 'human_high_risk_review' if review['risk'] == 'high' else
                'agent_reviewed_advisory_no_source_mutation',
            'table_fidelity_verified': False, 'admitted': False}
        groups[(packet['document'], review['risk'])].append(row)
    conflicts = registry.get('source_internal_reference_conflicts', [])
    nd105 = next(e for e in registry['edges'] if e['edge_id'] == 'gap_ef93ff753bba502c18894a51')
    nd105_pages = load(BASE / 'gap-official-sources-v3/ND-105-2025/pages.json')
    following_pages = load(BASE / 'acceptance-official-sources-v1/ND-105-2025-PART2/pages.json')
    if 'Phụ lục VII' not in following_pages[0]['text']:
        raise ValueError('nd105_appendix_boundary_not_proved')
    groups[('ND-105-2025', 'high')].append({'packet': {'id': nd105['edge_id'],
        'document': 'ND-105-2025', 'provision': 'Phụ lục VI thay Phụ lục II NĐ67 — PDF trang88–100',
        'source_text': nd105['operative_quote'], 'comparison_text': '\n'.join(p['text'] for p in nd105_pages[87:100])},
        'review': {'risk': 'high', 'reason': 'Replacement identity and complete page boundary established from official PDF parts. Insurance rates and deductibles require row/column visual fidelity review; linear PDF text is not sufficient.',
            'next_check': 'Check rate rows, risk categories, units and deductible matrix against official PDF pages88–100.'},
        'links': [{'label': 'PDF chính thức — bắt đầu Phụ lục VI', 'url': source_link(nd105['evidence']['snapshot_path'], 88)}],
        'disposition': 'human_high_risk_review', 'admitted': False})
    queue = []
    resolved = {2: 'Gold/split impact recomputed in integrated-v9.',
        5: 'Official NQ66.22 Article5(1) condition bound in acceptance-dependencies-v1; user eligibility remains conditional.',
        7: 'Gold/split impact recomputed in integrated-v9.',
        14: 'All26 ND184 observations included in integrated-v9 component/Gold impact.'}
    for index, item in enumerate(registry['queue']):
        queue.append({'index': index, **item, 'status': 'resolved_scoped_obligation' if index in resolved else 'blocked_remaining_evidence',
            'disposition': resolved.get(index, 'Related reviews/captures advanced, but exact target edition, full payload or reverse closure remains unproved. Human review is not a substitute for missing source evidence.')})
    summary = {'gate': 'READY_FOR_FINAL_HUMAN_REVIEW_WITH_BLOCKED_SOURCES',
        'legal_closure_gate': 'STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT',
        'review_packets': len(packets), 'validated_advisory_reviews': len(packets) - len(failed),
        'risk_counts': dict(Counter(r['risk'] for r in reviews)), 'provider_failed_ids': failed,
        'per_item_response_merges': merged_batches,
        'high_risk_document_groups': sum(risk == 'high' for _, risk in groups),
        'source_conflicts': len(conflicts), 'additional_high_risk_payloads': 1, 'queue_resolved': len(resolved),
        'queue_not_closed': len(queue) - len(resolved), 'reported_gemini_tokens_this_campaign': usage,
        'timeout_usage_unknown': bool(failed) or any(not load(p).get('ok') for p in OUT.glob('batch-*.json') if not p.name.endswith(('.request.json', '.validation.json'))),
        'corpus_modified': False, 'admitted': False, 'table_fidelity_certified': False}
    def save(name, value):
        (output / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')
    save('summary.json', summary)
    save('display-source-bindings.json', display_bindings)
    save('queue-dispositions.json', queue)
    save('all-edge-dispositions.json', [{'edge_id': e['edge_id'], 'source_doc': e['source_doc'],
        'source_provision': e['source_provision'], 'target_doc': e['target_doc'],
        'target_provisions': e['target_provisions'], 'source_scope_verdict': e['verdict'],
        'target_canonical_verified': e.get('target_canonical_verified') is True,
        'advisory_review_available': e['edge_id'] in by_id,
        'closure_complete': e.get('closure_complete') is True,
        'disposition': 'blocked_no_source_promotion', 'admitted': False} for e in registry['edges']])
    save('review-items.json', [{'document': d, 'risk': r, 'items': rows} for (d, r), rows in groups.items()])
    lexical_decisions = []
    for grouped_rows in groups.values():
        for row in grouped_rows:
            packet = row['packet']
            web, _ = tvpl_panel(packet)
            diff = content_diff(packet['comparison_text'], web,
                aligned=packet.get('kind') == 'target_edition_difference', allow_context=True)
            for hunk in diff['hunks']:
                decision = basic_resolution(hunk)
                if decision:
                    lexical_decisions.append({'packet_id': packet['id'], 'document': packet['document'],
                        'hunk': hunk, 'decision': decision, 'admitted': False})
    save('agent-lexical-decisions.json', lexical_decisions)
    cards = []
    for (doc, risk), rows in sorted(groups.items(), key=lambda x: (x[0][1] != 'high', x[0][0])):
        items = []
        for row in rows:
            packet, review = row['packet'], row['review']
            links = ' · '.join(f'<a target="_blank" href="{html.escape(link["url"])}">{html.escape(link["label"])}</a>' for link in row['links'])
            decision = ('<div class="decision" data-id="' + html.escape(packet['id'], quote=True) + '"><label>Kết quả kiểm: <select><option value="">Chưa duyệt</option><option value="source_confirmed_keep">Đã kiểm — giữ nguồn</option><option value="needs_fix">Cần sửa</option><option value="uncertain_keep_blocked">Chưa rõ — giữ khóa</option></select></label><textarea placeholder="Ghi chú nếu cần"></textarea></div>') if risk == 'high' else ''
            items.append('<details class="review-case"><summary>' + html.escape(packet['provision']) + '</summary>' + decision + '<p>' +
                html.escape(review['reason']) + '</p><p>Bước cần kiểm: ' + html.escape(review.get('next_check', '')) +
                '</p><p>' + links + '</p>' + render_columns(packet, row['links']) +
                '<details><summary>Điều khoản/đoạn đã gửi cho lượt rà</summary><pre>' + html.escape(packet['source_text']) + '</pre></details></details>')
        cards.append(f'<details class="group" data-risk="{risk}" ' + ('open' if risk == 'high' else '') +
            '><summary>' + html.escape(doc) + f' · {risk.upper()} · {len(rows)} mục</summary>' + ''.join(items) + '</details>')
    conflict_html = ''
    for conflict in conflicts:
        link = source_link(conflict['snapshot_path'], conflict['physical_pages'][0])
        source_manifest = load(Path('reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json'))
        conflict_ocr = []
        for source in source_manifest['sources']:
            if same_source_document(source['doc_id'], conflict['source_doc']):
                raw = Path(source['draft_path']).read_bytes()
                if hashlib.sha256(raw).hexdigest() != source['draft_sha256']:
                    raise ValueError('conflict_ocr_source_drift')
                conflict_ocr.extend(original_article_sections(raw.decode('utf8')).get('18', []))
        conflict_packet = {'document': conflict['source_doc'], 'kind': 'source_internal_reference_conflict',
            'source_text': conflict['quote'], 'comparison_text': conflict_ocr[0] if len(conflict_ocr) == 1 else '',
            'provision': 'Điều18/khoản3'}
        conflict_html += ('<details class="conflict review-case"><summary>Risk cao: ' + html.escape(conflict['conflict_id']) +
            '</summary><p><strong>Cảnh báo logic dẫn chiếu của nguồn — không phải báo lỗi OCR khác TVPL.</strong> PDF chính thức và TVPL cùng giữ dẫn chiếu này. Không tự sửa Điều hoặc ngày hiệu lực.</p>' +
            render_columns(conflict_packet, [{'url': link, 'label': 'PDF chính thức — trang14 đã xác minh'}]) + '</details>')
    page = '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Nghiệm thu sửa đổi — risk cao</title><style>*{box-sizing:border-box;overflow-wrap:anywhere}body{font:16px system-ui;max-width:1400px;margin:auto;padding:24px;color:#142b32;background:#f4f8f8}details,.conflict{background:white;border:1px solid #ccd8da;padding:14px;margin:12px 0;border-radius:8px}summary{cursor:pointer;font-weight:650}pre{white-space:pre-wrap;font:14px/1.65 system-ui}.pair{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px}.pair>section{min-width:0}a{color:#006c78}button{padding:10px;margin:8px}body.high-only .group:not([data-risk=high]){display:none}@media(max-width:800px){.pair{grid-template-columns:minmax(0,1fr)}}</style><body class="high-only"><h1>Nghiệm thu cuối — chỉ risk cao</h1><p>Đây là bản rà soát có giới hạn nguồn, chưa phải chứng nhận luật hiện hành hay bản corpus đã được promote. Thiếu ngữ cảnh không đồng nghĩa OCR sai.</p><pre>' + html.escape(json.dumps(summary, ensure_ascii=False, indent=2)) + '</pre><button onclick="document.body.classList.toggle(\'high-only\')">Hiện/ẩn mục thấp và trung bình</button>' + conflict_html + ''.join(cards) + '</body></html>'
    (output / 'review.html').write_text(page, encoding='utf8')
    decision_ui = '''<button id="export-decisions">Tải quyết định nghiệm thu JSON</button><p id="decision-count"></p><script>
const storageKey='gp-amendment-acceptance-v2';
let saved={};try{saved=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch{}
function collect(){let rows=[...document.querySelectorAll('.decision')].map(e=>({id:e.dataset.id,decision:e.querySelector('select').value,note:e.querySelector('textarea').value}));let data=Object.fromEntries(rows.map(r=>[r.id,r]));localStorage.setItem(storageKey,JSON.stringify(data));document.querySelector('#decision-count').textContent=rows.filter(r=>r.decision).length+'/'+rows.length+' mục risk cao đã chọn';return rows}
document.querySelectorAll('.decision').forEach(e=>{let row=saved[e.dataset.id];if(row){e.querySelector('select').value=row.decision||'';e.querySelector('textarea').value=row.note||''}e.addEventListener('change',collect);e.addEventListener('input',collect)});
document.querySelector('#export-decisions').onclick=()=>{let blob=new Blob([JSON.stringify({schema:'amendment-final-acceptance-v2',source_promoted:false,reviewed_at:new Date().toISOString(),decisions:collect()},null,2)],{type:'application/json'});let a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='amendment-review-decisions.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};collect();
</script>'''
    page = page.replace('</style>', VIEWER_CSS + 'body.hide-equivalent .content-equivalent{display:none}.diff-hunk{border-bottom:1px solid #ddd;padding:8px 0}.diff-hunk mark{background:#ffe58a;color:#492f00}.diff-same{color:#17664e}.diff-unknown{color:#835b20}' + '</style>')
    page = page.replace('</body>', decision_ui + VIEWER_SCRIPT + '</body>')
    (output / 'review.html').write_text(page, encoding='utf8')
    save('manifest.json', {'inputs': [{'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()} for path in [*sorted(OUT.glob('*.json')), *sorted(BODY_ROOT.glob('*/body.txt')), *sorted((BASE / 'pdf-viewer-sources-v1').rglob('*.*')), BASE / 'integrated-v10/audit/normalized-registry.json', BASE / 'acceptance-dependencies-v1/review.json']],
        'outputs': {p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in output.rglob('*') if p.is_file()}})
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
