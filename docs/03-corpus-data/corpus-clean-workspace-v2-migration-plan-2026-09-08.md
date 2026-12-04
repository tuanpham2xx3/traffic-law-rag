# Kế hoạch chuyển sang workspace corpus sạch và xử lý phụ lục biểu mẫu

Ngày lập: 2026-09-08  
Trạng thái: kế hoạch triển khai, chưa di chuyển hoặc xóa dữ liệu  
Phạm vi: corpus luật giao thông, OCR, phụ lục/biểu mẫu, chunk/index và runtime release

Điều kiện mới đã chốt: **phải hoàn tất clean toàn bộ 14 tài liệu canonical của corpus trước khi tạo workspace mới**. Không tạo workspace mới để mang theo candidate còn rác hoặc tiếp tục sửa OCR phân tán ở đó.

## 1. Quyết định kiến trúc

Không dọn trực tiếp workspace hiện tại và không xóa các run cũ ngay. Trước hết hoàn tất chiến dịch clean OCR trên đúng 14 tài liệu đã chọn trong manifest hiện tại. Chỉ sau khi cả 14 tài liệu có bản canonical đạt gate mới tạo Git worktree sạch và materialize chúng sang thư mục mới.

Đề xuất workspace mới:

`C:\PROJECT\GP-corpus-clean-v2`

Workspace hiện tại `C:\PROJECT\GP` là nơi thực hiện clean OCR cuối cùng và giữ kho nguồn/đối chiếu tạm thời. Nó không còn được dùng trực tiếp để build corpus production sau khi migration hoàn tất.

Mô hình ba tầng:

1. `source`: PDF gốc bất biến và checksum.
2. `curation`: văn bản luật sạch, form đã chuẩn hóa, bảng semantic và hàng đợi review.
3. `release`: chunks, BM25, lookup, vector metadata và manifest bất biến phục vụ runtime.

Không coi `preprocessed/_runs`, `eval`, `tmp` hoặc output của một phiên OCR là source of truth.

## 2. Hiện trạng đã kiểm tra

| Khu vực | Số file | Dung lượng gần đúng | Nhận định |
|---|---:|---:|---|
| `data/laws/raw` | 136 | 478,76 MB | Có PDF nguồn nhưng nhiều file ngoài phạm vi corpus hiện tại |
| `data/laws/preprocessed` | 3.554 | 886,41 MB | Chứa nhiều thế hệ OCR, benchmark và candidate trùng nhau |
| `data/laws/curation` | 134 | 5,28 MB | Có inventory phụ lục và semantic table nhưng nhiều revision |
| `data/laws/eval` | 1.848 | 2.395,58 MB | Phần lớn dung lượng là evidence/inventory cũ; `rf11_setup_inventory` khoảng 2.277 MB |
| `data/laws/runtime` | 71 | 362,75 MB | Có nhiều release cũ cùng tồn tại |
| `graphify-out` | 5.196 | 315,27 MB | Artifact phân tích code, không thuộc corpus release |
| `lab` | 48.663 | khoảng 4,20 GB | Nhiều worktree/release RF15 trùng; không migrate |
| `.tmp` | 39.153 | khoảng 4,13 GB | Deploy/build worktree tạm; không migrate |

Các điểm đáng chú ý:

- Nhánh hiện tại: `wip/pre-demo-no-auth-ip-history`.
- Worktree hiện tại rất bẩn và đã có nhiều worktree cũ; không nên dùng thao tác copy toàn bộ repository.
- Manifest hiện có 14 PDF thuộc 12 logical `doc_id`; `ND-165-2024__pl1.pdf` đang được loại có chủ đích.
- `data/laws/preprocessed/_runs/ocr_v2` đang có khoảng 27 thư mục run.
- `clean_final_20260908` mới có 6 Markdown strict-clean và 14 PDF nguồn để đối chiếu.
- `clean_final_20260908` đang bị Git ignore; clone/worktree mới sẽ không tự mang các file này sang.
- `final_candidates_20260907.json` vẫn trỏ trực tiếp vào nhiều thư mục run khác nhau.
- Runtime đã có cơ chế release bất biến, checksum, `current`, `previous` và rollback trong `traffic_rag/corpus_release.py`; kế hoạch mới sẽ tái sử dụng cơ chế này.
- Runtime `current` hiện là baseline cũ `corpus-v1-validity-candidate-20260704-v8`, gồm 4.825 chunk/12 doc_id/14 PDF và chưa chứa đợt clean OCR tháng 9.
- `data/laws/metadata` nhỏ nhưng có documents, validity và OCR corrections quan trọng; phải nằm trong allowlist.
- `scripts/audit_pdf_table_candidates.py` có đường dẫn cứng `C:/PROJECT/GP/data/laws/raw/`; phải đổi sang repo root/CLI argument trước khi chạy tại workspace mới.
- Có chỗ ghi nhầm `TT-47-2024-BCA` trong review trong khi mã đúng là `TT-47-2024-BGTVT`; phải chuẩn hóa trước migration.
- `.rf14-tools` khoảng 2,90 GB, `.rf14-uv-tools` khoảng 1,59 GB, `.venv-ocr` khoảng 899 MB, `.venv` khoảng 137 MB và `.cache` khoảng 1,08 GB đều phải dựng lại, không copy.

## 3. Những gì được chuyển sang workspace mới

### 3.1 Bắt buộc chuyển

- Code đã được chọn từ một commit/branch rõ ràng.
- 14 PDF nguồn thuộc manifest corpus hiện tại, giữ nguyên SHA-256.
- `data/laws/metadata` và các validity/OCR correction đang được sử dụng.
- 14 Markdown canonical đã đạt strict-clean sau P0.5.
- Resolution log và quality report của từng tài liệu đã hoàn tất review.
- Các correction/override đã được con người hoặc PDF gốc xác nhận.
- Table semantic đã duyệt và form review đã duyệt.
- Gold questions, retrieval eval và test fixture thực sự còn dùng.
- Một manifest duy nhất ghi nguồn gốc, checksum, trạng thái review và trạng thái promotion.

### 3.2 Chỉ lưu tham chiếu, không copy vào workspace làm việc

- Các OCR run cũ, retry, duel, benchmark và cache.
- Candidate đã bị bản mới thay thế.
- Pilot warning lịch sử.
- Report HTML sinh tự động.
- Runtime release cũ không phải `current` hoặc `previous`.
- Screenshot/render/debug evidence không còn nằm trong gate hiện hành.

Những artifact này vẫn nằm nguyên trong `C:\PROJECT\GP` cho đến khi hết thời gian giữ lại.

### 3.3 Không đưa vào corpus/index

- `tmp`, cache, file log và file trung gian.
- Header/footer Công báo lặp lại.
- Trang nhà xuất bản và trang layout-only.
- Dòng kẻ, ô trống, chữ ký trống và ký tự OCR vô nghĩa.
- Placeholder lặp liên tiếp.
- Candidate chưa xác định được nguồn PDF hoặc checksum.
- Nội dung bị đánh dấu `needs_review`, `rejected` hoặc `superseded` nhưng chưa có quyết định promotion.

## 4. Cấu trúc thư mục workspace mới

```text
C:\PROJECT\GP-corpus-clean-v2\
├─ data\laws\
│  ├─ workspace_v2\
│  │  ├─ README.md
│  │  ├─ corpus_source_manifest.yaml
│  │  ├─ sources\
│  │  │  └─ pdfs\
│  │  ├─ documents\
│  │  │  ├─ normative\
│  │  │  ├─ forms_raw\
│  │  │  ├─ forms_normalized\
│  │  │  └─ tables_semantic\
│  │  ├─ review\
│  │  │  ├─ pending\
│  │  │  ├─ resolved\
│  │  │  └─ review_bundle.md
│  │  ├─ rejected\
│  │  ├─ manifests\
│  │  └─ reports\
│  └─ runtime\corpus\
│     ├─ releases\
│     ├─ current\
│     └─ previous\
└─ docs\03-corpus-data\
   └─ corpus-v2\
```

Quy tắc: chỉ `workspace_v2/manifests` quyết định file nào được build. Không dùng `rglob` trên toàn bộ `data/laws` để tự động nhặt file.

## 5. Manifest nguồn duy nhất

Mỗi tài liệu phải có một record:

```yaml
- doc_id: TT-13-2025-BCA-P1
  official_symbol: 13/2025/TT-BCA
  source_pdf: sources/pdfs/TT-13-2025-BCA__phan1.pdf
  source_sha256: <sha256>
  selected_candidate: documents/normative/TT-13-2025-BCA-P1.md
  normative_pages: 1-29
  appendix_pages: 30-94
  layout_only_pages: [95]
  review_status: pending_forms
  allowed_for_normative_index: true
  allowed_for_form_index: false
  promoted_release: null
```

Các trạng thái hợp lệ:

- `strict_clean`: được phép build và promote.
- `pending_ocr`: OCR chưa sạch.
- `pending_forms`: phần luật có thể sạch nhưng form chưa xử lý xong.
- `pending_tables`: còn bảng cần đối chiếu.
- `rejected`: không dùng.
- `superseded`: đã có bản mới thay thế.

Không dùng tên thư mục hoặc ngày run để suy ra trạng thái chất lượng.

## 6. Quy tắc xử lý phụ lục và form

### 6.1 Không xóa phụ lục khỏi hồ sơ nguồn

PDF gốc và bản `forms_raw` luôn được giữ để audit/citation. Form trống thô không đi vào normative index.

### 6.2 Tách hai sản phẩm

- `normative`: điều, khoản, điểm và nội dung sửa đổi/bãi bỏ/hướng dẫn.
- `attached_form`: tên mẫu, mục đích, nhóm trường, hướng dẫn, chú thích và liên kết tới văn bản mẹ.

Nếu demo chỉ hỏi pháp luật, có thể promote `normative` trước và giữ `attached_form` tắt bằng feature flag cho đến khi form đạt gate.

### 6.3 Chuẩn hóa placeholder

- Mỗi trường hoặc nhóm trường logic chỉ có một `[Cần điền thông tin]`.
- Không để dòng chỉ chứa placeholder lặp liên tiếp.
- Không để quá một placeholder trên một dòng trong bản normalized.
- Gộp `ngày ... tháng ... năm ...` thành `Ngày/tháng/năm: [Cần điền thông tin]`.
- Gộp nhiều dòng trống dưới một tiêu đề thành một trường mô tả, ví dụ `Nội dung vụ việc: [Cần điền thông tin]`.
- Không thay placeholder bằng dữ liệu giả.

Riêng TT-13 P1 hiện có 1.368 placeholder trong p.30–p.94, 577 dòng chỉ có placeholder, 189 dòng có ít nhất hai placeholder và có dòng tới 14 placeholder. Đây là blocker đối với form index hiện tại.

### 6.4 Chuẩn hóa mã mẫu và khoảng trắng

- `Mẫu số08TNĐS` → `Mẫu số 08/TNĐS`.
- `Mẫusố 08 / TNĐS` → `Mẫu số 08/TNĐS`.
- Không sửa số hiệu nếu không khớp danh sách mẫu được điều khoản mẹ dẫn chiếu hoặc PDF gốc.
- Giữ `form_id` ổn định, ví dụ `TT-13-2025-BCA-P1::mau_08_tnds`.

### 6.5 Nội dung giữ và nội dung bỏ khỏi embedding

Giữ:

- mã và tiêu đề mẫu;
- văn bản mẹ và trang nguồn;
- mục đích sử dụng;
- nhãn trường và nhóm trường;
- hướng dẫn, chú thích đánh số;
- danh mục tài liệu kèm theo;
- bảng có dữ liệu in sẵn;
- câu dẫn chiếu pháp lý in sẵn.

Không embedding:

- chuỗi dấu chấm/gạch để điền;
- placeholder trùng;
- khung, ô và đường kẻ;
- vùng ký tên trống nếu không có hướng dẫn;
- số trang, Công báo, nhà in;
- ký tự OCR không tạo thành từ/câu có nghĩa;
- sơ đồ trống không có nhãn semantic.

### 6.6 Chunk form

Mỗi form sinh tối đa các loại chunk sau:

1. `form_overview`: mã, tên, mục đích, văn bản mẹ.
2. `form_section_schema`: một chunk cho mỗi nhóm trường.
3. `form_instruction`: hướng dẫn/chú thích.
4. `form_reference_data`: bảng hoặc giá trị in sẵn.

Không chunk theo số token xuyên qua ranh giới hai mẫu.

## 7. Các giai đoạn migration

### P0 — Đóng băng và lập inventory

Mục tiêu: biết chính xác thứ gì đang được giữ, không phụ thuộc trí nhớ phiên làm việc.

Công việc:

1. Xuất `git status`, branch, commit và danh sách worktree.
2. Tạo inventory toàn bộ `raw`, `preprocessed`, `curation`, `eval`, `runtime`.
3. Tính SHA-256 cho 14 PDF nguồn và mọi candidate được chọn.
4. Đánh dấu `selected`, `archive_only`, `superseded`, `unknown`.
5. Không xóa hoặc đổi tên file trong P0.

Gate P0:

- 100% tài liệu trong manifest có đúng một PDF nguồn.
- Không có hai selected candidate cho cùng `doc_id + version`.
- Mọi selected candidate có checksum và đường dẫn nguồn.

### P0.5 — Clean toàn bộ canonical corpus tại workspace hiện tại

Mục tiêu: trước khi tạo workspace mới, mỗi PDF trong manifest phải có đúng một Markdown canonical đã vượt gate. Không clean các bản sao cũ trong `_runs`; chỉ sửa candidate được chọn và lưu kết quả canonical riêng.

Phạm vi:

- Tổng cộng 14 PDF/12 logical document trong `corpus_v1_manifest.yaml`.
- 6 tài liệu đang ở `clean_final_20260908` được tái kiểm tra, không mặc định pass chỉ vì tên file có `.clean`.
- 8 tài liệu còn risk phải xử lý hết OCR, bảng, phụ lục, metadata và format.
- Với PDF có nhiều phần nhưng cùng `doc_id`, mỗi phần vẫn có candidate/checksum riêng và quan hệ hợp nhất rõ ràng.

Danh sách làm việc:

| Nhóm | Tài liệu | Việc cần làm trước migration |
|---|---|---|
| Tái kiểm strict-clean | `LAW-DUONGBO-2024` | Chạy lại metadata/page/junk/table gate |
| Tái kiểm strict-clean | `LAW-TTATGTDB-2024-P1` | Chạy lại metadata/page/junk/table gate |
| Tái kiểm strict-clean | `LAW-TTATGTDB-2024-P2` | Chạy lại metadata/page/junk/table gate |
| Tái kiểm strict-clean | `ND-168-2024` | Chạy lại consensus/correction/page gate |
| Tái kiểm strict-clean | `ND-238-2026` | Chạy lại metadata/page/junk gate |
| Tái kiểm strict-clean | `TT-51-2025-BCA` | Rà lại bảng biển số và Phụ lục 02 |
| Còn risk | `ND-165-2024` | Xác nhận xử lý trang 76 rỗng và marker ingest |
| Còn risk | `ND-241-2026` | Rà toàn bộ candidate phụ lục/biểu mẫu |
| Còn risk | `TT-105-2026-BCA` | Rà candidate phụ lục/biểu mẫu |
| Còn risk | `TT-13-2025-BCA-P1` | Làm sạch form p.30–p.94, placeholder/ký tự dính/mã mẫu |
| Còn risk | `TT-13-2025-BCA-P2` | Rà candidate phụ lục/biểu mẫu và false table |
| Còn risk | `TT-47-2024-BGTVT` | Rà bảng thật, semantic table và toàn bộ form |
| Còn risk | `TT-65-2024-BCA` | Rà candidate phụ lục/biểu mẫu |
| Còn risk | `TT-79-2024-BCA` | Rà candidate phụ lục/biểu mẫu |

Quy trình cho từng tài liệu:

1. Chọn đúng candidate mới nhất bằng quyết định trong manifest, không chọn theo timestamp.
2. Đối chiếu số trang PDF và marker Markdown.
3. Sửa metadata tiếng Việt, title, issuer, số hiệu và ngày tháng.
4. Xóa header/footer, con dấu điện tử và trang furniture nhưng giữ page marker.
5. Rà OCR junk, ký tự dính, từ vỡ, mojibake và đoạn mất nghĩa theo context.
6. Đối chiếu điều/khoản/điểm, đặc biệt đoạn sửa đổi, bổ sung, thay thế và bãi bỏ.
7. Rà toàn bộ table detection; phân biệt bảng thật với prose/layout giả.
8. Xác định ranh giới `normative`, `attached_form`, `reference_table`, `layout_only`.
9. Làm sạch form: compact placeholder, chuẩn hóa mã mẫu và sinh schema semantic.
10. Chạy deterministic QA, Gemini review cho vùng nghi ngờ và manual review cho high-risk.
11. Ghi resolution theo trang và tính SHA-256 bản canonical.
12. Chỉ copy vào thư mục canonical khi mọi blocker của tài liệu bằng 0.

Thư mục staging trong workspace hiện tại:

```text
data/laws/preprocessed/canonical_v2_staging/
├─ normative/
├─ forms_normalized/
├─ tables_semantic/
├─ review_pending/
├─ review_resolved/
├─ document_manifests/
└─ quality_reports/
```

Gate P0.5 cho từng tài liệu:

- PDF hash và page count đã xác nhận.
- Marker trang đủ, liên tục, không trùng.
- Metadata UTF-8 sạch; không có `?`, mojibake hoặc issuer/title sai.
- Không còn OCR junk high severity.
- Không còn table/prose false positive chưa xử lý.
- Mọi bảng thật đã qua fidelity review.
- Mọi phụ lục được phân loại; form normalized đạt gate placeholder.
- Không có điều khoản luật bị đặt trong form index hoặc form bị coi là quy phạm.
- Review status là `strict_clean` và có report/checksum.

Gate toàn chiến dịch P0.5:

- Đủ **14/14 canonical Markdown** đạt `strict_clean`.
- `review_pending` bằng 0 đối với release scope.
- Manifest không còn trỏ vào `_runs/ocr_v2/*`.
- Build thử normative/form artifacts từ staging pass.
- Chỉ khi gate này pass mới được bắt đầu P1 tạo worktree mới.

### P1 — Tạo Git worktree sạch

Mục tiêu: có code sạch nhưng không làm mất thay đổi đang nằm ở workspace cũ.

Trình tự:

1. Chọn commit nền sau khi xác định những thay đổi code nào phải giữ.
2. Tạo branch `corpus/clean-v2` từ commit đó.
3. Tạo worktree `C:\PROJECT\GP-corpus-clean-v2`.
4. Chỉ cherry-pick hoặc áp dụng patch của thay đổi đã duyệt.
5. Sửa đường dẫn cứng trong `scripts/audit_pdf_table_candidates.py` và test chạy từ repo root mới.
6. Không copy `.git`, `.tmp`, `lab`, `graphify-out`, `.venv`, cache hoặc toàn bộ `data/laws`.

Lưu ý: worktree mới không tự chứa các file ignored/untracked đang dùng. Vì vậy P0 manifest và bước materialize ở P2 là bắt buộc.

Gate P1:

- `git status --short` của worktree mới sạch trước khi copy corpus.
- Test nền của code pass.
- Không còn executable path nào phụ thuộc `C:/PROJECT/GP`.
- Không có nested worktree hoặc symlink ngoài phạm vi mong muốn.

### P2 — Materialize corpus tối thiểu

Mục tiêu: copy đúng file dựa trên manifest.

Công việc:

1. Copy 14 PDF đã chọn vào `workspace_v2/sources/pdfs`.
2. Copy 14 canonical Markdown đã đạt strict-clean vào đúng `documents/normative` hoặc `forms_normalized`.
3. Không copy candidate còn `pending` hoặc `unknown` sang workspace mới.
4. Copy correction và resolution log đã xác minh vào `review/resolved`.
5. Sinh `copy_manifest.jsonl` gồm source, destination, size và SHA-256.
6. Verify checksum sau copy.
7. Chỉ có một canonical PDF store trong workspace mới; không duy trì thêm một bản `source_pdfs` song song dễ lệch checksum.

Gate P2:

- Checksum trước và sau copy giống tuyệt đối.
- Không có file ngoài manifest trong `documents/normative`.
- `review/pending` phải rỗng tại thời điểm migration ban đầu và không được build bởi lệnh production.

### P3 — Tách luật, bảng và biểu mẫu

Mục tiêu: một chunk không mang hai vai trò pháp lý khác nhau.

Công việc:

1. Xác định ranh giới normative/appendix/layout-only theo từng PDF.
2. Tách `normative`, `attached_form`, `reference_table`, `layout_only`.
3. Kiểm tra false table bằng PDF gốc.
4. Ghi quan hệ `form -> parent document -> điều khoản dẫn chiếu`.
5. Đưa vùng chưa chắc chắn về `review/pending`.

P3 trong workspace mới là bước xác minh lại. Nếu phát sinh `review/pending`, coi migration chưa đạt và quay lại P0.5 ở workspace cũ hoặc sửa trong một nhánh curation riêng; không tiếp tục build release.

TT-13 P1 phải được khóa:

- normative: p.1–p.29;
- form/appendix: p.30–p.94;
- layout-only: p.95;
- không có điều khoản luật mới sau p.29.

Gate P3:

- 100% trang có đúng một content class hoặc một danh sách block không chồng lấn.
- Không có heading `Điều ...` do nội dung form sinh ra.
- Không có prose bị nhận nhầm thành bảng ở p.19, p.24, p.86.

### P4 — Làm sạch và semantic hóa form

Mục tiêu: biến form trống thành dữ liệu có nghĩa cho retrieval.

Công việc:

1. Sửa encoding và ký tự dính.
2. Chuẩn hóa mã mẫu.
3. Gộp placeholder theo trường/nhóm trường.
4. Bỏ layout-only khỏi normalized output.
5. Sinh `form_manifest.jsonl`, `form_components.jsonl` và review bundle.
6. Gemini chỉ được dùng để đề xuất; mọi thay đổi số hiệu, tên trường hoặc căn cứ pháp lý phải đối chiếu PDF hoặc nguồn text đáng tin cậy.

Gate P4:

- 0 chuỗi placeholder lặp liên tiếp.
- Tối đa một placeholder trên mỗi dòng normalized.
- 0 heading dạng `Mẫu số08TNĐS` hoặc biến thể thiếu khoảng trắng/dấu `/` đã biết.
- 0 ký tự replacement/control và 0 mojibake trong metadata.
- Mỗi form có `form_id`, title, parent doc, source pages và review status.

### P5 — QA tự động và review thủ công

Mục tiêu: không gọi một tài liệu là clean chỉ vì script chạy xong.

Bộ kiểm thử:

1. Marker trang đủ, liên tục, không trùng.
2. Metadata YAML parse được và không hỏng tiếng Việt.
3. OCR junk scan và danh sách context theo trang.
4. Placeholder spam scan.
5. Form-id normalization scan.
6. Table/prose false-positive scan.
7. Dedupe theo content hash và similarity.
8. So mẫu/điều dẫn chiếu với PDF.
9. Review bundle gom theo tài liệu, mẫu và trang để kiểm tra một lần.

Gate P5:

- `strict_clean` chỉ được gắn bởi một lệnh promotion riêng sau khi tất cả blocker bằng 0.
- Mọi ngoại lệ phải có record `accepted_exception` kèm lý do và trang PDF.
- File risk không được âm thầm lọt vào build.

### P6 — Build hai index tách biệt

Index A — `normative_index`:

- luật, nghị định, thông tư, điều/khoản/điểm;
- bảng dữ liệu pháp lý đã duyệt;
- nội dung sửa đổi/bãi bỏ và quan hệ hiệu lực.

Index B — `form_index`:

- form overview;
- schema trường;
- hướng dẫn và chú thích;
- bảng reference in sẵn.

Routing:

- câu hỏi mức phạt, thẩm quyền, thời hạn, nghĩa vụ: chỉ ưu tiên normative;
- câu hỏi `mẫu nào`, `điền gì`, `hồ sơ gồm gì`: truy vấn form index;
- form không được dùng làm bằng chứng để suy ra nghĩa vụ nếu thiếu điều khoản mẹ.

Gate P6:

- Legal gold: form chunk không chiếm top kết quả cho câu hỏi mức phạt.
- Form gold: đúng form nằm trong top 5.
- Citation trả đúng PDF và trang.
- So sánh A/B: normative-only với hybrid normative + form.

### P7 — Release và canary

1. Build immutable release mới bằng `traffic_rag.corpus_release`.
2. Sinh `corpus-manifest.json` có checksum.
3. Validate và warm release.
4. Chạy retrieval gold, answer gold và smoke API local.
5. Chạy demo canary với form index tắt trước.
6. Nếu ổn, bật form routing có kiểm soát.
7. Atomic switch `current`; giữ `previous` để rollback.

Gate P7:

- Required runtime files đủ và checksum đúng.
- Không tăng regression so với release đang chạy.
- Không có answer coi placeholder là dữ kiện thật.
- Rollback rehearsal pass trước promotion.

### P8 — Lưu trữ và dọn workspace cũ

Chỉ thực hiện sau khi release mới chạy ổn và người dùng xác nhận.

1. Giữ workspace cũ tối thiểu 14 ngày sau promotion.
2. Xuất archive manifest trước khi dọn.
3. Ưu tiên xóa/recycle artifact tái sinh được: cache, render, benchmark report, runtime release cũ.
4. Không xóa PDF gốc, correction đã duyệt, gold/eval dùng trong gate hoặc release `current/previous`.
5. Mọi xóa material phải có danh sách chính xác, dung lượng thu hồi và khả năng phục hồi.

## 8. Kiểm thử migration bắt buộc

### Unit

- parser nhận đúng ranh giới normative/form;
- placeholder compactor idempotent;
- chuẩn hóa mã mẫu không sửa sai số hiệu;
- layout-only filter không xóa label/hướng dẫn;
- manifest reject file thiếu checksum.

### Fixture

- TT-13 P1 p.19 và p.24 vẫn là prose;
- TT-13 P1 p.86 vẫn là ghi chú form, không phải bảng;
- TT-13 P1 p.30 bắt đầu form;
- TT-13 P1 p.95 không vào index;
- chuỗi `Mẫu số08TNĐS` được chuẩn hóa;
- 10–20 ví dụ placeholder spam được gom đúng.

### Retrieval

- câu hỏi pháp lý không lấy blank form;
- câu hỏi tên/mục đích mẫu lấy đúng `form_overview`;
- câu hỏi cần điền gì lấy đúng `form_section_schema`;
- không dùng `[Cần điền thông tin]` làm keyword quyết định ranking.

### End-to-end

- build corpus từ workspace mới trên máy sạch;
- khởi động API bằng release mới;
- chạy gold questions hiện có;
- kiểm tra citation và trang PDF;
- switch/rollback release.

## 9. Tiêu chí hoàn thành

Migration chỉ được coi là xong khi:

- workspace mới có thể build từ manifest mà không đọc workspace cũ;
- mọi file production đều truy ngược được tới PDF + SHA-256;
- không còn đường dẫn trực tiếp tới `_runs/ocr_v2/*` trong manifest production;
- `documents/normative` chỉ chứa file strict-clean;
- risk và rejected nằm ngoài build path;
- form raw không nằm trong normative index;
- placeholder/form junk đạt gate P4;
- retrieval và answer gold không regression;
- release mới validate, warm, canary và rollback thành công;
- workspace cũ chưa bị xóa trước xác nhận cuối.

## 10. Thứ tự triển khai đề xuất

1. Làm P0 và sinh inventory/migration manifest.
2. Chạy P0.5 tại workspace hiện tại: tái kiểm 6 file đang clean và xử lý dứt điểm 8 file còn risk.
3. Làm sạch TT-13 P1 p.30–p.94 làm pilot cho pipeline form.
4. Áp dụng cùng pipeline cho tất cả tài liệu/phụ lục còn lại.
5. Chỉ khi đạt 14/14 strict-clean mới chốt commit nền và tạo worktree mới.
6. Materialize đúng 14 PDF + 14 canonical Markdown bằng allowlist/checksum.
7. Build normative index trước; form index sau.
8. Canary, promote, theo dõi rồi mới lập danh sách dọn file cũ.

## 11. Rollback

- Workspace cũ không bị thay đổi trong migration nên luôn là nguồn rollback thủ công.
- Runtime giữ `current` và `previous`.
- Mỗi release có checksum và source manifest.
- Nếu retrieval/answer gate fail: không switch `current`.
- Nếu canary fail sau switch: chạy rollback về `previous`; không sửa trực tiếp release đã đóng băng.

## 12. Deliverable dự kiến

- `corpus_source_manifest.yaml`
- `copy_manifest.jsonl`
- `workspace_inventory.json`
- `form_manifest.jsonl`
- `form_components.jsonl`
- `review_bundle.md`
- `corpus_quality_report.json`
- `retrieval_report.json`
- immutable runtime release + `corpus-manifest.json`
- migration completion report và danh sách artifact cũ có thể dọn
