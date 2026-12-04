"""Read-only corpus/source audit; writes only this report directory."""
from pathlib import Path
import hashlib
import json

ROOT = Path('C:/PROJECT/GP')
OUT = ROOT / 'reports/v83-quality-improvement/tt65-structure-audit-v1'
CORPUS = ROOT / 'reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'
MD = Path('C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/documents/normative/TT-65-2024-BCA.md')
CLEAN = ROOT / 'data/laws/preprocessed/clean_gemini_9router_20260908/TT-65-2024-BCA.clean.md'
PDF = ROOT / 'data/laws/raw/LAW-TTATGTDB-2024_bundle/TT-65-2024-BCA.pdf'
ID = 'TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027'
HEADING = '4. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra kiến thức pháp luật theo mô phỏng đạt yêu cầu:'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def fileinfo(path):
    data = path.read_bytes()
    return {'path': str(path), 'sha256': digest(data), 'byte_length': len(data)}

raw = CORPUS.read_bytes()
offset = 0
rows = []
for line_no, line in enumerate(raw.splitlines(keepends=True), 1):
    row = json.loads(line)
    rows.append(row)
    if row['chunk_id'] == ID:
        chunk = row
        corpus_line = {'line_1_based': line_no, 'byte_start': offset, 'byte_end_exclusive': offset+len(line), 'raw_line_sha256': digest(line)}
    offset += len(line)
text = chunk['text']
start = text.index('Thời gian kiểm tra không quá 10 phút.')
body = text[start:]

def span(source, value):
    s = source.index(value)
    return {'unicode_codepoint_start': s, 'unicode_codepoint_end_exclusive': s+len(value), 'utf8_byte_start': len(source[:s].encode('utf-8')), 'utf8_byte_end_exclusive': len(source[:s+len(value)].encode('utf-8')), 'line_start_1_based': source[:s].count('\n')+1, 'line_end_1_based': source[:s+len(value)].count('\n')+1}

md_text = MD.read_bytes().decode('utf-8')
clean_text = CLEAN.read_bytes().decode('utf-8')
sources = []
for p in (MD, CLEAN):
    s = p.read_bytes().decode('utf-8')
    loc = span(s, body)
    a = loc['unicode_codepoint_start']
    b = loc['unicode_codepoint_end_exclusive']
    sources.append({**fileinfo(p), 'body_span': loc, 'exact_body_match': True, 'missing_pdf_heading': HEADING not in s, 'context_before': s[max(0,a-250):a], 'context_after': s[b:b+180]})

report = {
    'audit_version': 'tt65-structure-audit-v1',
    'scope': 'Read-only audit. No corpus/gold/runtime/source edits, providers, deployment, graph update, or legal-validity decision.',
    'finding': 'OCR/source markdown omits the entire clause 4 heading, while preserving clause 4 body. Consequently its body is merged into clause 3 point e metadata in pinned chunk 0027. This is upstream missing structural OCR text with downstream chunk identity misclassification, not a wholly missing simulation paragraph or a splitter-only failure.',
    'corpus': {**fileinfo(CORPUS), 'row_count':len(rows), 'chunk_line':corpus_line},
    'pinned_chunk': {'chunk_id':ID, 'content_hash':chunk['content_hash'], 'article_path':chunk['article_path'], 'page_start':chunk['page_start'], 'page_end':chunk['page_end'], 'source_md':chunk['source_md'], 'text_sha256':digest(text.encode('utf-8')), 'text_length_codepoints':len(text), 'simulation_body_span':span(text,body), 'context_before_body':text[max(0,start-220):start], 'simulation_body':body},
    'article6_chunk_ids':[r['chunk_id'] for r in rows if r['doc_id']=='TT-65-2024-BCA' and r.get('article_path',{}).get('article')=='Điều 6'],
    'source_markdown':sources,
    'pdf': {**fileinfo(PDF), 'clean_source_pdf':fileinfo(ROOT/'data/laws/preprocessed/clean_gemini_9router_20260908/source_pdfs/TT-65-2024-BCA.pdf'), 'workspace_source_pdf':fileinfo(Path('C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2/sources/pdfs/TT-65-2024-BCA.pdf')), 'page_count':9, 'visually_reviewed_pdf_pages_1_based':[3,4], 'printed_page_labels':[3,4], 'render_method':'PyMuPDF 1.27.2.3, matrix 1.5 x 1.5 (Poppler unavailable)', 'page3_observation':'Article 6 clause 3 point e ends at bottom of printed page 3 with theory score 41/45 and disqualifying question rule.', 'page4_observation':'Printed page 4 begins with numbered clause 4 heading followed by simulation paragraph; clause 5 and Article 7 follow separately.', 'clause4_heading_visual_transcription':HEADING},
    'proposed_overlay_locator': {'status':'proposal_only_not_installed', 'locator_kind':'existing_chunk_subspan', 'doc_id':'TT-65-2024-BCA', 'requested_article':'6', 'requested_clause':'4', 'backing_chunk_id':ID, 'backing_chunk_text_sha256':digest(text.encode('utf-8')), 'backing_content_hash':chunk['content_hash'], 'backing_text_span':span(text,body), 'body_sha256':digest(body.encode('utf-8')), 'source_md_sha256':digest(MD.read_bytes()), 'source_md_body_span':span(md_text,body), 'source_pdf_sha256':digest(PDF.read_bytes()), 'pdf_page_1_based':4, 'source_structure_evidence':'Original PDF visual numbered heading; absent in OCR markdown', 'constraints':['Use as locator evidence only; do not invent a clause4 chunk ID.', 'Do not present the whole e0027 body as clause4.', 'Hash mismatch must reject the locator.', 'Overlay does not decide whether the original provision remains legally applicable after amendment.']},
    'graph_check': 'graphify command unavailable on PATH; configured Python -m graphify query corpus chunk clean returned parser/splitter sources but no TT65 document evidence. No graph writes performed.',
}
(OUT/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'body_span':report['pinned_chunk']['simulation_body_span'],'md_body_span':sources[0]['body_span'],'corpus_line':corpus_line,'corpus_sha256':report['corpus']['sha256']},ensure_ascii=False,indent=2))
