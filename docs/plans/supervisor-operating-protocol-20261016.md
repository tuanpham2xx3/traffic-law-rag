# Supervisor Operating Protocol

Supervisor chính đọc `reports/current-law-v1/execution-ledger-20261016.json` và chạy theo `bounded-demo-execution-runbook-20261016.md`.

Mỗi worker phải trả về commit, test command, artifact, metric và gate. Worker quá `watchdog_seconds` bị coi là stalled; supervisor thu hồi và chạy lại nhánh đó. Supervisor không stage dirty file ngoài phạm vi worker, không sửa Gold/corpus để tăng điểm, và không chạy checkpoint sau nếu gate trước còn FAIL.

Khi gate FAIL, supervisor đọc `repair_queue` và phân tuyến tự động theo nhóm lỗi. Mỗi case được retry tối đa 3 vòng. Sau vòng thứ ba nếu vẫn không đạt, supervisor ghi `STOP_NOT_MET_*` phù hợp; riêng source thiếu trong corpus phải dừng ở `STOP_NOT_MET_SOURCE_COVERAGE`, không tự tạo citation.

Lệnh kiểm tra:

```powershell
py tools/ops/plan_supervisor.py --json
```

Chỉ kết thúc khi ledger có `DONE_ALL_GATES` hoặc `STOP_NOT_MET_*` kèm artifact và bằng chứng.
