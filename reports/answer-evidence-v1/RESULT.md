# Đối chứng trả lời theo từng ý — kết quả và quyết định

## Kết quả trên cùng90 câu,87 answerable

| Phiên bản | Fact recall heuristic | Citation recall canonical | Citation precision canonical | Draft hợp lệ | Hard verifier pass |
| --- | ---: | ---: | ---: | ---: | ---: |
| K baseline | 88.89% | 95.40% | 82.42% | 89/90 | 42/90 |
| Evidence-bound first-pass | 89.46% | 94.25% | 82.84% | 88/90 | 64/90 |
| Thêm1 recovery cho mỗi2 JSON bị cắt | 91.19% | 96.55% | 84.20% | 90/90 | 64/90 |
| Audit bỏ citation không được reviewer dùng | 91.19% | 95.98% | 84.78% | 90/90 | 64/90 |

Giữ toàn bộ điểm gốc. Đây là Gold đã được quan sát và phiên bản đang pending,
không phải holdout. Model votes, quote matching và canonical-unit overlap KHÔNG
chứng minh đúng/đủ pháp luật. Nguồn/model/query giữ nguyên, nhưng không có seed
đảm bảo; không quy mọi delta cho chính sách mới. Exact citation recall/precision
bản recovery là23.37%/20.77%, phải được giữ cạnh số canonical.

## Những gì đã triển khai

- Tách90 ledger từ câu hỏi/context, không đọc draft/nguồn/Gold;90 hợp lệ.
- Rà89 draft cũ theo ledger:88 review hợp lệ,85 complete_advisory.
- Contract thuần cho1 unit mỗi ý, binding nguồn/chữ trích/offset/hash chính xác,
  renderer citation arrays từ binding; giữ limitation/partial, không bỏ ý còn lại.
- Sinh lại90 câu, hai lượt reviewer nguồn và đủ ý song song, không override guard.
- Hai JSON bị cắt giữa câu được canary phục hồi với6144 thay vì3072 output tokens,
  cùng prompt/nguồn/model, đúng1 lần mỗi case. Không vá JSON bằng suy đoán.
- Audit định dạng: bỏ ordinal trình bày trong bản kiểm tra làm cảnh báo numeric
  cũ giảm37→11, guard pass42→64. Bỏ inline citation ID riêng không có tác dụng.
  Không sửa guard live; không bỏ số tiền, ngưỡng hoặc điều kiện khỏi đáp án.
- Audit pruning chỉ xem case vốn hard-pass + hai review hợp lệ/positive, giữ union
  bindings và từng unit có nguồn, hard-check lại, text bất biến. Chỉ2 case đổi
  citation; có1 citation Gold bị mất. KHÔNG chọn làm mặc định/không promote.

## Các giới hạn chưa được giải quyết

Recovery có86/90 support review hợp lệ,88/90 completeness review hợp lệ,
86 complete_advisory. Review lỗi giữ nguyên; positive vote không là phán quyết
pháp lý. Unanswerable label match1/3, cần tách thiếu thủ tục/thiếu dữ kiện/partial
khỏi sai phạm vi: insurance theo loại xe không nhất thiết là câu phải từ chối.

Guard issues recovery (có thể chồng lặp):21 claim_citation_missing,9 numeric,
3 polarity,2 low_support,1 citation_missing. Không suy ra26 draft sai luật từ
64 hard-pass; cũng không tự gán tất cả còn lại là false-positive. Cần audit theo
phát biểu/điều kiện/actor/vehicle/source scope và negative controls trước khi
sửa guard. Citation precision84.20% <85%; bản pruning84.78% cũng FAIL, không làm
tròn thành pass hoặc đổi mục tiêu. Corpus/date applicability chưa được chứng nhận.

## Chi phí, kiểm thử và trạng thái

Diagnosis179 + candidate266 + recovery6 =451 actual Antigravity attempts mới;
baseline cũ179 tính riêng. Tổng token provider báo theo pha589769 /1522005 /46886,
tổng2158660. Usage input/output/total có gap; không đoán tiền hoặc% quota.
Hai reviewer chạy song song; số lượt không tăng vì split/merge/download.
Không sửa source/Gold, không thay serving hay deploy. Giữ BEv83.

Full BE cuối3413passed/249.69s; test pruning24passed riêng (có overlap), không cộng
các suite overlap. AST graph cập nhật;SQL parser chưa cài là hạn chế graph,
không phải lỗi corpus/runtime mới. Healthlive/ready200 sau các lượt model.

## Chốt hướng tiếp theo

Không tiếp tục sweep prompt/pruning chỉ để vượt85%. Giữ retrievalK làm ứng viên
nghiên cứu và evidence-bound + bounded JSON recovery làm nền thử nghiệm, chưa
chọn pipeline live. Bước tiếp phải là per-claim citation evaluator: một source
có thực sự hỗ trợ phát biểu, nguồn kết hợp có đủ conditions/ngoại lệ hay không,
citation dư hợp lệ khác expectedID củaGold hay citation sai. Calibration bằng
case đúng/sai/negation/numeric-role/vehicle/scope có bằng chứng độc lập, sau đó
audit từng nhóm guard. Tiếp nữa mới holdout/full-flow/context/security/UI/PDF/load
và integration có feature flag/rollback. Đừng dùng reviewer đồng ý để bỏ guard.
