# Nghiệm thu demo bounded 19 PDF

Mục tiêu đã đổi: demo trên 19 PDF đã khóa; current-law closure để giai đoạn sau. `g4-gold60-scope-decision.json` cũ chỉ chặn current-law promotion, không chặn kế hoạch này. Người điều phối: plan_manager; root tích hợp, chạy nghiệm thu và commit.

## Evidence hiện tại

Gold60 có 60 ID/câu hỏi riêng: 30 temporal source-relative + 30 legacy. Legacy hiện lệch TT79=14, LAW-DUONGBO=14, TT47=2; ND168/TT65=0. Builder dedup ID, chưa dedup intent. Các cặp road-components/emission/online registration cần cluster review. Gate cấu trúc PASS chưa phải chất lượng PASS.

Manifest ghi 19 PDF nhưng chưa có inventory exact PDF path/hash/page_count hoặc join 20 corpus doc_ids. Không dùng số doc_id để suy ra số PDF. Hai cặp split, bundles/VBHN hoặc repeated source chỉ được gộp theo nguồn/hash thực.

Replay hiện chỉ 30 legacy rows từ benchmark cũ. `recall10/20` đang là any-hit, `ndcg10` là gain của first hit; không phải multi-relevant Recall/nDCG. Không dùng điểm này để nghiệm thu fresh Gold60.

## Checkpoint và gate

| Bước | Owner / command hoặc artifact | PASS | FAIL → hành động tiếp |
| --- | --- | --- | --- |
| B0 scope/pins | root; `pdf-inventory.json`, corpus hash, code SHA, runtime/model configuration | 19 PDF unique theo hash, tất cả20 doc_ids có source mapping hoặc exclusion có lý do; page bounds hợp lệ | Sửa inventory/join; không sửa luật để khớp số lượng |
| B1 Gold60 seal | Gold worker + reviewer; sửa selection builder rồi `py -m tools.eval.build_bounded_gold60`; `py -m tools.eval.validate_bounded_gold60` | 60 cases, approved provenance/hash, evidence tồn tại, family cân bằng theo eligible pool; dedup intent và ghi cluster/family histogram; source-relative scope rõ | Một lượt selection/approval repair; giữ Gold cũ. Không thay oracle theo output runtime |
| B2 fresh retrieval | root; runner fresh full60 → `gold60-bounded-demo/fresh-retrieval/{manifest,raw-ranks,metrics,gate}.json` | Query-only; exact corpus/runtime/G gold pin; Recall20≥95%, all-required-hit20≥90%, MRR10≥0.80, nDCG10≥0.85; report exact + stable separately nếu có stable mapping reviewed | Triage missing corpus/ID migration/query/ranking; tối đa2 vòng cùng hypothesis. Không bỏ case fail khỏi denominator |
| B3 answer/dialogue | root + reviewer; fresh full60 output → `fresh-answer/{raw,review,gate}.json` | Required fact coverage≥95%; unsupported legal assertion=0; claim citation coverage≥95%; no falsely promised current validity; follow-up/unknown tiếp tục hội thoại | Sửa evidence allocation/dialogue, 1 vòng implementation +1 repair; không nới safety để lấy PASS |
| B4 live/UI/PDF | root; fresh release đúng code/pin; desktop/mobile E2E + source-relative label +19-file citation/PDF audit | Main chat/freeform/reconnect/timeout/session expiry chạy; citation mở tab viewer đúng file/page, excerpt bên phải; mọi link valid; label không tuyên bố current-law; existing smoke không tính là fresh gate | Sửa UI/link/runtime boundary rồi rerun phần ảnh hưởng |
| B5 security/load | root; fresh suite và1/5/10-user load report | Auth/CSRF/identity isolation/injection/secret leakage xanh; controlled429/timeout;0cross-session leak/5xx unintended/OOM; đo CPU/RAM/P50/P95/token/cost đầy đủ, latency≤budget đã pin trước chạy | Triage concurrency/provider/retry; tối đa2 vòng; chặn release nếu isolation/secret fail |
| B6 release | root + manager; `bounded-demo-release-manifest.json`, rollback result, scoped commit, report | Code/corpus/Gold/PDF/config hashes, exact PASS gates, limitations, rollback đã thử, clean scoped changes commit; label `BOUNDED_DEMO_PASS` | Giữ base release; `STOP_NOT_MET_<gate>` có exact metric/artifact/next locked action |

B2/B3 runner phải ghi lệnh thực vào manifest trước chạy; hiện không có lệnh Gold60 fresh đã audit, không dùng benchmark30 hoặc old replay thay thế. B2 MRR là reciprocal first relevant; Recall là số required evidence hit/chia total required; nDCG dùng toàn relevant set với IDCG chuẩn, duplicate legal unit chỉ nhận gain một lần. Unknown no-evidence controls báo riêng, không tự bỏ khỏi accuracy denominator.

Mọi ngưỡng khóa trước fresh run. Giữ metrics legacy replay để phân tích, không gắn nhãn fresh. Tập này tái sử dụng Gold đã biết, không quảng bá unseen holdout/general chatbot accuracy.

## Điểm ngừng

DONE khi B0–B6 PASS, artifact kiểm tra/commit và báo cáo. STOP chỉ khi actual gate fail sau bounded repair, thiếu quyền/secret/provider, hoặc lỗi safety nghiêm trọng. Current-law history chưa đóng là limitation đã chấp nhận, không phải blocker của bounded demo. Không ngừng vì một checkpoint vừa xanh; tự chuyển bước kế tiếp.

Hành động khóa tiếp: **B0 PDF inventory và B1 Gold selection diversity/intent audit → fresh B2 full60**. Không chạy lại smoke đã có nếu code/config không đổi.
