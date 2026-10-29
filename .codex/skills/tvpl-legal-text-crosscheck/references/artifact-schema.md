# Artifact schema

Xuất JSON/JSONL theo cấu trúc dưới đây. Trường chưa xác minh dùng `null` kèm lý
do; không bịa metadata.

```json
{
  "schema": "tvpl-ocr-crosscheck-v1",
  "instrument": {
    "symbol": "151/2024/ND-CP",
    "title": "...",
    "issuer": "...",
    "issued_date": "YYYY-MM-DD",
    "source_edition": "original|amended|consolidated|unknown",
    "ocr_path": "...",
    "ocr_sha256": "...",
    "ocr_text_sha256": "...",
    "ocr_physical_pages": [1],
    "page_map_path": "...",
    "page_map_sha256": "..."
  },
  "tvpl": {
    "url": "https://thuvienphapluat.vn/van-ban/...",
    "accessed_at": "RFC3339",
    "page_title": "...",
    "html_sha256": "...",
    "language": "vi",
    "web_edition": "original|updated|consolidated|translation|unknown",
    "article_selector": "a[name='dieu_7']",
    "article_outer_html": "...",
    "article_text": "...",
    "article_text_sha256": "..."
  },
  "markers": [{
    "anchor": "dieu_7",
    "data_type": "amend-guidance",
    "data_action": "use",
    "text": "Điều 7...",
    "outer_html": "<a ...>...</a>"
  }],
  "relations": [{
    "type": "amends",
    "from_symbol": "184/2025/ND-CP",
    "from_article": "Điều 27 khoản 1",
    "to_symbol": "151/2024/ND-CP",
    "to_article": "Điều 7",
    "operative_quote": "...",
    "operative_quote_sha256": "...",
    "official_url": "https://...",
    "official_snapshot_path": "...",
    "official_snapshot_sha256": "...",
    "effective_date": "YYYY-MM-DD",
    "effective_date_quote": "...",
    "physical_pages": [1],
    "verdict": "verified|blocked",
    "reviewer": "...",
    "provenance": "..."
  }],
  "search_ledger": [{
    "query": "site:thuvienphapluat.vn/van-ban ...",
    "searched_at": "RFC3339",
    "direction": "incoming|outgoing",
    "result_url": "https://...",
    "disposition": "accepted|rejected|blocked",
    "reason": "..."
  }],
  "closure": {
    "max_depth": 4,
    "visited_keys": ["151/2024/ND-CP|Điều 7|incoming"],
    "remaining_queue": [],
    "unverified_edges": [],
    "marker_inventory_complete": true,
    "reverse_search_complete": true
  },
  "comparisons": [{
    "location": "Điều 7 khoản 2",
    "ocr_quote": "...",
    "tvpl_quote": "...",
    "official_quote": "...",
    "classification": "ocr_error_verified|web_text_suspect|edition_difference|layout_or_table_unverified|blocked",
    "proposed_text": "...",
    "review_status": "pending|approved|rejected"
  }],
  "coverage_complete": false,
  "admitted": false,
  "completion_gates": {
    "ocr_binding": false,
    "tvpl_dom_binding": false,
    "marker_inventory": false,
    "search_ledger": false,
    "relation_queue_empty": false,
    "official_snapshots": false,
    "ocr_diff": false,
    "component_and_gold_registry": false,
    "old_edition_unchanged": true
  },
  "status": "crosscheck_complete|blocked",
  "blocked_reasons": []
}
```

## Invariants

- `amend-guidance` gộp sửa đổi và hướng dẫn; không suy ra loại quan hệ từ marker.
- Mỗi cạnh phải trỏ điều/khoản tạo quan hệ, không chỉ trang tiêu đề.
- `tvpl_quote` không thay `official_quote` ở verdict pháp lý.
- Tách text nguyên gốc, sau sửa đổi và hợp nhất thành các edition.
- Bảng/phụ lục chỉ đạt khi cấu trúc hàng/cột được kiểm.
- Generic mention không tạo hard edge; kiểm component và Gold-blocked registry.
- `coverage_complete=true` chỉ khi mọi completion gate true và queue/unverified
  edge đều rỗng; không dùng riêng một boolean do upstream cung cấp.
