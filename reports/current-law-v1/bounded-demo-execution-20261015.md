# Bounded demo execution — 2026-10-15

Phạm vi khóa: 20 PDF / 20 doc_id trong corpus fingerprint `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`. Đây là demo source-relative; chưa chứng nhận toàn bộ pháp luật hiện hành và chưa promotion production.

## Checkpoint đã đạt

| Checkpoint | Artifact | Kết quả |
|---|---|---|
| Gold60 live transport | `bounded-demo-gold60-live-final/gold-results.jsonl` | 60/60 row, 51 completed, 7 refused, 2 clarification |
| Gold60 semantic scorer | `bounded-demo-gold60-live-final/gold-summary.json` | fact recall 0.6792, citation recall 0.7333, citation precision 0.7250, P95 10.802s; gate FAIL |
| Temporal source-relative local | `bounded-reviewed-local-preflight` | 30/30 source-provided và 30/30 query-only, wrong-active 0 |
| PDF/citation audit | `bounded-demo-pdf-audit-final/citation-pdf-audit.json` | 20/20 PDF resolve, 20/20 citation/page bound, PASS |
| Guest security | `bounded-demo-security-final/guest-security-results.json` | PASS; Origin/CORS, tab/session isolation, CSRF, body limit, cleanup |
| Load 1/5/10 | `bounded-demo-load-final/load-{1,5,10}.json` | 1: 1/1; 5: 5/5; 10: 6 accepted + 4 controlled 429, no transport failure |

## Sửa đã kiểm thử local

- Resolver ký hiệu văn bản giữ được văn bản nguồn khi câu hỏi nhắc văn bản quan hệ cũ ngoài corpus; vẫn fail-closed ở câu so sánh ngoài quan hệ đã nhận diện.
- Temporal source composition nhận diện đúng nguồn hiệu lực khi câu hỏi dùng tham chiếu cấu trúc không có từ dẫn “theo/căn cứ”.
- Guard tham chiếu luật chia P1/P2 kiểm tra article/clause xuyên các phần; cặp Điều 88 khoản 2 → Điều 10 khoản 3 được nhận diện đúng và vẫn giữ `current_applicability=unknown`.
- Scorer Gold60 chấm quote nguồn temporal riêng với phần diễn giải, tránh phạt sai do văn phong.

Focused regression suite: **69 passed**.

## Lỗi còn lại

Gold60 còn 20 case hard-fail: false refusal ở một số profile (alcohol, GPLX hết hạn, thuê xe), thiếu citation ở câu đa ý, và một số target profile chưa được map. Đây là lỗi chất lượng thật, không phải lỗi transport.

Patch local chưa được deploy lần cuối vì Daytona sandbox cũ `75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7` trả 404; sandbox mới `07678e1b-5a7f-42ad-b2c1-acddc8ba0370` là workspace khác, không có `/home/daytona/traffic-rag`. Cần cấp lại đúng sandbox hoặc endpoint deploy trước khi rerun live target cases.

## Điều kiện chốt

Không đánh dấu production promotion. Sau khi có sandbox đúng, deploy ba module đã kiểm thử, chạy lại 4 target relation/temporal trước; chỉ khi 4/4 pass mới rerun Gold60 và cập nhật release manifest.
