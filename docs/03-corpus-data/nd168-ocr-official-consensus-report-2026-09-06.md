# Báo cáo OCR ND-168-2024 đối chiếu nguồn chính thức

## Phạm vi

Hoàn thiện OCR Nghị định 168/2024/NĐ-CP từ PDF scan 111 trang, giữ provenance theo trang, dùng Gemini 3.1 Pro qua 9Router để review và dùng toàn văn chính thức của Chính phủ làm lớp xác nhận trước khi sửa.

## Artifact đã tạo hoặc sửa

- Candidate cuối: `data/laws/preprocessed/_runs/ocr_v2/nd168-full-v2-20260906-clean3/candidate_official_consensus/ND-168-2024/ND-168-2024.md`.
- Ledger consensus: `data/laws/preprocessed/_runs/ocr_v2/nd168-full-v2-20260906-clean3/official_consensus_ledger.ND-168-2024.jsonl`.
- QA JSON: `data/laws/preprocessed/_runs/ocr_v2/nd168-full-v2-20260906-clean3/candidate_official_consensus_qa.json`.
- Override đã xác minh: `data/laws/curation/ocr_verified_overrides/ND-168-2024.json`.
- Script consensus và QA: `scripts/ocr_official_consensus.py`, `scripts/ocr_candidate_qa.py`.
- Báo cáo research: `data/laws/eval/research/nd168_ocr_official_consensus_20260906.json` và `.md`.

## Lệnh chính đã chạy

```powershell
py -3 scripts/ocr_official_consensus.py --candidate <candidate> --reviews <reviews> --official-url <url-chinh-phu> --verified-overrides data/laws/curation/ocr_verified_overrides/ND-168-2024.json --out <consensus> --ledger <ledger> --official-snapshot <snapshot>
py -3 scripts/ocr_candidate_qa.py <consensus> --expected-pages 111
py -3 -m pytest tests/test_ocr_official_consensus.py tests/test_ocr_v2_pipeline.py tests/test_ocr_pipeline_unit.py -q
py -3 -m pytest -q
```

## Kết quả

- Review coverage: 111/111 trang.
- Gemini: 1.538 issue; 1.295 auto-accepted ở pipeline; 135 vào queue; 108 bị invariant chặn.
- Consensus nguồn chính thức: 189/273 đề xuất được nhận; 84 đề xuất không đủ chắc bị giữ nguyên.
- Override đối chiếu PDF/nguồn chính thức: 52/52 áp dụng thành công.
- QA: 111/111 marker đúng thứ tự; 55 Điều liên tục, không thiếu/trùng; 0 lỗi deterministic; 0 Unicode control; 0 hit trong các nhóm rác đã biết; 1.098/1.098 chunk có provenance trang.
- Test OCR: 40 passed.
- Full suite: 1.460 passed, 2 failed. Hai lỗi là analytics usage projection và session revoke race; chạy riêng vẫn fail, không đi qua code OCR.

## Đánh giá và rủi ro

Luật sửa tự động được đặt bảo thủ. Các đề xuất nguy hiểm như đổi nhãn `đ)` thành `d)`, `điểm e` thành `điểm c`, hoặc đổi từ đúng `công` thành `cống` bị từ chối dù model đề xuất. Cảnh báo `preamble_without_article` là do phần mở đầu trước Điều 1 và không làm mất provenance.

OCR sạch không đồng nghĩa RAG chắc chắn tốt hơn. Cần rebuild embedding/index và chạy gold retrieval cùng answer regression để đo ảnh hưởng thực tế.

## Quyết định promotion

- Candidate OCR: đạt để đưa vào vòng test RAG.
- Default/corpus production: chưa đổi.
- Bước tiếp theo: rebuild index trên candidate, chạy gold retrieval/RAG, so với baseline rồi mới promotion.
