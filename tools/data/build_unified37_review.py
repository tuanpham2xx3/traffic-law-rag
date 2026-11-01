"""Build an immutable, local static review revision for unified37."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import defaultdict
from pathlib import Path, PurePosixPath


def overlay_exact_units(base: list[dict], overlay: list[dict]) -> list[dict]:
    replacements = {}
    ids = {u.get('unit_id') for u in base}
    for unit in overlay:
        key = unit.get('unit_id')
        if not key or key not in ids or key in replacements:
            raise ValueError(f'Unbound or duplicate contextual overlay unit: {key}')
        replacements[key] = unit
    return [{**u, **replacements[u['unit_id']], 'prior_context_revision': u}
            if u.get('unit_id') in replacements else u for u in base]


def unreliable_caption(table_id: str, caption: str | None) -> bool:
    known = {'ND-158-2024-PART1::L3790', 'ND-158-2024-PART1::L3908',
             'ND-158-2024-PART1::L3973', 'TT-12-2025-BCA-PART1::L1409',
             'TT-12-2025-BCA-PART1::L1429'}
    return table_id in known or any(s in (caption or '') for s in ('2+Y3+xIBI', 'è27[1H', '5 3 shLS3g0', 'T,Ù89a', 'ròa'))


def contextual_statement(unit: dict) -> dict:
    """Display orphan values as blocked evidence, never as admitted answers."""
    result = {k: unit[k] for k in ('table_id', 'unit_id', 'row_id', 'kind', 'subject',
              'caption', 'notes', 'dependencies', 'source_cells', 'values', 'inherited_review',
              'review_status', 'blocked_reasons', 'overlay_revision', 'source_relative_usable',
              'source_pdf_identity_bound', 'new_visual_fidelity_verified', 'table_pdf_visual_verified',
              'context_dependencies', 'measurement_unit', 'column_header', 'prior_context_revision') if k in unit}
    if 'prior_context_revision' in result:
        prior = result['prior_context_revision']
        result['prior_context_revision'] = {k:prior.get(k) for k in ('unit_id','inherited_review','source_pdf_identity_bound','new_visual_fidelity_verified','source_relative_usable','blocked_reasons','statement')}
    statement = str(unit.get('statement') or unit.get('fact_text') or '')
    meaningful = bool(re.search(r'[^\d\W_]', statement, re.UNICODE))
    result['display_statement'] = statement if meaningful else 'Chưa có diễn giải đủ ngữ cảnh; xem ô nguồn bên trái.'
    result['semantic_admitted'] = (unit.get('semantic_admitted') is True
                                   and unit.get('current_source_binding_verified') is True
                                   and meaningful)
    return result


def pdf_url(source: dict, page: int | None, prefix: str = '..') -> str | None:
    bindings = source.get('pdf_bindings') or []
    if len(bindings) != 1 or type(page) is not int:
        return None
    b = bindings[0]
    path = PurePosixPath(b.get('path', ''))
    if path.is_absolute() or '..' in path.parts or not str(path).startswith('sources/pdfs/'):
        return None
    if not 1 <= page <= b.get('page_count', 0):
        return None
    return f'{prefix}/{path}#page={page}'


def render_html(model: dict) -> str:
    payload = json.dumps(model, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return HTML.replace('__PAYLOAD__', payload)


def build_review(bundle: Path, output: Path | None = None) -> dict:
    bundle = Path(bundle).resolve()
    output = Path(output).resolve() if output else bundle / 'review'
    if output.exists():
        raise FileExistsError(f'Immutable review exists; choose a new --output revision: {output}')
    pins = []

    def load(name, optional=False):
        p = bundle / name
        if optional and not p.exists():
            return []
        data = p.read_bytes()
        pins.append({'path': name, 'sha256': hashlib.sha256(data).hexdigest()})
        return [json.loads(line) for line in data.decode('utf-8').splitlines() if line.strip()]

    sources = load('sources.jsonl')
    documents = load('documents.jsonl')
    source_map = {s['source_id']: s for s in sources}
    tables = load('tables/markdown-tables.jsonl')
    units = load('semantic/table-units.jsonl')
    inherited = load('tables/inherited-evidence.jsonl')
    overlay = load('semantic/verified-table-units-v1.jsonl', True)
    inherited_context = load('semantic/inherited-context-units-v1.jsonl', True)
    fee_context = load('semantic/fee-context-units-v1.jsonl', True)
    inherited_context = overlay_exact_units(inherited_context, fee_context)
    grouped = defaultdict(list)
    for u in units:
        grouped[u['table_id']].append(contextual_statement(u))
    overlay_grouped = defaultdict(list)
    for u in overlay:
        overlay_grouped[u['table_id']].append(contextual_statement({**u, 'overlay_revision': True}))
    prefix = Path(os.path.relpath(bundle, output)).as_posix()
    views = []
    for table in tables:
        s = table.get('source', {})
        views.append({k: table.get(k) for k in ('table_id', 'caption', 'header', 'notes', 'context_before', 'unit_evidence', 'kind', 'blocked_reasons', 'current_source_binding_verified', 'semantic_admitted', 'raw_table', 'dependencies')} | {
            'source_id': s.get('source_id', s.get('doc_id')), 'part_id': s.get('part_id'),
            'page': table.get('page'), 'pdf_url': pdf_url(s, table.get('page'), prefix),
            'pdf_sha256': (s.get('pdf_bindings') or [{}])[0].get('sha256'),
            'layer': 'current', 'units': overlay_grouped.get(table['table_id']) or grouped.get(table['table_id'], []),
            'draft_units': grouped.get(table['table_id'], []) if table['table_id'] in overlay_grouped else []})
        if table['table_id'] in overlay_grouped:
            views[-1]['blocked_reasons'] = sorted(set(x for u in overlay_grouped[table['table_id']] for x in u.get('blocked_reasons', [])))
            views[-1]['current_source_binding_verified'] = all(u.get('semantic_admitted') is True for u in overlay_grouped[table['table_id']])
    histories = {}
    for record in inherited:
        raw = record['raw_record']
        tid = raw.get('table_id') or f"unresolved::{record.get('artifact_line')}::{record.get('origin')}"
        group = histories.setdefault(tid, {'table_id': tid, 'layer': 'inherited', 'source_id': raw.get('doc_id'),
            'caption': raw.get('caption'), 'header': raw.get('semantic_header'), 'notes': raw.get('notes'),
            'page': raw.get('page_start') or (raw.get('pages') or [None])[0],
            'units': [], 'inherited_records': [], 'blocked_reasons': [], 'semantic_admitted': False,
            'current_source_binding_verified': False})
        group['inherited_records'].append({k:record.get(k) for k in ('origin', 'inherited_review', 'artifact_path', 'artifact_sha256', 'artifact_line')})
        group['blocked_reasons'] = sorted(set(group['blocked_reasons'] + record.get('blocked_reasons', [])))
        for key in ('caption', 'notes'):
            if not group.get(key): group[key] = raw.get(key)
        if record['origin'] == 'historical_table_manifest':
            group['raw_table'] = json.dumps(raw.get('normalized_rows') or raw.get('raw_page_rows') or [], ensure_ascii=False, indent=2)
            group['header'] = raw.get('semantic_header')
        else:
            group['units'].append(contextual_statement({**raw, 'statement': raw.get('embedding_text') or raw.get('fact_text'),
                'inherited_review': record.get('inherited_review'), 'semantic_admitted': False,
                'current_source_binding_verified': False, 'blocked_reasons': record.get('blocked_reasons', [])}))
    for h in histories.values():
        source = source_map.get(h['source_id'], {})
        h['pdf_url'] = pdf_url(source, h['page'], prefix)
        h['pdf_sha256'] = (source.get('pdf_bindings') or [{}])[0].get('sha256')
        h['part_id'] = source.get('part_id')
        h['raw_table'] = h.get('raw_table') or json.dumps([u.get('source_cells') or u.get('values') for u in h['units']], ensure_ascii=False, indent=2)
        views.append(h)
    contextual_groups = defaultdict(list)
    for unit in inherited_context:
        raw = unit['raw_record']
        contextual_groups[raw['table_id']].append(unit)
    for tid, entries in contextual_groups.items():
        if tid not in histories:
            raise ValueError(f'Inherited contextual table missing historical inventory: {tid}')
        h = histories[tid]
        h['draft_units'] = h['units']
        h['units'] = [contextual_statement(u) for u in entries]
        h['source_id'] = entries[0]['raw_record'].get('doc_id')
        h['blocked_reasons'] = sorted(set(reason for u in entries for reason in u.get('blocked_reasons', [])))
        binding = entries[0].get('pdf_binding')
        if binding:
            h['page'] = (entries[0].get('pages') or [None])[0]
            h['pdf_url'] = pdf_url({'pdf_bindings':[binding]},h['page'],prefix)
            h['pdf_sha256'] = binding.get('sha256')
        h['source_pdf_identity_bound'] = all(u.get('source_pdf_identity_bound') is True for u in entries)
    for view in views:
        view['caption_unreliable'] = unreliable_caption(view['table_id'],view.get('caption'))
        if view['caption_unreliable']:
            view['semantic_admitted'] = False
            for unit in view['units']:
                unit['semantic_admitted'] = False
    relation_file = bundle / 'relationships/summary.json'
    relations = {}
    if relation_file.exists():
        data = relation_file.read_bytes(); pins.append({'path': 'relationships/summary.json', 'sha256': hashlib.sha256(data).hexdigest()})
        relations = json.loads(data)
    current_relations = bundle / 'relationships/current-bindings-v1/summary.json'
    if current_relations.exists():
        data = current_relations.read_bytes()
        pins.append({'path': 'relationships/current-bindings-v1/summary.json', 'sha256': hashlib.sha256(data).hexdigest()})
        relations['current_bindings'] = json.loads(data)
    fee_summary = bundle / 'tables/fee-context-v1/summary.json'
    if fee_summary.exists():
        data = fee_summary.read_bytes()
        pins.append({'path': 'tables/fee-context-v1/summary.json', 'sha256': hashlib.sha256(data).hexdigest()})
    counts = {'sources': len(sources), 'instruments': len(documents), 'current_tables': len(tables),
              'current_units': len(units), 'inherited_tables': len(histories),
              'inherited_manifest_records': sum(r['origin']=='historical_table_manifest' for r in inherited),
              'inherited_facts': sum(r['origin']=='inherited_fact' for r in inherited),
              'semantic_admitted': sum(contextual_statement(u)['semantic_admitted'] for u in units + overlay)}
    counts.update({'reusable_inherited':sum(u.get('source_relative_usable') is True for u in inherited_context),
        'inherited_blocked':sum(u.get('source_relative_usable') is not True for u in inherited_context),
        'new_visual_units':sum(u.get('table_pdf_visual_verified') is True and u.get('source_relative_usable') is True for u in overlay),
        'current_relation_source_bindings':relations.get('current_bindings',{}).get('source_quote_status_counts',{}).get('PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE',0)})
    counts['source_relative_units'] = counts['reusable_inherited'] + counts['new_visual_units']
    model = {'tables': views, 'sources': sources, 'documents': documents, 'relations': relations,
             'counts': counts, 'bundle_prefix': prefix}
    page = render_html(model)
    output.mkdir(parents=True)
    (output/'index.html').write_text(page, encoding='utf-8')
    manifest = {'schema': 'unified37-review-v1', 'counts': counts, 'input_pins': pins,
                'html_sha256': hashlib.sha256((output/'index.html').read_bytes()).hexdigest(),
                'provider_calls': 0, 'historical_approval_is_current_semantic_admission': False,
                'current_legal_validity_certified': False}
    (output/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return manifest


HTML = r'''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'/%3E"><title>37 nguồn · Đối chiếu bảng và quan hệ</title>
<style>:root{font-family:system-ui,sans-serif;color:#152c35;background:#f0f3f1}*{box-sizing:border-box}html,body{margin:0;width:100%;min-width:0}body{overflow-wrap:anywhere}header{padding:24px 28px;background:#173c43;color:white}h1{font-size:25px;margin:0 0 10px}h2{font-size:18px}p{line-height:1.5}.toolbar{display:flex;gap:10px;flex-wrap:wrap;padding:16px 24px;background:white;position:sticky;top:0;z-index:2}input,select,button{min-width:0;max-width:100%;font:inherit;padding:9px;border:1px solid #a4b8b4;border-radius:5px}input{flex:1 1 200px;min-width:0}.toolbar>select{flex:1 1 180px;width:180px;text-overflow:ellipsis}.toolbar>#table{flex:2 1 280px;width:280px}.toolbar>button{flex:0 1 auto}main{padding:0 24px 24px}.panes{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr) minmax(0,1fr);gap:14px}.panes>*{min-width:0;max-width:100%}.pane{overflow:auto;background:white;padding:18px;min-width:0;border-top:3px solid #28626c}pre{min-width:0;max-width:100%;white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.6 ui-monospace,monospace;background:#f5f7f6;padding:10px;max-height:70vh;overflow:auto}.warning{background:#fff0d3;border-left:4px solid #b47c14;padding:10px;white-space:pre-wrap}.meta{font-size:13px;color:#4b6468;overflow-wrap:anywhere}.unit{padding:12px 0;border-bottom:1px solid #dce4df}iframe{display:block;max-width:100%;min-width:0;width:100%;height:75vh;border:1px solid #ccd8d2}details{min-width:0;max-width:100%;overflow:auto;margin:16px 0;background:white;padding:12px}a{color:#145e74}#summary{font-size:14px}#selected{padding:14px 0}#registry{display:flex;flex-wrap:wrap;gap:8px}@media(max-width:1000px){.panes{grid-template-columns:minmax(0,1fr)}iframe{height:80vh}.toolbar{position:static}}@media(max-width:480px){header{padding:20px 16px}main{padding:0 12px 16px}.toolbar{padding:12px;gap:8px}.toolbar>input,.toolbar>select,.toolbar>#table{flex:1 1 100%;width:100%}.pane{padding:12px}}</style>
<header><h1>37 nguồn · Bảng, ngữ cảnh và PDF</h1><div id="summary"></div><p>Diễn giải kế thừa và phê duyệt cũ được giữ riêng. Không chứng nhận hiệu lực hiện hành hoặc sẵn sàng TRAIN. Text nguồn đang hiển thị là Markdown/OCR; không gắn nhãn TVPL.</p></header>
<div class="toolbar"><input id="search" placeholder="Tìm tên bảng, nội dung, văn bản…"><select id="source"><option value="">Tất cả nguồn</option></select><select id="status"><option value="">Mọi trạng thái</option><option value="risk">Cần chú ý / đang khóa</option><option value="current">Bảng hiện tại</option><option value="inherited">Bảng kế thừa</option><option value="admitted">Được nhận semantic hiện tại</option></select><select id="table"></select><button id="highrisk">Lọc mục rủi ro</button></div>
<main><div id="selected"></div><div class="panes"><section class="pane"><h2>1. Bảng / text nguồn</h2><div id="metadata"></div><pre id="raw"></pre><details><summary>Ngữ cảnh trước bảng</summary><pre id="context"></pre></details></section><section class="pane"><h2>2. Diễn giải có ngữ cảnh</h2><div id="warnings" class="warning"></div><div id="units"></div><details><summary>Diễn giải nháp cũ (không phải nghĩa đang dùng)</summary><pre id="drafts"></pre></details><details><summary>Provenance và phê duyệt kế thừa</summary><pre id="history"></pre></details></section><section class="pane"><h2>3. PDF đúng file-part</h2><p id="pdfnote"></p><a id="pdfopen" target="_blank" rel="noopener">Mở PDF ở tab mới</a><iframe id="pdf" title="PDF nguồn, số trang local"></iframe></section></div><details><summary>33 văn bản · danh mục nguồn</summary><div id="registry"></div></details><details><summary>Quan hệ pháp luật · phạm vi và giới hạn</summary><pre id="relations"></pre><p><a id="relsummary">Tổng hợp quan hệ</a> · <a id="releffects">Các quan hệ kế thừa</a> · <a id="relcoverage">Độ phủ văn bản</a></p></details></main>
<script type="application/json" id="data">__PAYLOAD__</script><script>
const D=JSON.parse(document.getElementById('data').textContent),$=id=>document.getElementById(id),text=(id,v)=>$(id).textContent=v??'',fmt=x=>typeof x==='string'?x:JSON.stringify(x??null,null,2);
text('summary',`${D.counts.instruments} văn bản / ${D.counts.sources} file · ${D.counts.current_tables} khối bảng thô · ${D.counts.inherited_facts} facts kế thừa · ${D.counts.source_relative_units} đơn vị dùng tương đối theo nguồn = ${D.counts.reusable_inherited} kế thừa + ${D.counts.new_visual_units} kiểm ảnh mới · ${D.counts.inherited_blocked} kế thừa còn khóa · ${D.counts.current_units} diễn giải nháp (không mặc nhiên dùng được) · ${D.counts.current_relation_source_bindings} quote quan hệ được nối chính xác`);
for(const s of D.sources){const o=document.createElement('option');o.value=s.source_id;o.textContent=s.source_id;$('source').append(o)}
for(const d of D.documents){const b=document.createElement('button');b.textContent=d.instrument_id;b.onclick=()=>{$('search').value=d.instrument_id;$('source').value='';filter()};$('registry').append(b)}
text('relations',fmt({nguon_ngoai_bo:D.relations.historical_effect_sources_missing_from37,dich_ngoai_bo:D.relations.historical_effect_targets_missing_from37,ket_qua:D.relations}));for(const [id,path] of [['relsummary','summary.json'],['releffects','legal-effects.jsonl'],['relcoverage','instrument-coverage.jsonl']])$(id).href=D.bundle_prefix+'/relationships/'+path;
let visible=[];function filter(preferred){const q=$('search').value.toLocaleLowerCase('vi'),s=$('source').value,status=$('status').value;visible=D.tables.filter(t=>(!s||s===t.source_id)&&(!q||fmt(t).toLocaleLowerCase('vi').includes(q))&&(!status||(status==='risk'?(t.blocked_reasons||[]).length>0:status==='admitted'?t.units.some(u=>u.semantic_admitted===true):t.layer===status)));$('table').replaceChildren();for(const t of visible){const o=document.createElement('option');o.value=t.table_id;o.textContent=t.table_id+' · '+(t.caption_unreliable?'Tiêu đề OCR chưa đủ tin cậy':t.caption||'Chưa xác minh tiêu đề');$('table').append(o)}if(preferred&&visible.some(t=>t.table_id===preferred))$('table').value=preferred;show()}
function show(){const t=visible.find(t=>t.table_id===$('table').value);if(!t){text('selected','Không có bảng khớp bộ lọc.');text('raw','');$('units').replaceChildren();$('pdf').removeAttribute('src');$('pdfopen').hidden=true;return}text('selected',`${t.table_id} · ${t.layer==='inherited'?'Kế thừa — chưa đối chiếu lại binding':'Nguồn hiện tại'} · ${t.source_id} · part ${t.part_id||'không tách'} · trang local ${t.page??'chưa rõ'}`);text('metadata',`Tiêu đề: ${t.caption_unreliable?'Tiêu đề OCR chưa đủ tin cậy (xem nguyên văn bên dưới)':t.caption||'chưa xác minh'}\nHeader: ${fmt(t.header)}\nĐơn vị có chứng cứ: ${fmt(t.unit_evidence)}\nGhi chú: ${fmt(t.notes)}\nDependency: ${fmt(t.dependencies)}\nPDF SHA-256: ${t.pdf_sha256||'chưa có'}`);$('metadata').style.whiteSpace='pre-wrap';text('raw',t.raw_table);text('context',(t.caption_unreliable?'Tiêu đề OCR chưa đủ tin cậy. Nguyên văn caption: '+t.caption+'\n':'')+t.context_before||'Chưa có ngữ cảnh đã căn chỉnh.');text('warnings',(t.blocked_reasons||[]).join('\n')||'Xem trạng thái riêng từng diễn giải.');text('history',fmt(t.inherited_records||[]));text('drafts',fmt(t.draft_units||[]));$('units').replaceChildren();for(const u of t.units){const block=document.createElement('div');block.className='unit';const p=document.createElement('p');p.textContent=u.display_statement;const m=document.createElement('div');m.className='meta';m.textContent=`${u.source_relative_usable===true?'Dùng tương đối theo nguồn; chưa phải TRAIN':u.semantic_admitted?'Được nhận semantic hiện tại':'Chưa được nhận semantic'} · phê duyệt kế thừa: ${u.inherited_review||u.review_status||'không có'} · identity PDF: ${u.source_pdf_identity_bound===true?'đã nối':'xem binding'} · kiểm ảnh mới: ${u.table_pdf_visual_verified===true||u.new_visual_fidelity_verified===true?'có':'không'}\n${(u.blocked_reasons||[]).join('; ')}`;block.append(p,m);if(u.context_dependencies){const de=document.createElement('details'),su=document.createElement('summary'),pr=document.createElement('pre');su.textContent='Điều kiện / ngoại lệ / định nghĩa liên quan';pr.textContent=fmt(u.context_dependencies);de.append(su,pr);block.append(de)}$('units').append(block)}if(!t.units.length){text('units','Chưa có diễn giải tương ứng.')}text('pdfnote',t.current_source_binding_verified?'Binding hiện tại đã xác minh theo artifact.':'Vị trí PDF ứng viên để đối chiếu; chưa chứng nhận trang điều khoản/bảng hoặc edition kế thừa.');$('pdfopen').hidden=!t.pdf_url;if(t.pdf_url){$('pdfopen').href=t.pdf_url;$('pdf').src=t.pdf_url}else{$('pdf').removeAttribute('src');text('pdfnote','Chưa xác minh file-part/trang phù hợp.')}}
$('search').oninput=()=>filter();$('source').onchange=()=>filter();$('status').onchange=()=>filter();$('table').onchange=show;$('highrisk').onclick=()=>{$('search').value='';$('source').value='';$('status').value='risk';filter()};filter((D.tables.find(t=>t.source_id==='TT-155-2025-BTC'&&t.layer==='current')||{}).table_id);
</script></html>'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, default=Path('data/laws/unified37/v1'))
    parser.add_argument('--output', type=Path, help='New immutable review directory; defaults to bundle/review')
    args = parser.parse_args()
    print(json.dumps(build_review(args.bundle, args.output), ensure_ascii=False, indent=2))
