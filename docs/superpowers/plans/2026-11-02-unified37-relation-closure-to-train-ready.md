# Unified37: relation closure → question pool TRAIN-ready

**Ngày khóa plan:** 2026-11-02  
**Controller:** file này là kế hoạch điều phối duy nhất cho luồng 33 văn bản / 37 nguồn.  
**Phạm vi:** khép quan hệ pháp lý, bảo vệ Gold/heldout, cấp split witness, soạn và nghiệm thu batch câu hỏi mới.  
**Ngoài phạm vi:** huấn luyện model, mở sealed test, thay model production, tuyên bố tư vấn pháp luật hiện hành toàn diện.

## 1. Trạng thái đầu vào đã xác minh

| Hạng mục | Trạng thái | Bằng chứng |
|---|---:|---|
| Canonical instruments | 33 | `data/laws/unified37/v1/documents.jsonl` |
| Nguồn đã pin | 37 Markdown + 37 PDF | `data/laws/unified37/v1/source-manifest.json` |
| Hash nguồn | 74/74 khớp | `reports/unified37-33-relation-closure-audit-v2/source-hash-checks.json` |
| Relation observations lịch sử | 533 | `reports/unified37-33-relation-closure-audit-v2/edge-map.jsonl` |
| Obligation v13 | 15 tổng: 4 resolved scoped, 11 blocked | `reports/unified37-33-relation-closure-audit-v2/closure-obligations.jsonl` |
| Chuỗi NĐ135 | scoped PASS | `reports/unified37-33-relation-closure-audit-v3/ND-135-closure/` |
| Blocked hiện hành | 11 | NĐ135 v3 chỉ bổ sung bằng chứng chuỗi có giới hạn; chưa đủ để đóng hai obligation |
| V72 active TRAIN | 66 questions | `reports/question-pool-label-token-split-v72/combined-decisions-v72.jsonl` |
| New split cho wave này | 0 | chưa cấp |
| New questions của wave này | 0 | chưa soạn |
| Provider calls trong checkpoint mới | 0 | Codex local review |

### Quyết định đã khóa

- Giữ edition và artifact lịch sử bất biến; mọi sửa/mapping mới là derivative có hash.
- NĐ236 giữ nguyên dẫn chiếu literal khi PDF chính thức và TVPL giống nhau; nghi vấn logic không còn là stop gate.
- Chuỗi NĐ135 → NĐ38 → NĐ184 là lịch sử; NĐ61/2026 bãi bỏ chuỗi cũ từ 2026-04-01.
- Phụ lục đã được người dùng pass ở lượt nghiệm thu trước không đưa lại hàng chờ, nhưng payload relation vẫn phải có provenance.
- Chỉ đưa risk cao chưa xác minh được số liệu/phạm vi/dẫn chiếu/hiệu lực cho người dùng; agent tự xử lý thấp/trung bình.
- Không dùng 9Router cho question-pool wave này. Nếu Codex duyệt thì reviewer là `Codex /root`, provider calls = 0.
- Không mở hoặc tìm kiếm rộng nội dung Gold/heldout. Chỉ xử lý ID, family, component, hash và split metadata bằng reader có allowlist field.

## 2. Invariants bắt buộc

1. `source_valid`, `relation_closed`, `protected_safe`, `split_witnessed`, `gate_valid`, `train_admitted` là sáu trạng thái riêng; không suy ra trạng thái sau từ trạng thái trước.
2. Candidate pool admission boolean không thay exact split witness row.
3. Một source unit chuyển vào family Gold/heldout phải bị loại khỏi TRAIN và rejudge derivative liên quan.
4. Required fact phải có quote nguyên văn trong passage runtime nhìn thấy; pair tối đa 384 token.
5. Candidate hỗ trợ một phần là `partial`, không được gán `negative`.
6. Negative chỉ hợp lệ khi hỗ trợ 0 required facts, không mơ hồ, có exact current split witness và dedup theo nội dung passage.
7. Không dùng cùng source-relation component cho nhiều split.
8. Validation dùng chọn model; test giữ sealed tới quyết định cuối, không dùng sửa dataset.
9. Không gọi mapping count, source count hay reviewed count là số câu TRAIN-ready.
10. Mọi verifier trong plan là read-only với stage đã pin; export mới phải tạo revision riêng.

## 3. Luồng quyết định tổng

```text
Nguồn/hash hợp lệ
  ↓
Relation queue hai chiều rỗng?
  ├─ Không → tìm nguồn chính thức / ghi blocked có lý do / tiếp tục component khác
  └─ Có
      ↓
Payload sửa đổi–thay thế–bãi bỏ đã khớp edition?
  ├─ Không → quarantine source unit bị ảnh hưởng
  └─ Có
      ↓
Gold/heldout component an toàn?
  ├─ Không → protected; cấm TRAIN
  └─ Có
      ↓
Có exact split witness?
  ├─ Không → chưa được soạn/admit
  └─ Có
      ↓
Question/fact/evidence/negative/token gates PASS?
  ├─ Không → revise hoặc quarantine
  └─ Có → train_admitted
```

## 4. Checkpoint triển khai

### C0 — Freeze controller và preflight

**Mục tiêu:** bảo đảm tất cả bước sau đọc đúng artifact hiện hành.

**Việc làm**

- [x] Pin hash của `documents.jsonl`, `sources.jsonl`, `source-manifest.json`, relation discovery, V72 controller, Gold family map và protected split registry.
- [x] Kiểm Git-index hash đối với artifact CRLF đã pin, không chỉ working-tree hash.
- [x] Tạo `reports/unified37-train-ready-controller-v1/state.json` chứa checkpoint, input hashes, counters và disposition.
- [x] Dùng structured reader chỉ in metadata allowlist; thêm regression test cấm log `query`, `answer`, `required_fact(s)`, quote của protected data.

**PASS:** mọi input tồn tại, hash khớp, protected-text guard PASS.  
**FAIL:** tạo revision binding mới hoặc dừng riêng artifact sai hash; không sửa manifest cũ.

### C1 — Chuẩn hóa obligation ledger

**Mục tiêu:** chuyển 15 obligation lịch sử thành ledger hiện hành, không ghi đè v13.

**Việc làm**

- [x] Import 15 obligation v13 cùng source artifact và hash.
- [x] Giữ 4 `resolved_scoped_obligation` đúng phạm vi.
- [x] Gắn hai obligation NĐ135 với receipt v3 như bằng chứng tiến triển; chỉ chuyển resolved khi đủ witness từng target và reverse queue.
- [x] 11 obligation còn lại có owner, dependency, affected instruments/provisions, evidence needed và exact exit gate.
- [x] Kiểm không có obligation trùng ý hoặc mất lineage.

**Expected:** 15 tổng = 4 resolved scoped + 11 blocked active cho đến khi có closure witness mới.  
**PASS:** verifier dựng lại đúng counts và hash chain.

### C2 — Khép quan hệ BCA

**Phạm vi:** NĐ236 Articles 1–15, toàn marker BCA, source/target edition và payload.

**Việc làm**

- [ ] Dựng queue `(symbol, provision, direction)` cho outgoing và incoming.
- [ ] Với mỗi marker, phân loại `amends/replaces/adds/repeals/guides/corrects/references/unknown`.
- [ ] Xác minh identity, Điều/khoản/điểm, payload và ngày áp dụng bằng PDF/Công báo chính thức; TVPL chỉ discovery/cross-check.
- [ ] Tách temporal exception phrase thành proposition riêng khi nguồn yêu cầu.
- [ ] NĐ236 literal Article 12 giữ nguyên; ghi source-internal reference notice, không sửa OCR.
- [ ] Đối chiếu appendix/form bindings nhưng không đưa lại phụ lục đã user-pass vào review queue.

**PASS:** queue BCA rỗng; mỗi edge verified hoặc blocked có exact reason/source; không còn marker orphan không disposition.  
**FAIL branch:** source unit liên quan bị quarantine; component khác vẫn tiếp tục.

### C3 — Khép quan hệ BXD và payload bảng/phụ lục

**Phạm vi:** TT17, TT19, CV3942/CV3017, 50 target markers và appendix/table replacements.

**Việc làm**

- [ ] Xác minh 9 operation phụ lục TT17 và 6 operation phụ lục TT19 ở cấp payload.
- [ ] Mỗi replacement lưu source appendix/table ID, target appendix/table ID, official source hash, page, operation và payload hash.
- [ ] Không coi heading “thay thế phụ lục” là đủ bằng chứng nội dung bảng.
- [ ] Reverse-search CV3942/CV3017 và toàn bộ 50 target markers.
- [ ] Table serialization phải bảo toàn cột/hàng/số/đơn vị/phủ định; layout chưa rõ giữ blocked.

**PASS:** 15 appendix operations có payload witness hoặc quarantine rõ; reverse queue rỗng; marker ledger đầy đủ.

### C4 — Khép NĐ218 và NĐ220

**Việc làm**

- [ ] Reverse-search incoming relations cho NĐ218 và NĐ220.
- [ ] Xác minh canonical target edition và source group cho từng provision bị tác động.
- [ ] Reconcile full/part document identities; không suy từ filename hoặc `PART1/PART2`.
- [ ] Với NĐ220, viewer-only official snapshot không tự thành corpus admission.
- [ ] Cập nhật affected component proposal, chưa thay split.

**PASS:** hai reverse queues rỗng; target bindings có official hash/provision/page; mọi unresolved item quarantine.

### C5 — Toàn đồ thị 33 văn bản

**Mục tiêu:** relation closure có thể kiểm toán, không chỉ danh sách 533 edge lịch sử.

**Việc làm**

- [ ] Hợp nhất derivative của C2–C4 và scoped chain NĐ135.
- [ ] Chạy bidirectional queue trên 33 instruments cộng external endpoints đã phát hiện.
- [ ] Mỗi instrument có inbound/outbound search ledger; 0 edge không được diễn giải là “không có sửa đổi” nếu chưa search.
- [ ] Kiểm cycle, duplicate edge, edition mismatch, orphan target, operation conflict và effective-date conflict.
- [ ] External source chỉ được bind khi identity/hash/official payload PASS; không tự promote vào 37-file corpus.
- [ ] Xuất graph revision, edge ledger, unresolved ledger, manifest và read-only verifier.

**PASS_FULL:** queue rỗng, 0 unresolved edge ảnh hưởng source unit dự kiến authoring.  
**PASS_SCOPED:** còn blocked component nhưng tất cả được quarantine; có ít nhất một component độc lập hoàn toàn closed.  
**STOP_NOT_MET_RELATION:** không còn component closed đủ để tạo wave mới.

### C6 — Rebuild Gold/heldout protection

**Chỉ chạy khi C5 đạt PASS_FULL hoặc PASS_SCOPED.**

**Việc làm**

- [ ] Canonicalize article/source group sau parser/family revision; không tái dùng nhãn Điều cũ.
- [ ] Rebuild relation components và map 404 Gold identities, heldout registry, validation/test families.
- [ ] Báo riêng: Gold identity mapped, exact current split membership, protected component count và missing witness count.
- [ ] So exact IDs + hashes với V72; nếu source repair làm unit rơi vào protected component, invalidate TRAIN derivative liên quan.
- [ ] Audit training lineage riêng trước khi kết luận model contamination.

**PASS:** 0 proposed TRAIN unit thuộc Gold/heldout/validation/test relation component; mọi family có mapping hoặc blocked reason.

### C7 — Cấp exact split witness

**Việc làm**

- [ ] Chọn source units chỉ từ closed + protected-safe components.
- [ ] Gán split ở cấp relation component/source group, không ở cấp question.
- [ ] Mỗi witness pin `unit_id`, canonical instrument/article, source group, component ID, split, source hash, passage hash, decision hash.
- [ ] Kiểm exact row cho cả positive, partial và negative candidate; admission booleans không thay row.
- [ ] Freeze allocation và manifest trước khi authoring.

**PASS:** 100% unit được dùng sau này có exact split witness; 0 cross-split component; 0 protected overlap.

### C8 — Lập taxonomy và quota từ answer units

**Việc làm**

- [ ] Kiểm kê proposition/answer units từ source units đã được cấp split.
- [ ] Phân loại topic/intent/style theo nội dung, không theo doc ID.
- [ ] Ưu tiên mỗi Điều hữu ích có ít nhất một answer unit; cấp thêm theo số proposition, độ phức tạp và nhu cầu đo được.
- [ ] Tách coverage units khỏi query variants; paraphrase không tăng coverage.
- [ ] Chạy feasibility gate và khóa quota wave; không bắt buộc “50” nếu chỉ có ít unit hợp lệ.

**PASS:** taxonomy frozen, denominator có căn cứ, quota không vượt source-supported independent units.

### C9 — Soạn question wave theo packet nhỏ

**Việc làm**

- [ ] Packet tối đa 5–10 source units/lượt; checkpoint thành công trước lượt sau.
- [ ] Mỗi question lưu query tự nhiên, intent/topic/style, required fact cụ thể, exact quotes, source/article/page/URL/hash, relation context, split witness và provenance.
- [ ] Hỗ trợ cả `required_fact` đơn và `required_facts` danh sách; normalize chỉ trong derivative.
- [ ] Không dùng heading sửa đổi làm answer unit độc lập; dependency chưa resolve không tăng coverage.
- [ ] Dedup semantic query và answer unit; không lấp quota bằng paraphrase.
- [ ] Codex reviewer ghi thật; provider calls 0.

**PASS_DRAFT:** schema, source, scope, evidence và dedup PASS; chưa gọi TRAIN-ready.

### C10 — Mine và adjudicate candidate labels

**Việc làm**

- [ ] Chạy production candidate retrieval; lưu pool và runtime-visible passage.
- [ ] Positive: hỗ trợ đủ facts; có thể nhiều positive.
- [ ] Partial: hỗ trợ ít nhất một fact nhưng không đủ toàn bộ.
- [ ] Negative: hỗ trợ 0 facts, rõ ràng, exact split witness, lý do cụ thể.
- [ ] Tối thiểu 2 verified negatives/question; 4–6 là mục tiêu nếu thực sự có.
- [ ] Dedup negative theo normalized content hash; kiểm fact index 0-based.
- [ ] Retrieval miss tách khỏi reranker miss; không biến candidate ngoài pool thành reranker failure.

**PASS_LABEL:** mỗi question có ít nhất một full positive và ≥2 verified negatives; partial được lưu riêng; uncertain unlabeled.

### C11 — Token, lineage và admission gate

**Việc làm**

- [ ] Tokenize đúng runtime pair, tokenizer pin, giới hạn 384.
- [ ] Evidence quote phải nằm trong phần model nhìn thấy.
- [ ] Rebuild verdict khi fact revision đổi; query/fact hash/negative verdict cùng revision.
- [ ] Kiểm source hash, component, protected registry, split witness, label và lineage.
- [ ] Dựng quyết định từ raw/packet/revision; không tin riêng `PASS`, `accepted`, `qualified`.
- [ ] Controller xuất riêng `source_valid`, `gate_valid`, `train_admitted`, `blocked`.

**PASS_TRAIN_READY:** mọi admitted question vượt toàn bộ gate; không cộng V72 và wave mới nếu chưa dedup membership chính xác.

### C12 — Validation, benchmark và handoff train

**Việc làm**

- [ ] Dựng validation độc lập theo source relation component; không dùng set 17-case đã bị old-v2 exposure để chọn model.
- [ ] Giữ sealed test đóng.
- [ ] Benchmark baseline cùng protocol: candidate Recall@10/@20/@50; conditional reranker MRR@10/nDCG@10/all-hit; end-to-end; latency/RSS.
- [ ] Xuất learning-curve contract 25/50/75/100%, model-selection metric và minimum improvement trước train.
- [ ] Tạo bundle/manifest cho Colab; không train nếu validation independence chưa PASS.

**PASS_HANDOFF:** dataset TRAIN-ready + independent validation + baseline + sealed-test pin + manifest chain đều PASS.

## 5. Regression suite bắt buộc

- Protected text logging/search guard.
- Hash/manifest and Git-index CRLF provenance.
- Relation direction, operation type, edition and effective date.
- Empty reverse-search queue versus max-depth blocked queue.
- Appendix/table payload row/column/numeric preservation.
- Canonical article/source-group/part identity.
- Gold/heldout family and relation-component exclusion.
- Exact split witness required for every labeled passage.
- Single/list required-fact schema.
- Positive/partial/negative semantics and content dedup.
- Runtime tokenizer 384 visibility.
- Resume after crash: successful packet persisted before next packet.
- Controller counts: mapping count cannot appear as TRAIN-ready count.

## 6. Artifact layout

Mỗi checkpoint tạo revision riêng dưới:

```text
reports/unified37-train-ready-controller-v1/
  state.json
  input-manifest.json
  obligation-ledger.jsonl
  relation-closure/
  protected-scope/
  split-witnesses/
  taxonomy/
  authored-questions/
  candidate-labels/
  admission/
  validation/
  final-report.md
  manifest.json
```

Không sao chép source corpus vào report. Chỉ lưu path, hash, locator và derivative cần kiểm toán.

## 7. Cách báo tiến độ

Sau mỗi checkpoint ghi vào `state.json` và plan ledger:

- command đã chạy;
- artifact + hash;
- metric có mẫu số;
- PASS/FAIL/QUARANTINED;
- blocker còn lại;
- next locked action.

Tiến độ báo theo checkpoint PASS, không theo thời gian hay số file đã mở:

```text
C0..C12 passed / 13 checkpoints
active obligations: x
closed components: x/y
source_valid / gate_valid / train_admitted / blocked
```

## 8. Điều kiện được ngừng

### DONE

Chỉ được báo hoàn thành plan khi:

1. C0–C12 đều PASS;
2. relation queue cho phạm vi authoring rỗng;
3. Gold/heldout protection và exact split witnesses PASS;
4. dataset TRAIN-ready và validation độc lập có manifest hợp lệ;
5. test/metric có denominator, sealed test chưa mở;
6. thay đổi scoped đã commit; unrelated dirty files không bị stage;
7. final report nêu chính xác số `source_valid`, `gate_valid`, `train_admitted`, `blocked`.

### STOP_NOT_MET

Chỉ dừng có kiểm soát nếu:

- `STOP_NOT_MET_RELATION`: không có component closed đủ để authoring;
- `STOP_NOT_MET_PROTECTED_SCOPE`: không dựng được Gold/heldout mapping hoặc exact split witness;
- `STOP_NOT_MET_SOURCE`: thiếu nguồn chính thức cho payload/số liệu/phạm vi có ảnh hưởng;
- `STOP_NOT_MET_VALIDATION`: không có validation component độc lập đủ rộng;
- thiếu authority/secret, nguy cơ phá hủy/bảo mật, hoặc plan contradiction thật sự.

Test fail thông thường không phải lý do dừng: phải chẩn đoán, thêm regression, sửa, chạy lại và đi tiếp. Component bị block phải quarantine; không được kéo toàn bộ corpus dừng nếu phần khác độc lập và đủ gate.

## 9. Hành động đầu tiên khi triển khai

1. Chạy C0 và tạo controller state.
2. Chạy C1, đưa NĐ135 v3 vào obligation derivative và tính blocked từ witness, không trừ hai mục chỉ vì có chuỗi amendment/repeal.
3. Thực hiện C2–C4 độc lập theo component; cập nhật checkpoint sau từng component.
4. Chỉ khi C5 và C6 PASS mới được cấp split ở C7 và bắt đầu soạn câu ở C9.


## Execution ledger ? 2026-11-02

### C0/C1 ? PASS

- Commands: `py -3 tools/data/unified37_train_ready_controller.py init`; `py -3 tools/data/unified37_train_ready_controller.py verify`; `py -3 -m pytest -q tests/test_unified37_train_ready_controller.py tests/test_unified37_bca_quote_rebind.py`.
- Read-only verifier: `PASS C0/C1: 74 source hashes; 15 obligations=4 scoped/11 blocked; metadata-only guard; new TRAIN=0`.
- Tests: 3 passed. Git-index audit: 13 MATCH, 16 UNTRACKED_NOT_COMMIT_VERIFIED, 0 tracked mismatch. No pinned source bytes changed.
- Correction retained: ND135 receipt v3 is bounded progress evidence only; obligations 12/13 remain blocked, so no unsupported 11-to-9 reduction.
- Current counts: 33 instruments; 15 obligations (4 scoped resolved, 11 blocked); 0 new splits, 0 questions, 0 TRAIN admissions; provider calls 0.

### C2 ? in progress (not PASS)

- New BCA source-format derivative `reports/unified37-train-ready-controller-v1/bca-source-rebind-v1/`; verifier `py -3 tools/data/verify_unified37_bca_quote_rebind.py` passes over 102 edges: 39 unchanged, 33 unique format-only bindings (32 ND236, 1 ND184), 30 unmatched; closure/target locator false; TRAIN=0.
- The 30 unmatched rows are under source/context audit. Do not call them OCR corruption or resolve them from spelling similarity.
- Next locked action: finish BCA remaining-content review, then assemble exact bidirectional queue and test every marker disposition before deciding C2. C3/C4 proceed independently while blocked rows remain quarantined.

### C2/C3/C4 progress receipt ? 2026-11-02 (all remain IN_PROGRESS)

- BCA review verifier: `py -3 tools/data/verify_unified37_bca_content_review.py` ? 30/30 edges, 12 unique scopes: 6 source-bound, 23 lexical/legal-point mismatches, 1 repeated page-header intrusion. Official source images and hashes are pinned.
- BCA source correction candidate: `py -3 tools/data/verify_unified37_bca_correction_v1.py` ? 2 derived Markdown files, 7 scopes, 9 exact edits. New source-side binding verifier: `py -3 tools/data/verify_unified37_bca_corrected_source_bindings_v1.py` ? 102/102 unique source bindings. Originals remain unchanged; target edition and reverse search remain false; no TRAIN.
- BXD structure verifier: `py -3 reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/verify_audit.py` ? 15 indexed operations: 2 bounded form-label passes, 2 diagram-dependent quarantines, 2 ragged-table quarantines, 9 payloads unverified. Candidate-grid/table-run counts are diagnostic only; table fidelity certified = 0.
- ND target verifier: `py -3 reports/unified37-train-ready-controller-v1/nd-target-audit-v1/build_audit.py verify` ? 339 edges preserved, 171 inherited true/168 false, 2 new scoped ND144 original-payload bindings, 0 canonical promotions. Reverse closure/protected split still blocked.
- Combined receipt: `reports/unified37-train-ready-controller-v1/execution-checkpoint-receipt-v2.json` (SHA-256 `94e885f0cbd77a0ec5c939ceaa343d3751aec3696ddf0e94c22e4ad87c311538`). Counts remain 15 obligations = 4 scoped resolved + 11 blocked; new splits/questions/TRAIN = 0.
- Next: finish BCA target/reverse queue; repair or quarantine the four exact BXD structure gaps and inspect remaining nine payloads; continue ND target and incoming-search witnesses. Do not advance C2/C3/C4 to PASS based on these bounded receipts.


## Execution checkpoint v3 ? 2026-11-02

### Results

- C0/C1 remain PASS: 33 instruments, 15 obligations = 4 scoped-resolved + 11 blocked; 74 source hashes verified; new split/question/TRAIN counts remain 0.
- C2 remains IN_PROGRESS. BCA target-provision review v3 is a verified derivative: 20 target rows = 8 additions absent from the selected original parent, 8 article/clause locators visually bound to selected PDFs, and 4 replacement appendix IDs bound only from relation markers. The 16 article rows have complete page evidence visually checked against the correct selected instrument and pinned PDF hash. The 4 appendix payloads are not visually verified and remain quarantined. Target edition reconciliation and bidirectional closure remain false.
- C3 remains IN_PROGRESS: 15 appendix operations indexed; 2 bounded field-inventory passes; 2 diagram and 2 ragged-table cases quarantined; 9 payloads lack fidelity review; table-fidelity certified count is 0. TT17 narrow repair v2 passes with 34 source page markers preserved; it does not certify the full appendix.
- C4 remains IN_PROGRESS: 339 target edges, 171 inherited canonical-true preserved and 168 pending; 95 non-article appendix/form rows quarantined; 6 inbound searches recorded. ND218/220 reverse search found 0 candidates but both targets remain quarantined; no canonical promotions.

### Artifact and verification

- BCA review: `reports/unified37-train-ready-controller-v1/bca-target-provision-review-v3/`; verifier `py -3 tools/data/verify_unified37_bca_target_provision_review_v3.py` PASS.
- V2 receipt is invalidated only as a JSONL receipt; disposition is preserved at `bca-target-provision-review-dispositions-v1.json`. V3 writes compact one-object-per-line JSONL and pins rendered pages, hashes, prior disposition, source hashes, and reviewer scope.
- TT17 repair verifier: `py -3 tools/data/verify_unified37_tt17_input_grid_repair_v2.py` PASS.
- Other read-only verifiers PASS: controller C0/C1; BCA target quote audit v2; BXD bounded reverse closure; table-fidelity audit (fidelity 0); appendix payload index; ND target resolution; ND218/220 closure.
- Consolidated evidence: `reports/unified37-train-ready-controller-v1/execution-checkpoint-receipt-v3.json` (SHA-256 `ed52650ce8e69d0e195c4ca4d13041ebafde2c31c55e2ed7a27163ca42f85f88`). Provider calls 0. No source files changed.

### Verified corrections and lessons

- The v2 BCA target review was invalid because pretty-printed multi-line objects were written to a `.jsonl` file. Its bytes and disposition remain immutable; v3 uses compact JSONL and a parser verifier.
- A prior page-number check used the wrong instrument: page number coincidence does not establish source identity. V3 binds the page to `target_doc`, selected source record, PDF SHA-256, and physical part-local coordinate system before recording visual review.
- A page counts as visually checked only when the rendered image exists, its hash matches, and the reviewer checked target context. Article locator review is not amendment-payload or current-effect certification.
- Four appendix replacement payloads remain quarantined; user approval of appendix OCR review does not certify this separate replacement relation payload.

### Next locked action

Continue C2 BCA incoming/reverse relation closure and resolve the 8 quote-mismatch rows only with source evidence. Continue C3 on the remaining table/appendix payloads and C4 on target identity/incoming-source witnesses. Keep all unresolved source units quarantined. Do not start C5?C12, issue splits, draft questions, or admit TRAIN until an independently closed and protected-safe component has exact split witnesses.

## Execution checkpoint v4 — 2026-11-02

- C0/C1: PASS unchanged — 33 instruments, 15 obligations (4 scoped-resolved, 11 blocked), 74 source hashes; new split/question/TRAIN = 0.
- C2: still IN_PROGRESS. BCA incoming-search v3 pins and disposes the two discovered official leads: QĐ 123/2026/QĐ-UBND (Đắk Lắk local implementation) and QĐ 4685/QĐ-BCA-C08 (administrative-procedure publication). Both cite ND236 but neither amends/repeals it. The search is bounded, not exhaustive; neither external PDF is admitted to the selected 37.
- C3: still IN_PROGRESS. TT-19-2026-BXD Phụ lục số 06 p.16 now has a separate serialization derivative: 8/8 body rows and 4 leaf columns match the visually inspected, hash-pinned PDF page; source Markdown remains unchanged. This does not certify the rest of the appendix. Table fidelity count increases from 0 to 1 bounded table only; other appendix payloads remain quarantined/unverified.
- C4 remains IN_PROGRESS; C5–C12 stay pending. No split, question or TRAIN admission.
- Verifiers: `py -3 tools/data/verify_unified37_tt19_appendix06_table_repair_v1.py`; `py -3 tools/data/verify_unified37_bca_reverse_closure_v3.py`; `py -3 tools/data/unified37_train_ready_controller.py verify`; `py -3 reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/verify_audit.py`.
- Receipt: `reports/unified37-train-ready-controller-v1/execution-checkpoint-receipt-v4.json`, SHA-256 `b5b0dcdfc7ca3d5b33cc84f350aba2ddc2ac2d0685319d0cebedad58cee1bc70`. Provider calls 0; no source files changed.
- Next: continue remaining C3 table/form payloads and C2/C4 relation witnesses; do not unlock question authoring until the exact source, protected-scope and split gates pass.

### Progress correction after v4

The v4 artifacts improved evidence detail but did **not** reduce the 11 blocked obligations. The next status must not call this overall progress toward readiness. Current blocked rows are: C2 (3: ND236 target/temporal binding, BCA bidirectional closure, target appendix/form payload); C3 (2: all 15 replacement appendix/table payloads, BXD/CV3942/CV3017 reverse closure); C4 (4: ND218 and ND220 reverse discovery plus target/Gold binding for each); C5 (2: ND135 targets from ND38 and ND135 bidirectional effects including ND38/ND61). Close an exact obligation or report no blocker reduction. The recent table serialization pass is supporting evidence for one payload, not closure of C3 obligation 4.

## Execution checkpoint v5 — 2026-11-02

- The C4 reverse-search artifact satisfies the narrower exit gates for obligation rows 8 and 10: both have source-bounded search ledgers and explicit quarantines for unresolved target evidence. It does not claim the legal universe has no other relations.
- A new derivative ledger `reports/unified37-train-ready-controller-v1/obligation-ledger-v2/obligation-ledger-v2.jsonl` records those two scoped search tasks as resolved, while leaving the separate ND218/ND220 target-edition/Gold-split tasks blocked. Baseline `state.json` and `obligation-ledger.jsonl` remain immutable.
- Counts in the derivative are now 6 scoped-resolved / 9 blocked / 15 total. New split, question, TRAIN = 0. C4 overall remains IN_PROGRESS.
- Verification: `py -3 tools/data/build_unified37_obligation_ledger_v2.py`; `py -3 tools/data/verify_unified37_obligation_ledger_v2.py`; `py -3 reports/unified37-train-ready-controller-v1/nd218-220-closure-v1/build_closure.py verify`.
- Receipt: `reports/unified37-train-ready-controller-v1/execution-checkpoint-receipt-v5.json`, SHA-256 `45d7ba1b9d302fe1d9d9d97938d53009a414066bb797970df867db93e493cd1f`.
- Next locked work: close the remaining nine specific evidence gates, starting with C2/C3 source payload and relation queues; target canonical/Gold tasks for ND218/ND220 and ND135/ND38/ND61 remain separate blockers.
