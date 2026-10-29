"""Only d/đ legal locator ambiguities go to the human; retain all other decisions."""
import hashlib
import html
import json
import re
from collections import Counter
from pathlib import Path

from tools.data.run_amendment_final_review import BASE, load
from tools.data.amendment_content_diff import basic_resolution


def is_locator_dd(hunk):
    return ({hunk['ocr'].strip(), hunk['tvpl'].strip()} == {'d', 'đ'}
            and re.search(r'điểm\s*$', hunk['ocr_display'][0], re.I) is not None)


def main():
    out = BASE / 'dd-only-review-v1'
    out.mkdir(exist_ok=False)
    audit_path = BASE / 'content-audit-v2/audit.json'
    records = load(audit_path)
    items = {row['packet']['id']: row for group in load(BASE / 'final-acceptance-v13/review-items.json') for row in group['items']}
    manual = {}
    owned = []
    for record in records:
        for hunk in record['result']['hunks']:
            # Reuse the raw exact reviewer packet; retain formatting-only old
            # hunks as provenance, never present them as content defects.
            if is_locator_dd(hunk):
                key = hashlib.sha256(json.dumps([record['document'], hunk['ocr_display'], hunk['tvpl_display']], ensure_ascii=False).encode()).hexdigest()[:20]
                row = manual.setdefault(key, {'id': 'dd-' + key, 'document': record['document'],
                    'hunk': hunk, 'affected_packet_ids': [], 'links': items[record['id']]['links'],
                    'reviewer': 'pending_human', 'admitted': False})
                row['affected_packet_ids'].append(record['id'])
                continue
            lexical = basic_resolution(hunk)
            changed = hunk['ocr'] + hunk['tvpl']
            if lexical:
                verdict = 'agent_accepted_lexical_revision_proposal'
            elif not re.search(r'\w', changed, re.UNICODE):
                verdict = 'agent_keep_original_punctuation_no_corpus_change'
            else:
                verdict = 'agent_keep_original_block_unverified_change'
            owned.append({'packet_id': record['id'], 'hunk': hunk, 'decision': verdict,
                'reason': 'Agent owns this item per user instruction; do not infer a source correction from incomplete context.',
                'lexical_proposal': lexical, 'reviewer': 'Codex', 'source_modified': False, 'admitted': False})
        if record['result']['status'] == 'unaligned':
            owned.append({'packet_id': record['id'], 'decision': 'agent_keep_original_block_alignment_or_payload',
                'reason': 'No aligned authoritative payload pair. Preserve source and prevent admission; no human action requested.',
                'reviewer': 'Codex', 'source_modified': False, 'admitted': False})
    cards = []
    for row in manual.values():
        hunk = row['hunk']
        columns = []
        for label, side in [('OCR', 'ocr'), ('TVPL', 'tvpl')]:
            before, changed, after = hunk[side + '_display']
            columns.append('<section><h3>' + label + '</h3><p>' + html.escape(before) + '<mark>' + html.escape(changed) + '</mark>' + html.escape(after) + '</p></section>')
        pdf_links = [link for link in row['links'] if '.pdf' in link['url'].split('#')[0].lower()]
        options = ''.join('<option value="' + html.escape(link['url'], quote=True) + '">' + html.escape(link['label']) + '</option>' for link in pdf_links)
        first = pdf_links[0]['url'] if pdf_links else ''
        pdf = '<section><h3>PDF gốc</h3><select class="pdf-choice">' + options + '</select><p><a class="pdf-open" target="_blank" href="' + html.escape(first, quote=True) + '">Mở tab riêng</a> · Trang chưa xác minh thì tìm bằng nội dung cạnh bên.</p><iframe title="PDF gốc đối chiếu d đ" src="' + html.escape(first, quote=True) + '"></iframe></section>'
        cards.append('<article data-id="' + row['id'] + '"><h2>' + html.escape(row['document']) + ' — ký hiệu điểm d / đ</h2><div class="columns">' + ''.join(columns) + pdf + '</div><label>Đối chiếu PDF, chọn chữ đúng: <select class="decision"><option value="">Chưa duyệt</option><option value="d">d</option><option value="đ">đ</option><option value="uncertain">Chưa rõ — giữ khóa</option></select></label><textarea placeholder="Ghi chú (nếu cần)"></textarea></article>')
    page = '''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Chỉ duyệt d / đ</title><style>*{box-sizing:border-box;overflow-wrap:anywhere}body{font:16px/1.65 system-ui;margin:24px;background:#f3f7f7;color:#16303a}article{background:white;padding:24px;border:1px solid #ccd8da;border-radius:12px}.columns{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,1.5fr);gap:24px}.columns section{min-width:0}mark{background:#ffe486}iframe{width:100%;height:68vh;border:1px solid #ccd8da}select,button{padding:10px;font:inherit;max-width:100%}textarea{display:block;width:100%;min-height:70px;margin-top:12px}button{margin:16px 0}@media(max-width:1000px){.columns{grid-template-columns:minmax(0,1fr)}}</style><h1>Chỉ duyệt ký hiệu d / đ</h1><p>Các mục khác do agent tự xử lý, không cần mày duyệt. Chọn chữ đúng theo PDF; chưa rõ thì giữ khóa.</p>''' + ''.join(cards) + '''<p id="progress"></p><button id="download">Tải quyết định d / đ</button><script>
const key='gp-dd-only-v1';let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch{}
function rows(){return [...document.querySelectorAll('article')].map(a=>({id:a.dataset.id,decision:a.querySelector('.decision').value,note:a.querySelector('textarea').value}))}
function save(){let r=rows();localStorage.setItem(key,JSON.stringify(Object.fromEntries(r.map(x=>[x.id,x]))));progress.textContent=r.filter(x=>x.decision).length+'/'+r.length+' mục đã duyệt'}
document.querySelectorAll('article').forEach(a=>{let r=saved[a.dataset.id];if(r){a.querySelector('.decision').value=r.decision||'';a.querySelector('textarea').value=r.note||''}a.querySelector('.decision').onchange=save;a.querySelector('textarea').oninput=save;let p=a.querySelector('.pdf-choice');p.onchange=()=>{a.querySelector('iframe').src=p.value;a.querySelector('.pdf-open').href=p.value}});save();
download.onclick=()=>{const b=new Blob([JSON.stringify({schema:'dd-only-review-v1',source_promoted:false,decisions:rows()},null,2)],{type:'application/json'});let a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='dd-review-decisions.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};
</script></html>'''
    (out / 'review.html').write_text(page, encoding='utf8')
    summary = {'manual_unique_dd_cases': len(manual), 'manual_occurrences': sum(len(x['affected_packet_ids']) for x in manual.values()),
        'other_items_owned_by_agent': len(owned), 'agent_dispositions': dict(Counter(x['decision'] for x in owned)),
        'source_modified': False, 'admitted': False}
    for name, data in [('manual-cases', list(manual.values())), ('agent-decisions', owned), ('summary', summary)]:
        (out / (name + '.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    (out / 'manifest.json').write_text(json.dumps({'inputs': {str(audit_path): hashlib.sha256(audit_path.read_bytes()).hexdigest()},
        'outputs': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}}, indent=2), encoding='utf8')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
