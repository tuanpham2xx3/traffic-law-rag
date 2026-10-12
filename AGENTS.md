## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Sub-agent delegation

For every non-trivial task, always consider whether the work can be split into
independent tracks and delegated to sub-agents before executing a long
sequential workflow. Prefer delegation for parallel investigation, test
triage, code review, documentation review, and independent implementation
surfaces. Give each sub-agent a narrow scope, explicit files or questions, and
a concrete deliverable; keep integration, conflict resolution, final testing,
and user-facing conclusions in the main agent. If no callable sub-agent tool is
available in the current session, state that constraint briefly and continue
with the safest local parallelization available.

## End-to-end execution rule

When the user says `làm đi`, `tiếp tục`, `làm theo plan`, or equivalent, the
agent must continue autonomously through the current approved plan and its
next checkpoint. Do not ask for confirmation on choices already fixed by the
plan. Record each checkpoint's command, artifact, metric, and gate result,
then proceed to the next unfinished step.

The agent may stop only for missing authority or secret, destructive or
security-sensitive action, provider/quota budget exhaustion, a critical safety
failure, or an actual plan contradiction requiring a new decision. A routine
test failure is not a reason to stop: diagnose it, add a regression test, fix
it, rerun the relevant suite, and continue.

The agent must not claim `done` from a smoke test or partial result. It must
finish at the plan's explicit PASS/STOP_NOT_MET condition, commit completed
work, and provide one final Vietnamese report with completed steps, exact
artifacts, metrics, remaining blockers, and the next locked action.

## Điều kiện được ngừng làm việc

Agent chỉ được tự ngừng một luồng công việc khi đã thỏa một trong hai điều
kiện sau:

1. **Hoàn thành:** tất cả checkpoint bắt buộc của plan đã đạt PASS, artifact
   đã được tạo và kiểm tra, test/metric đã được ghi nhận, thay đổi đã commit
   (nếu có), và không còn hạng mục bắt buộc nào trong plan.
2. **Dừng có kiểm soát:** đạt điều kiện `STOP_NOT_MET` được plan định nghĩa,
   hoặc gặp blocker thật sự gồm thiếu quyền/secret, hết quota/provider, rủi ro
   phá hủy hoặc bảo mật cần người dùng quyết định, lỗi an toàn nghiêm trọng,
   hay mâu thuẫn kế hoạch không thể tự giải quyết. Khi đó phải ghi rõ lệnh,
   artifact, bằng chứng blocker và hành động tiếp theo bị khóa.

Không được ngừng chỉ vì một smoke test pass, một phần việc hoàn tất, gặp lỗi
test thông thường, cần hỏi lại lựa chọn đã được plan chốt, hoặc vì luồng dài.
Lỗi thông thường phải được chẩn đoán, sửa, thêm regression test nếu cần, chạy
lại và tiếp tục đến checkpoint kế tiếp.

Nếu người dùng nói `làm đi`, `tiếp tục`, `làm theo plan`, hoặc tương đương,
phải tiếp tục cho đến khi đạt một trong hai điều kiện trên; không được tự ý
ngắt giữa các checkpoint và không hỏi xác nhận lại các quyết định đã khóa.
