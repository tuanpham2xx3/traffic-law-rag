# CIT-02 OCR audit

All entries are exact, deterministic replacements scoped to one corpus chunk.
The official source is Nghị định 168/2024/NĐ-CP published by the Government.

| Correction | Chunk | Field | Review |
|---|---|---|---|
| `điều khiến` / `ô fô` / `xe chớ` → `điều khiển` / `ô tô` / `xe chở` | `ND-168-2024::dieu_6::khoan_5::diem_a::0091` | heading | reviewed |
| `ĐIỀỄM` → `ĐIỂM` | same | chapter heading | reviewed |
| `hành vị` → `hành vi` | same | text | reviewed |
| `¡Yượt` → `vượt` | same | text | reviewed |

No amount, vehicle class, article, clause, point, or punctuation is intentionally
changed. The build fails if an original string is absent, duplicated within its
target field, or if a correction targets an unknown chunk.
