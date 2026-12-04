# Kế hoạch cải thiện chất lượng bounded demo

Ngày: 2026-10-15  
Phạm vi: corpus 20 PDF, 20 doc_id, source-relative; không tuyên bố toàn bộ pháp luật hiện hành.

## Mục tiêu nghiệm thu

| Chỉ số | Baseline Gold60 | Gate tối thiểu | Gate tốt |
|---|---:|---:|---:|
| Required fact recall | 67.92% | >= 85% | >= 90% |
| Citation recall | 73.33% | >= 85% | >= 90% |
| Citation precision | 72.50% | >= 90% | >= 95% |
| Forbidden/unsupported claim | 0.83% | 0% | 0% |
| Completed hoặc đúng refusal | chưa đạt | >= 93% | >= 97% |
| Live P95 | 10.8s | <= 30s | <= 15s |
| PDF/citation mapping | 20/20 | 20/20 | 20/20 |

Không được thay đổi Gold để làm tăng điểm. Mọi thay đổi phải chạy lại cùng Gold60 và lưu diff, log, hash corpus.

## P0 — khóa baseline và môi trường

1. Khóa corpus fingerprint `f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e`.
2. Lưu baseline hiện tại từ:
   - `reports/current-law-v1/bounded-demo-gold60-live-final/`
   - `reports/current-law-v1/bounded-demo-pdf-audit-final/`
   - `reports/current-law-v1/bounded-demo-security-final/`
   - `reports/current-law-v1/bounded-demo-load-final/`
3. Kiểm tra runtime live trùng commit/deployment trước khi benchmark. Nếu Daytona không còn sandbox đúng project, dừng ở `STOP_NOT_MET_DEPLOY_TARGET_MISSING`, không gọi đó là kết quả mới.

**Pass:** artifact có hash, Gold60 đủ 60 case, runtime fingerprint khớp.  
**Fail:** sửa fixture hoặc môi trường rồi quay lại P0.

## P1 — sửa profile và false refusal

Tạo bảng mapping có nguồn cho các intent sau:

- ô tô có nồng độ cồn vượt 80 mg/100 ml máu hoặc trên 0,4 mg/l khí thở;
- không chấp hành yêu cầu kiểm tra nồng độ cồn;
- GPLX ô tô hết hạn dưới 1 năm và từ 1 năm trở lên;
- tốc độ vượt từ 10 đến 20 km/h;
- đơn vị cho thuê xe tự lái giao xe cho người thuê;
- kiểm định xe tại cơ sở bất kỳ;
- phục hồi điểm GPLX mô tô và ô tô.

Mỗi profile phải có: intent, chủ thể, điều kiện bắt buộc, chunk citation, ngoại lệ, câu thiếu dữ kiện và câu không thuộc profile.

Thêm regression test cho:

- câu tự nhiên có dấu/không dấu;
- câu viết tắt, tiếng lóng;
- câu thiếu giá trị nhưng đã đủ để trả lời khung chung;
- câu có giá trị biên 80, 0.4, 10, 20;
- câu hỏi không được phép đoán.

**Gate P1:** 8 case profile hiện fail phải chuyển thành completed có evidence; không tăng unsupported claim; false refusal giảm ít nhất 50%.

Nếu profile không có evidence trong corpus: trả lời giới hạn theo nguồn hoặc `source_relative_candidate`, không tự thêm luật.

## P2 — resolver quan hệ văn bản

1. Tách văn bản nguồn và văn bản đích trong câu hỏi.
2. Cho phép văn bản nguồn có trong corpus, còn văn bản lịch sử chỉ xuất hiện dưới dạng tên/quan hệ.
3. Với “thay thế”, “bãi bỏ”, “sửa đổi”, “bổ sung”, “ngoại lệ”, truy hồi:
   - điều khoản quan hệ của văn bản nguồn;
   - điều khoản ngoại lệ/chuyển tiếp;
   - citation riêng cho từng claim.
4. Nếu có nhiều văn bản nguồn thật sự mơ hồ, hỏi lại; nếu chỉ thiếu văn bản đích lịch sử, vẫn trả lời quan hệ đã ghi trong nguồn.

**Gate P2:** 4 case quan hệ/temporal target pass 4/4; unknown symbol ngoài quan hệ vẫn fail-closed.

## P3 — claim-level retrieval

Luồng chuẩn:

```text
user query
  -> intent + claim splitter
  -> mỗi claim lấy pool 50
  -> score keyword/required phrase/article/subject/numeric/polarity/reranker
  -> chọn evidence riêng cho claim
  -> evidence gate
  -> Gemini tổng hợp
  -> citation closure
```

Trace bắt buộc ghi `claim_id`, `candidate_ids`, `admitted`, `rejection_reason`, `citation_ids`.

**Gate P3:** trên nhóm câu đa ý, citation recall >= 90%, không có citation ngoài evidence pack, không có claim không được evidence hỗ trợ.

## P4 — answer policy và citation

1. Mỗi claim trong câu trả lời phải gắn ít nhất một legal unit.
2. Với câu hỏi thiếu dữ kiện, trả lời các trường hợp chung đã có evidence rồi đặt một câu hỏi follow-up ngắn.
3. Không dùng câu “ngoài phạm vi” khi profile có thể trả lời một phần.
4. Với temporal relation, luôn phân biệt:
   - nguồn nêu ngày bắt đầu;
   - quan hệ sửa đổi/bãi bỏ;
   - tình trạng hiện hành chưa được chứng minh.
5. Citation mở đúng PDF và trang; kiểm tra inline disposition, CORS, range.

**Gate P4:** citation recall/precision đạt gate; unsupported claim = 0; 20/20 PDF vẫn PASS.

## P5 — benchmark lại theo nhánh

Chạy theo thứ tự, không chạy Gold60 full khi gate trước chưa đạt:

1. 8 profile cases;
2. 4 relation/temporal cases;
3. 10 câu đa ý;
4. 10 câu thiếu dữ kiện/follow-up;
5. toàn bộ Gold60.

Mỗi vòng lưu riêng thư mục timestamp, không ghi đè artifact cũ.

**Nhánh:**

- Đạt P1/P2 nhưng P3 thấp: sửa claim allocation, giữ nguyên profile.
- P3 đạt nhưng citation thấp: sửa closure/identity, không đổi model.
- Fact recall thấp dù retrieval đúng: kiểm tra answer composer và required-fact evaluator.
- Provider lỗi hoặc hết quota: ghi `STOP_NOT_MET_PROVIDER`, không sửa Gold.

## P6 — tải và release

Chạy lại 1/5/10 user sau khi chất lượng pass:

- ghi accepted, controlled 429, terminal, P50/P95;
- lấy CPU/RAM/process count từ đúng Daytona sandbox;
- ghi token input/output từ runtime diagnostics;
- không tự quy đổi thành chi phí USD nếu provider không cung cấp bảng giá.

10 user được coi là đạt khi không có request treo hoặc lỗi không kiểm soát; 429 phải được ghi là giới hạn capacity.

Tạo release manifest gồm commit, corpus hash, runtime config hash, Gold hash, PDF audit, security, load, rollback target.

## Điều kiện kết thúc

Chỉ báo `DONE` khi P0–P6 đều PASS, có commit, artifact đầy đủ và runtime live đã chạy đúng commit.

Nếu thiếu sandbox/deploy authority, báo `STOP_NOT_MET_DEPLOY_TARGET_MISSING` kèm bằng chứng 404 và dừng ở checkpoint đó. Không dùng kết quả local để tuyên bố live đã đạt.
