"""Source-image checked fee-table pilot; never promotes training data."""
import hashlib
import json
import re
from pathlib import Path

from scripts.ocr_targeted_gemini_review import split_pages
from traffic_corpus.ingestion.clean import RE_DATE_LINE, format_headings
from traffic_corpus.ingestion.frontmatter import build_markdown_file

BASE=Path('reports/reranker-balanced-v1/source-expansion-v1')
OUT=BASE/'clean-pilot-tt155-v1'
SOURCE=BASE/'review-draft-tt155-v1/review-draft.md'
PDF=BASE/'S1-discovery-v6/raw/tt-155-2025-btc/155-btc.signed.pdf'
SHA='3b8654f2e1dbd62d9265a3ea8689568b7cbc2237fe46d062558811796b1865cc'
TABLE='''# Phụ lục. BIỂU MỨC THU LỆ PHÍ ĐĂNG KÝ, CẤP BIỂN PHƯƠNG TIỆN GIAO THÔNG
(Kèm theo Thông tư số 155/2025/TT-BTC ngày 31 tháng 12 năm 2025 của Bộ trưởng Bộ Tài chính)

Đơn vị tính: đồng/lần/xe.
Loại phụ lục: biểu mức thu có nội dung quy phạm, không phải biểu mẫu để điền.

| Mục/điểm | Nội dung thu lệ phí | Khu vực I | Khu vực II |
| --- | --- | ---: | ---: |
| I.1 | Cấp mới chứng nhận đăng ký xe và biển số xe cơ giới: Xe ô tô, trừ xe ô tô quy định tại điểm 2, điểm 3 Mục I | 350.000 | 100.000 |
| I.2 | Cấp mới chứng nhận đăng ký xe và biển số xe cơ giới: Xe ô tô chở người từ 9 chỗ trở xuống (bao gồm cả xe con pick-up) | 14.000.000 | 140.000 |
| I.3 | Cấp mới chứng nhận đăng ký xe và biển số xe cơ giới: Rơ moóc, sơ mi rơ moóc đăng ký rời | 140.000 | 105.000 |
| I.4.a | Cấp mới chứng nhận đăng ký xe và biển số xe cơ giới: Xe mô tô trị giá đến 15.000.000 đồng | 700.000 | 105.000 |
| I.4.b | Cấp mới chứng nhận đăng ký xe và biển số xe cơ giới: Xe mô tô trị giá trên 15.000.000 đồng đến 40.000.000 đồng | 1.400.000 | 105.000 |
| I.4.c | Cấp mới chứng nhận đăng ký xe và biển số xe cơ giới: Xe mô tô trị giá trên 40.000.000 đồng | 2.800.000 | 105.000 |
| II.1.a | Đổi chứng nhận đăng ký xe và biển số xe cơ giới: Cấp đổi chứng nhận đăng ký xe kèm theo biển số xe — Xe ô tô | 105.000 | 105.000 |
| II.1.b | Đổi chứng nhận đăng ký xe và biển số xe cơ giới: Cấp đổi chứng nhận đăng ký xe kèm theo biển số xe — Xe mô tô | 70.000 | 70.000 |
| II.2 | Đổi chứng nhận đăng ký xe và biển số xe cơ giới: Cấp đổi chứng nhận đăng ký xe không kèm theo biển số xe | 35.000 | 35.000 |
| II.3.a | Đổi chứng nhận đăng ký xe và biển số xe cơ giới: Cấp đổi biển số xe — Xe ô tô | 100.000 | 100.000 |
| II.3.b | Đổi chứng nhận đăng ký xe và biển số xe cơ giới: Cấp đổi biển số xe — Xe mô tô | 50.000 | 50.000 |
| III.1 | Cấp chứng nhận đăng ký xe tạm thời và biển số xe tạm thời bằng giấy | 35.000 | 35.000 |
| III.2 | Cấp chứng nhận đăng ký xe tạm thời và biển số xe tạm thời bằng kim loại | 105.000 | 105.000 |

Ghi chú chuyển đổi: các ô mức thu tại Mục II và III trong PDF được gộp qua cả hai cột khu vực. Bản chuyển đổi lặp cùng mức thu ở hai cột để giữ rõ ý nghĩa. Định nghĩa khu vực và phương tiện xem Điều 4; quy tắc áp dụng mức thu xem Điều 5 của cùng Thông tư.
'''


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    assert hashlib.sha256(PDF.read_bytes()).hexdigest()==SHA
    pages=split_pages(SOURCE.read_text(encoding='utf-8'))
    assert sorted(pages)==list(range(1,7))
    ledger=[]
    def replace(page,text,old,new):
        if text.count(old)!=1:
            raise ValueError(f'Expected one source-backed occurrence on page {page}: {old!r}')
        ledger.append(dict(page=page,reviewer='Codex source-image review',original=old,suggestion=new))
        return text.replace(old,new,1)
    blocks=[]
    for page,(method,text) in pages.items():
        if page==1:
            start=text.index('THÔNG TƯ ¡nh')
            end=text.index('Căn cứ Luật Ngân sách',start)
            text=replace(page,text,text[start:end], 'THÔNG TƯ\nQuy định mức thu, chế độ thu, nộp, miễn lệ phí đăng ký, cấp biển phương tiện giao thông\nCăn cứ Luật Phí và lệ phí số 97/2015/QH13;\n')
            for old,new in [('Chính phú quy định về đâu giá','Chính phủ quy định về đấu giá'),
                            ('__ 1.','1.'),('_2.','2.'),('liên quan đên','liên quan đến'),
                            ('38/2019/QH14,','38/2019/QH14;'),('36/2024/QH15,','36/2024/QH15;'),
                            ('hành Luật Phí và lệ phí,','hành Luật Phí và lệ phí;'),('thuế, phí và lệ phí,','thuế, phí và lệ phí;')]:
                text=replace(page,text,old,new)
        elif page==2:
            text=replace(page,text,'b) Đôi, cấp lại','b) Đổi, cấp lại')
        elif page==4:
            for old,new in [('Nghị định sô 362','Nghị định số 362'),('Nghị định SỐ 362','Nghị định số 362'),
                            ('Nghị định sô 123','Nghị định số 123'),('Nguồn chỉ phí','Nguồn chi phí'),
                            ('định mức chỉ ngân sách','định mức chi ngân sách'),('hết hiệu lực kế từ','hết hiệu lực kể từ'),
                            ('TT-\nBTC','TT-BTC')]:
                text=replace(page,text,old,new)
            assert text.count('quy định chỉ tiết')==2
            ledger.append(dict(page=page,reviewer='Codex source-image review',original='quy định chỉ tiết',suggestion='quy định chi tiết',occurrences=2))
            text=text.replace('quy định chỉ tiết','quy định chi tiết')
        elif page==5:
            start=text.index('Nơi nhận:')
            text=replace(page,text,text[start:],'')
        elif page==6:
            ledger.append(dict(page=6,reviewer='Codex source-image table transcription',original=text,suggestion=TABLE,source_image='tmp/pdfs/source-expansion-tt155/page-6.png'))
            text=TABLE
        text=RE_DATE_LINE.sub(lambda m:'**'+m.group(1)+'**',text)
        blocks.append(f'<!-- tc_page: {page} method: {method} -->\n\n'+format_headings(text))
    OUT.mkdir(parents=True)
    metadata=dict(doc_id='TT-155-2025-BTC',official_symbol='155/2025/TT-BTC',issuer='Bộ Tài chính',
                  title='Quy định mức thu, chế độ thu, nộp, miễn lệ phí đăng ký, cấp biển phương tiện giao thông',
                  source_pdf=str(PDF.resolve()),source_sha256=SHA,page_count=6,effective_date='2026-01-01',
                  status='unapproved_review_draft',manual_review='pending',train_eligible=False,
                  ocr_review='Gemini image review + Codex source-image review p1-p6',normative_pages=[1,2,3,4,5],normative_fee_schedule_pages=[6])
    md=OUT/'TT-155-2025-BTC.review.md'
    md.write_text(build_markdown_file(metadata,'\n\n'.join(blocks)+'\n'),encoding='utf-8')
    queue=[dict(source_md=str(md.resolve()),doc_id='TT-155-2025-BTC',page=p,type='page_review',original='',suggestion='',status='pending_manual_review',reason='Đối chiếu toàn trang; trang 6 kiểm tra đủ 13 dòng mức thu và hai khu vực.') for p in range(1,7)]
    for name,rows in [('codex-corrections.jsonl',ledger),('review-queue.jsonl',queue)]:
        (OUT/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    manifest=dict(gate='READY_FOR_MANUAL_REVIEW_PILOT_ONLY',source_files=1,pages=6,review_queue=6,fee_table_leaf_rows=13,train_admitted=0,
                  source_sha256=SHA,inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [SOURCE,BASE/'review-draft-tt155-v1/manifest.json',BASE/'ocr-runs/source-expansion-tt155-reviewed-v1/gemini_reviews.jsonl']},
                  outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.iterdir() if p.is_file()})
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(manifest))


if __name__=='__main__':
    main()
