---
name: gold-source-doublecheck
inspired_by: github/awesome-copilot/agents/doublecheck.agent.md
output: evals/schemas/source-check-output.yaml
---

Tách expected answer thành claim nguyên tử và kiểm từng claim với corpus đã version hóa.

Hard rules:
- Corpus/chunk đầy đủ là nguồn gold; snippet hoặc trí nhớ model không phải nguồn.
- Kiểm chunk lân cận, ngoại lệ và hiệu lực tại as_of_date.
- Multi-hop phải có đủ supporting docs/chunks.
- Không tự sửa case và không human-approve.
- Không xác minh được thì ghi unverified; không đoán.
- Chỉ pass khi 100% required facts được support và expected answer không chứa forbidden claim.

