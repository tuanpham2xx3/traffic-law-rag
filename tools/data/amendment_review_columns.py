"""Three-source review presentation; source roles never inferred from field names."""
import html
import re
from functools import lru_cache
from pathlib import Path
from tools.data.amendment_content_diff import content_diff, render_diff

BODY_ROOT = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/vietnamese-bodies-v3')


def same_source_document(source_id, document_id):
    return re.sub(r'-PART\d+$', '', source_id) == document_id


@lru_cache(maxsize=None)
def saved_tvpl(doc):
    path = BODY_ROOT / doc / 'body.txt'
    if not path.exists():
        return None
    return path.read_text(encoding='utf8')


def tvpl_panel(packet):
    if packet.get('kind') == 'target_edition_difference':
        return packet['source_text'], 'Đoạn TVPL đã lưu để đối chiếu với OCR; không tự chứng nhận cùng edition.'
    text = saved_tvpl(packet['document'])
    if text is None:
        return '', 'Chưa lưu được text TVPL của văn bản này. Không dùng text PDF hay điều khoản sửa đổi để giả làm TVPL.'
    if packet.get('kind') == 'source_internal_reference_conflict':
        match = re.search(r'Điều\s*18\.', text)
        if match:
            end = re.search(r'Điều\s*19\.', text[match.end():])
            return text[match.start():match.end() + end.start() if end else len(text)], 'Điều18 trong bản TVPL đã lưu; giữ nguyên dẫn chiếu của nguồn.'
    identity = packet['provision']
    # Appendix/form headings only: references inside an operative sentence are
    # not accepted as payload locations. Multiple matches remain candidates.
    appendix = re.search(r'Phụ lục(?: số)?\s+([IVXLCDM]+|\d+)\b', identity, re.I)
    form = re.search(r'Mẫu(?: số)?\s*(\d+)(/\d+)?\b', identity, re.I)
    active_appendix = None
    starts = []
    offset = 0
    for line in text.splitlines(keepends=True):
        clean = line.strip().lstrip('#* ').lower()
        header = re.match(r'^phụ lục(?: số)?\s+([ivxlcdm]+|\d+)\b', clean)
        if header:
            active_appendix = header[1].upper()
            if not form and appendix and active_appendix == appendix[1].upper():
                starts.append(offset)
        heading_form = re.match(r'^mẫu(?: số)?\s*(\d+)(/\d+)?\b', clean)
        if (form and heading_form and int(form[1]) == int(heading_form[1])
                and (not form[2] or form[2] == heading_form[2])
                and (not appendix or active_appendix == appendix[1].upper())):
            starts.append(offset)
        offset += len(line)
    if len(starts) == 1:
        start = starts[0]
        return text[start:start + 14000], 'Vị trí heading ứng viên trong TVPL đã lưu; tối đa14.000 ký tự, chưa xác nhận đủ toàn bộ bảng/mẫu.'
    return text[:14000], ('Chưa ghép được duy nhất heading phụ lục/mẫu. Hiện đầu văn bản TVPL đã lưu (tối đa14.000 ký tự), không phải đoạn đã căn chỉnh; không dùng để duyệt nội dung bảng.')


def render_columns(packet, links):
    tvpl, note = tvpl_panel(packet)
    kind = packet.get('kind')
    diff = content_diff(packet['comparison_text'], tvpl,
        aligned=kind in {'target_edition_difference', 'source_internal_reference_conflict'},
        allow_context=kind == 'target_edition_difference')
    ocr_note = 'Ngữ cảnh OCR đã lưu; có thể là trích đoạn.'
    if packet.get('comparison_source_note'):
        ocr_note = packet['comparison_source_note']
    if not packet['comparison_text']:
        ocr_note = 'Chưa ghép được duy nhất đoạn OCR của mục này.'
    if packet.get('id') == 'gap_ef93ff753bba502c18894a51':
        ocr_note = 'Text trích trực tiếp PDF, không phải một bản OCR đã được nghiệm thu.'
    pdfs = [link for link in links if '.pdf' in link['url'].split('#')[0].lower()]
    if pdfs:
        options = ''.join('<option value="' + html.escape(link['url'], quote=True) + '">' + html.escape(link['label']) + '</option>' for link in pdfs)
        first = html.escape(pdfs[0]['url'], quote=True)
        pdf = ('<label>Chọn nguồn PDF <select class="pdf-choice">' + options + '</select></label>'
            '<p class="source-note">Vị trí ứng viên/chưa xác minh trang được ghi trên tên nguồn. '
            '<a class="pdf-new-tab" target="_blank" rel="noopener" href="' + first + '">Mở tab riêng</a></p>'
            '<iframe class="source-pdf" title="Văn bản PDF gốc" src="about:blank" data-src="' + first + '" loading="lazy"></iframe>')
    else:
        pdf = '<p>Chưa có PDF đã gắn cho mục này. Các link nguồn bên trên vẫn được giữ; không nhúng DOCX như PDF.</p>'
    return ('<div class="three-source" data-content-status="' + diff['status'] + '"><section><h3>1. OCR — phần khác nội dung</h3><p class="source-note">' + html.escape(ocr_note) + '</p>' +
        render_diff(diff, 'ocr') + '<details><summary>Xem toàn đoạn OCR / text nguồn</summary><pre>' +
        html.escape(packet['comparison_text']) + '</pre></details></section><section><h3>2. TVPL — phần khác nội dung</h3><p class="source-note">' +
        html.escape(note) + '</p>' + render_diff(diff, 'tvpl') + '<details><summary>Xem toàn đoạn TVPL</summary><pre>' + html.escape(tvpl) +
        '</pre></details></section><section class="pdf-column"><h3>3. Văn bản gốc (PDF)</h3>' + pdf + '</section></div>')


VIEWER_SCRIPT = '''<script>
document.body.classList.add('hide-equivalent');
const diffToggle=document.createElement('button');
diffToggle.textContent='Hiện/ẩn mục chỉ khác hình thức hoặc đã khớp nội dung';
diffToggle.onclick=()=>document.body.classList.toggle('hide-equivalent');
document.querySelector('h1').after(diffToggle);
document.querySelectorAll('.review-case').forEach(item=>{
  const panel=item.querySelector('.three-source');
  if(panel?.dataset.contentStatus==='equivalent_in_compared_scope'&&!item.classList.contains('conflict')){
    item.classList.add('content-equivalent');
    item.querySelector('summary').append(' · Không khác nội dung trong phạm vi đối chiếu');
  }
});
document.querySelectorAll('.review-case').forEach(item=>{
  const frame=item.querySelector('.source-pdf'),choice=item.querySelector('.pdf-choice');
  if(!frame)return;
  function sync(){frame.src=item.open?frame.dataset.src:'about:blank'}
  item.addEventListener('toggle',sync);
  choice.addEventListener('change',()=>{frame.dataset.src=choice.value;item.querySelector('.pdf-new-tab').href=choice.value;sync()});
});
document.querySelectorAll('.group').forEach(group=>group.addEventListener('toggle',()=>{
  group.querySelectorAll('.review-case[open] .source-pdf').forEach(frame=>frame.src=group.open?frame.dataset.src:'about:blank');
}));
</script>'''

VIEWER_CSS = '''.three-source{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,1.35fr);gap:18px;align-items:start}.three-source>section{min-width:0}.three-source pre{max-height:76vh;overflow:auto;padding:12px;background:#f6f9f9}.source-note{font-size:13px;color:#52646b}.source-pdf{width:100%;height:78vh;min-height:560px;border:1px solid #ccd8da;background:#eef2f2}.pdf-choice{width:100%;padding:9px}body{max-width:1900px}.decision{padding:12px;background:#edf5f5}.decision textarea{display:block;width:100%;min-height:60px;margin-top:8px}@media(max-width:1050px){.three-source{grid-template-columns:minmax(0,1fr)}.three-source pre{max-height:45vh}.source-pdf{height:70vh;min-height:420px}}'''
