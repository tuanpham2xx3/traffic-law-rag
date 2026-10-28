"""Source-locked ND176 pilot: five cached image reviews plus Codex visual review.

Creates an unapproved draft and preserves every correction. Not train admission.
"""
import hashlib
import json
from pathlib import Path

from traffic_corpus.ingestion.frontmatter import build_markdown_file
from traffic_corpus.ingestion.clean import format_headings
from traffic_corpus.ingestion.gemini_ocr_review import NineRouterOcrReviewer, ReviewerConfig
from traffic_corpus.ingestion.ocr_v2 import _page_png
from tools.data.source_ocr_patches import apply_page_patches

BASE = Path('reports/reranker-balanced-v1/source-expansion-v1')
RUN = BASE / 'ocr-runs/source-expansion-nd176-reviewed-v1'
OUT = BASE / 'clean-pilot-nd176-v3'
PDF = BASE / 'S1-discovery-v6/raw/nd-176-2024/176-nd.signed.pdf'
SHA = '23705e4c5feac319726879b4a976fcd41b31bb5850ec38594e29735a0e86889b'

PAGE6 = '''# Chương IV. ĐIỀU KHOẢN THI HÀNH
## Điều 8. Hiệu lực thi hành
Nghị định này có hiệu lực thi hành kể từ ngày 01 tháng 01 năm 2025.

## Điều 9. Tổ chức thực hiện
1. Bộ Công an có trách nhiệm hướng dẫn và tổ chức thực hiện việc quản lý, sử dụng kinh phí thu từ xử phạt vi phạm hành chính về trật tự, an toàn giao thông đường bộ và đấu giá biển số xe sau khi nộp vào ngân sách nhà nước trong Công an nhân dân.
2. Bộ, cơ quan ngang bộ, cơ quan thuộc Chính phủ, Ủy ban nhân dân tỉnh, thành phố trực thuộc trung ương trong phạm vi chức năng, nhiệm vụ, quyền hạn của mình có trách nhiệm thực hiện quy định tại Nghị định này.
3. Bộ trưởng, Thủ trưởng cơ quan ngang bộ, Thủ trưởng cơ quan thuộc Chính phủ, Chủ tịch Ủy ban nhân dân tỉnh, thành phố trực thuộc trung ương chịu trách nhiệm thi hành Nghị định này.
'''


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    if hashlib.sha256(PDF.read_bytes()).hexdigest() != SHA:
        raise ValueError('source PDF identity mismatch')
    rows = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((RUN/'raw_candidates/ND-176-2024').glob('*.json'))]
    assert [r['page'] for r in rows] == [1, 2, 3, 4, 5, 6]
    cache = Path('data/laws/preprocessed/_runs/ocr_v2/_cache/gemini')
    blocks, ledger, unresolved, provenance = [], [], [], []
    for row in rows:
        page = row['page']
        text = row['text']
        if page < 6:
            image = _page_png(PDF, page, dpi=250)
            reviewer = NineRouterOcrReviewer(ReviewerConfig(model='ag/gemini-3.8-flash-high'))
            key = reviewer._cache_key(doc_id='ND-176-2024', page=page, text=text, extract_method=row['method'], image_png=image)
            review = json.loads((cache/(key+'.json')).read_text(encoding='utf-8'))
            assert review['doc_id'] == 'ND-176-2024' and review['page'] == page
            assert review['cache_key'] == key and review['actual_model'] == 'gemini-3.8-flash-n'
            text, patches = apply_page_patches(text, review['issues'])
            ledger.extend(dict(p, page=page, reviewer='Gemini image review') for p in patches)
            unresolved.extend(dict(p, page=page) for p in patches if p['status']=='unresolved')
            provenance.append(dict(page=page, reviewer='Gemini + Codex visual check', cache_key=key,
                                   cache_sha256=hashlib.sha256((cache/(key+'.json')).read_bytes()).hexdigest(),
                                   image_sha256=hashlib.sha256(image).hexdigest(), requested_model=review['requested_model'],
                                   actual_model=review['actual_model'], usage=review.get('usage', {})))
        else:
            ledger.append(dict(page=6, reviewer='Codex visual transcription', original=text, suggestion=PAGE6,
                               status='applied_to_review_draft', reason='Restore reading order from source image; recipient list and signature are non-normative furniture.'))
            text = PAGE6
            review6_path = BASE/'pilot-page6-low-v1.jsonl'
            review6 = json.loads(review6_path.read_text(encoding='utf-8').strip())
            assert review6['doc_id'] == 'ND-176-2024' and review6['page'] == 6
            assert review6['requested_model'] == 'ag/gemini-3.8-flash-low' and review6['actual_model'] == 'gemini-3.8-flash-n'
            provenance.append(dict(page=6, reviewer='Codex visual transcription', image_path='tmp/pdfs/source-expansion-nd176/page-6.png',
                                   image_sha256=hashlib.sha256(Path('tmp/pdfs/source-expansion-nd176/page-6.png').read_bytes()).hexdigest(),
                                   gemini_review_sha256=hashlib.sha256(review6_path.read_bytes()).hexdigest(),
                                   gemini_review=review6))
        if page == 1:
            for original, suggestion in [('lLuệi\n',''), ('ăn cứ Luật','Căn cứ Luật')]:
                if original in text:
                    ledger.append(dict(page=page, reviewer='Codex visual check', original=original, suggestion=suggestion, status='applied_to_review_draft'))
                    text=text.replace(original,suggestion,1)
            start = text.find('CÔNG THÔNG TÌN ĐIỆN TỬ CHÍNH PHÙ')
            end = text.find('Căn cứ Luật', start)
            if start >= 0 and end > start:
                ledger.append(dict(page=1, reviewer='Codex visual check', original=text[start:end], suggestion='', status='applied_to_review_draft', reason='Remove incoming stamp furniture, not legal text.'))
                text=text[:start]+text[end:]
            for original, suggestion in [('**ngày 25 tháng 6 năm 2015**,','**ngày 25 tháng 6 năm 2015**;'),
                                          ('**ngày 27 tháng 6 năm 2024**,','**ngày 27 tháng 6 năm 2024**;')]:
                if original in text:
                    ledger.append(dict(page=page, reviewer='Codex visual check', original=original, suggestion=suggestion, status='applied_to_review_draft'))
                    text=text.replace(original,suggestion,1)
        if page == 4:
            assert text.count('tiên hành hoạt động') == 1
            ledger.append(dict(page=page, reviewer='Codex visual check', original='tiên hành hoạt động', suggestion='tiến hành hoạt động', status='applied_to_review_draft'))
            text=text.replace('tiên hành hoạt động','tiến hành hoạt động',1)
        # OCR raw already contains date emphasis. Remove it before one render
        # pass so format_headings cannot duplicate the Markdown delimiters.
        blocks.append(f'<!-- tc_page: {page} method: tesseract -->\n\n'+format_headings(text.replace('**','').strip()))
    OUT.mkdir(parents=True)
    metadata=dict(doc_id='ND-176-2024', official_symbol='176/2024/NĐ-CP',
                  title='Quy định quản lý, sử dụng kinh phí thu từ xử phạt vi phạm hành chính về trật tự, an toàn giao thông đường bộ và đấu giá biển số xe sau khi nộp vào ngân sách nhà nước',
                  issuer='Chính phủ', source_pdf=str(PDF.resolve()), source_sha256=SHA, page_count=6,
                  effective_date='2025-01-01', status='unapproved_review_draft', manual_review='pending', train_eligible=False,
                  ocr_review='Gemini image reviews p1-p6; Codex source-image review p1-p6')
    (OUT/'ND-176-2024.review.md').write_text(build_markdown_file(metadata,'\n\n'.join(blocks)+'\n'), encoding='utf-8')
    for name, values in [('correction-ledger.jsonl',ledger),('unresolved.jsonl',unresolved),('provenance.jsonl',provenance)]:
        (OUT/name).write_text(''.join(json.dumps(v,ensure_ascii=False)+'\n' for v in values),encoding='utf-8')
    queue=[dict(source_md=str((OUT/'ND-176-2024.review.md').resolve()),doc_id='ND-176-2024',page=p,type='page_review',
                original='',suggestion='',status='pending_manual_review',reason='Đối chiếu toàn trang PDF với bản đã làm sạch; chỉ duyệt khi nội dung và số liệu khớp.') for p in range(1,7)]
    (OUT/'review-queue.jsonl').write_text(''.join(json.dumps(v,ensure_ascii=False)+'\n' for v in queue),encoding='utf-8')
    manifest=dict(gate='READY_FOR_MANUAL_REVIEW_PILOT_ONLY',source_files=1,pages=6,review_queue=6,
                  unresolved_suggestions=len(unresolved),train_admitted=0,source_sha256=SHA,
                  outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.iterdir() if p.is_file()})
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(output=str(OUT),pages=6,unresolved=len(unresolved),train_admitted=0)))


if __name__ == '__main__':
    main()
