"""Offline, escaped Vietnamese query/atom review; no network dependencies."""
import html
import json
from collections import Counter
from urllib.parse import urlsplit,urlunsplit


def esc(value):return html.escape(str(value),quote=True)


def physical_page(value):
    if type(value) is int:return value if value>0 else None
    if isinstance(value,str) and value.isascii() and value.isdigit() and int(value)>0:return int(value)
    return None


def source_info(row,inventory,atom=False):
    source=inventory.get(row.get('source_id') if atom else row.get('positive_chunk_id'),{})
    locator=row.get('source_locator') or {}
    doc=row.get('doc_id') or source.get('doc_id') or 'Chưa rõ văn bản'
    pdf=locator.get('canonical_pdf_id') or source.get('canonical_pdf_id') or 'Chưa rõ PDF'
    page=physical_page(locator.get('page_start',source.get('page_start')))
    url=locator.get('pdf_url') or source.get('pdf_url') or ''
    try:
        parts=urlsplit(url)
        url=urlunsplit((parts.scheme,parts.netloc,parts.path,parts.query,'page='+str(page) if page else '')) if parts.scheme.lower() in ('http','https') and parts.netloc else ''
    except (TypeError,ValueError):url=''
    return str(doc),str(pdf),page,url


def options(values):
    return '<option value="">Tất cả</option>'+''.join('<option value="'+esc(v)+'">'+esc(v)+'</option>' for v in sorted(set(values)))


def render_review(summary,queries,atoms,inventory,accepted_query_ids,covered_atom_ids,quarantine):
    accepted=set(accepted_query_ids);covered=set(covered_atom_ids)
    blocked=summary.get('dataset_admission')=='BLOCKED_BY_SOURCE_INTEGRITY'
    if blocked:accepted=set()
    notice='<p role="alert"><strong>ĐANG KHÓA DỮ LIỆU: lỗi gán nguồn / Điều / split. Không dùng bất kỳ checkpoint nào để train trước khi sửa edition nguồn và kiểm lại.</strong></p>' if blocked else ''
    reasons={}
    for row in quarantine:
        if row.get('kind') in (None,'positive','query'):
            reasons.setdefault(row.get('id'),[]).extend(row.get('reasons',[]))
    cards=[];facets={'doc':[],'pdf':[],'topic':[]};counts=Counter()
    labels={'accepted':'Đã nhận','quarantine':'Cách ly / chưa nhận','covered':'Đã phủ','missing':'Còn thiếu','excluded':'Chưa đủ điều kiện'}
    for is_atom,rows in ((False,queries),(True,atoms)):
        for row in rows:
            rid=row.get('atom_id' if is_atom else 'id','unknown')
            status=('covered' if row.get('coverage')=='covered' or rid in covered else 'missing') if is_atom and row.get('qualified') is True else 'excluded' if is_atom else 'accepted' if rid in accepted else 'quarantine'
            doc,pdf,page,url=source_info(row,inventory,is_atom)
            topic=str(row.get('topic') or 'Chưa rõ chủ đề')
            for key,value in (('doc',doc),('pdf',pdf),('topic',topic)):facets[key].append(value)
            counts[status]+=1
            atom_ids=[rid] if is_atom else row.get('atom_ids',[])
            attrs={'type':'atom' if is_atom else 'query','status':status,'doc':doc,'pdf':pdf,'topic':topic,
                   'page':page or '','atom':' '.join(str(a) for a in atom_ids),'search':json.dumps(row,ensure_ascii=False)+' '+doc+' '+pdf}
            cards.append('<article class="card" '+' '.join('data-'+k+'="'+esc(v)+'"' for k,v in attrs.items())+(' hidden' if is_atom else '')+'>')
            cards.append('<div class="meta"><span class="badge">'+esc(labels[status])+'</span> '+esc(rid)+'</div>')
            cards.append('<h2>'+esc(row.get('fact') if is_atom else row.get('query',row.get('question','')) )+'</h2>')
            if not is_atom and row.get('answer'):cards.append('<p>'+esc(row['answer'])+'</p>')
            cards.append('<p class="meta">'+esc(doc)+' · '+esc(topic)+' · '+('Trang PDF '+str(page) if page else 'Trang PDF chưa xác minh')+'</p>')
            cards.append('<p><a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">Mở PDF nguồn'+(' — trang '+str(page) if page else '')+'</a></p>' if url else '<p class="unknown">Chưa có URL PDF đã xác minh.</p>')
            facts=[{'fact':row.get('fact',''),'quote':row.get('quote','')}] if is_atom else row.get('required_facts',[])
            for fact in facts:
                if isinstance(fact,dict):
                    cards.append('<div class="fact"><p>'+esc(fact.get('fact',''))+'</p><blockquote>'+esc(fact.get('quote',''))+'</blockquote></div>')
                else:cards.append('<p>'+esc(fact)+'</p>')
            note=row.get('qualification_reason') if is_atom else '; '.join(str(r) for r in reasons.get(rid,[]))
            if not note and status=='quarantine':note='Chưa được nhận vào edition; xem kết quả audit.'
            if note:cards.append('<p class="note">'+esc(note)+'</p>')
            cards.append('<details><summary>Metadata và provenance</summary><pre>'+esc(json.dumps(row,ensure_ascii=False,indent=2))+'</pre></details></article>')
    totals=' · '.join(labels[k]+': '+str(counts[k]) for k in labels)
    controls='<label>Chế độ<select id="mode"><option value="query">Câu hỏi</option><option value="atom">Ý luật / atom</option><option value="all">Tất cả</option></select></label>'
    controls+='<label class="wide">Tìm kiếm không cần dấu<input id="search" type="search" placeholder="Câu hỏi, trích dẫn, mã nguồn…"></label>'
    for key,label in (('doc','Văn bản'),('pdf','PDF'),('topic','Chủ đề')):
        controls+='<label>'+label+'<select id="'+key+'">'+options(facets[key])+'</select></label>'
    controls+='<label>Trạng thái<select id="status"><option value="">Tất cả</option>'+''.join('<option value="'+k+'">'+v+'</option>' for k,v in labels.items())+'</select></label>'
    controls+='<label>Trang PDF<input id="page" type="number" min="1" placeholder="Số trang vật lý"></label><label>Mã atom<input id="atom" type="search" placeholder="atom_…"></label>'
    return '''<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Duyệt dữ liệu reranker</title><style>
*{box-sizing:border-box}body{font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;color:#182a31;background:#f5f7f8;margin:0}main{max-width:1150px;margin:auto;padding:24px}h1{font-size:1.7rem}h2{font-size:1.1rem;overflow-wrap:anywhere}.filters{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;background:white;padding:18px;border:1px solid #ccd5da;border-radius:8px}label{display:flex;flex-direction:column;font-size:.9rem;gap:5px}.wide{grid-column:span 3}input,select{font:inherit;padding:9px;width:100%;min-width:0;border:1px solid #9eafb8;border-radius:4px}.card{background:white;border:1px solid #ccd5da;border-radius:8px;padding:20px;margin:16px 0}.card[hidden]{display:none}.meta{color:#526671;font-size:.9rem}.badge{font-weight:650;display:inline-block;padding:3px 8px;background:#e8eff3;border-radius:4px}.fact{border-top:1px solid #e6ebee;margin-top:14px}blockquote{white-space:pre-wrap;overflow-wrap:anywhere;border-left:3px solid #417a82;background:#f0f6f6;margin:8px 0;padding:12px}.note,.unknown{color:#845313}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.85rem}summary{cursor:pointer}a{color:#065e8c}#count{font-weight:650}button{font:inherit;padding:6px 12px;cursor:pointer}@media(max-width:650px){main{padding:12px}.filters{grid-template-columns:repeat(2,minmax(0,1fr));padding:12px}.wide{grid-column:span 2}.card{padding:14px}h1{font-size:1.35rem}}
</style></head><body><main><h1>Duyệt dữ liệu reranker</h1>'''+notice+'''<p>Nhãn Silver theo nguồn đã rà soát; không chứng nhận pháp luật hiện hành hoặc dữ liệu sẵn sàng train.</p><p>'''+esc(totals)+'''</p><div class="filters">'''+controls+'''</div><p id="count" aria-live="polite"></p><button type="button" id="reset">Xóa bộ lọc</button><details><summary>Tổng kết audit</summary><pre>'''+esc(json.dumps(summary,ensure_ascii=False,indent=2))+'''</pre></details><section id="cards">'''+''.join(cards)+'''</section></main><script>
(()=>{const ids=['search','doc','pdf','topic','status','page','atom','mode'];const ui=Object.fromEntries(ids.map(id=>[id,document.getElementById(id)]));const cards=[...document.querySelectorAll('.card')];const norm=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[đĐ]/g,'d').toLowerCase();function filter(){let count=0;for(const card of cards){const d=card.dataset;const show=(ui.mode.value==='all'||d.type===ui.mode.value)&&(!ui.search.value||norm(d.search).includes(norm(ui.search.value)))&&['doc','pdf','topic','status','page'].every(k=>!ui[k].value||d[k]===ui[k].value)&&(!ui.atom.value||norm(d.atom).includes(norm(ui.atom.value)));card.hidden=!show;if(show)count++;}document.getElementById('count').textContent='Hiển thị '+count+' / '+cards.length+' mục (theo bộ lọc và chế độ).';}ids.forEach(id=>ui[id].addEventListener('input',filter));document.getElementById('reset').addEventListener('click',()=>{ids.forEach(id=>ui[id].value=id==='mode'?'query':'');filter();});filter();})();
</script></body></html>'''
