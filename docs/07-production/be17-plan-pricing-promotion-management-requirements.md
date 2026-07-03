# BE-17 — Plan, Pricing, Promotion Management Requirements

Date: 2026-07-03

Status: `BE-17A-E minimal implemented with provider disabled`

Owner-facing goal: backend quản lý được gói Free/Pro, giá tiền, ưu đãi giảm
giá, trạng thái khuyến mãi, quyền lợi theo gói, và cung cấp contract ổn định
để frontend hiển thị popup nâng cấp gói mà không hard-code pricing trong FE.

## 1. Goal

BE-17 bổ sung một lớp "commercial configuration" server-owned cho hệ thống:

- Định nghĩa gói dịch vụ như `free`, `pro`, các tên hiển thị, mô tả, badge,
  trạng thái active/hidden/deprecated.
- Quản lý giá theo tiền tệ, chu kỳ thanh toán, thời điểm hiệu lực, giá niêm
  yết, giá khuyến mãi và thông tin VAT/tax nếu cần.
- Quản lý promotion/discount/coupon theo rule rõ ràng, có thời hạn, audit,
  rollback và chống áp sai khuyến mãi.
- Trả API public an toàn cho frontend hiển thị bảng gói.
- Trả API authenticated cho tài khoản hiện tại biết gói đang dùng, quyền lợi,
  hạn mức, khuyến mãi đủ điều kiện.
- Chuẩn bị sẵn boundary cho thanh toán thật sau này, nhưng BE-17 chưa bắt buộc
  tích hợp payment provider nếu chưa có quyết định sản phẩm.

BE-17 hoàn thành khi FE không cần hard-code giá `99.000đ/tháng`, badge `Gợi ý`,
feature list, hay trạng thái `Đang dùng`; toàn bộ dữ liệu đó đến từ backend.

## 2. Non-goals

- Không tự động thu tiền hoặc lưu thông tin thẻ trong BE-17.
- Không xử lý PCI/card data trong hệ thống. Nếu cần thanh toán, dùng provider
  như Stripe/Paddle/PayOS/OnePay/VNPay/MoMo/ZaloPay với hosted checkout hoặc
  tokenization.
- Không để frontend quyết định entitlement, quota, plan hiện tại, hoặc discount
  cuối cùng.
- Không để admin sửa trực tiếp row production mà không audit.
- Không thay đổi core RAG/source verification để "bán gói" trong BE-17. Gói chỉ
  điều khiển quota, ưu tiên, lịch sử, export, và tính năng product.

## 3. Current frontend state

Tính đến 2026-07-03, frontend có popup nâng cấp gói trong account menu:

- Gói `Free` hiển thị `0đ / tháng`, badge `Đang dùng`.
- Gói `Pro` hiển thị thử `99.000đ / tháng`, badge `Gợi ý`.
- Feature list và CTA đang hard-code trong FE.
- CTA Pro chỉ là UI mock, chưa có backend checkout/subscription.

BE-17 phải thay phần hard-code này bằng API.

## 4. Core concepts

### 4.1 Plan

Plan là cấp sản phẩm ổn định, ví dụ:

- `free`
- `pro`
- future: `team`, `business`, `trial`

Plan không nên bị xóa vật lý nếu từng được user sử dụng. Dùng trạng thái
`active`, `hidden`, `deprecated`.

Recommended fields:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `id` | string/uuid | yes | Internal immutable ID. |
| `code` | string | yes | Stable public code, e.g. `free`, `pro`. Unique. |
| `display_name` | string | yes | `Free`, `Pro`. |
| `description` | string | yes | Short copy for card body. |
| `badge_label` | string/null | no | `Đang dùng`, `Gợi ý`, `Mới`, etc. |
| `sort_order` | integer | yes | UI order. |
| `status` | enum | yes | `active`, `hidden`, `deprecated`. |
| `created_at` / `updated_at` | timestamp | yes | Server timestamps. |

### 4.2 Price

Price là giá theo plan, tiền tệ, chu kỳ và thời điểm hiệu lực. Không sửa giá
cũ bằng update phá lịch sử; tạo price version mới.

Recommended fields:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `id` | string/uuid | yes | Internal immutable ID. |
| `plan_id` | uuid | yes | FK to plan. |
| `currency` | string | yes | `VND` first release. |
| `amount_minor` | integer | yes | VND có thể lưu đồng nguyên, e.g. `99000`. |
| `billing_interval` | enum | yes | `month`, `year`, `one_time`. |
| `tax_included` | boolean | yes | True nếu giá đã gồm VAT. |
| `display_suffix` | string/null | no | e.g. `/ tháng`, `/ năm`. |
| `effective_from` | timestamp | yes | Start. |
| `effective_until` | timestamp/null | no | End. Null = current until replaced. |
| `status` | enum | yes | `active`, `scheduled`, `expired`, `archived`. |

Rules:

- At most one active current price per `(plan, currency, billing_interval)`.
- Price shown to user must be resolved by server at request time.
- Historical invoices/subscriptions must point to the original price ID, not
  recalculate from latest price.

### 4.3 Entitlement

Entitlement là quyền lợi/hạn mức do plan cấp.

Example keys:

| Key | Example value | Purpose |
| --- | ---: | --- |
| `questions_per_day` | `20` / `200` | Daily answer quota. |
| `conversations_history_days` | `7` / `365` | History retention. |
| `priority_queue` | `false` / `true` | Request priority. |
| `export_summary` | `false` / `true` | Export answer summary. |
| `law_update_tracking` | `false` / `true` | Theo dõi thay đổi văn bản. |
| `max_context_memories` | `0` / `50` | If integrated with BE-14 memory. |

Entitlement values must be enforced backend-side. FE only displays them.

### 4.4 Promotion

Promotion là chiến dịch giảm giá hoặc ưu đãi có rule.

Supported first-release promotion types:

- `percentage_off`: giảm theo %, ví dụ 20%.
- `amount_off`: giảm số tiền cố định, ví dụ 30000 VND.
- `trial_days`: dùng thử Pro N ngày.
- `intro_price`: giá giới thiệu trong N billing cycles.
- `coupon_code`: mã nhập tay, e.g. `GPROAD20`.

Recommended fields:

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `id` | uuid | yes | Internal ID. |
| `code` | string/null | no | Null nếu auto promotion. |
| `name` | string | yes | Internal/admin name. |
| `display_label` | string/null | no | `Giảm 20%`, `Dùng thử 7 ngày`. |
| `promotion_type` | enum | yes | See types above. |
| `value` | integer/json | yes | Percent, amount, days, etc. |
| `currency` | string/null | no | Required for amount discount. |
| `starts_at` / `ends_at` | timestamp | yes | Valid window. |
| `max_redemptions` | integer/null | no | Global cap. |
| `max_redemptions_per_user` | integer | yes | Usually `1`. |
| `eligible_plan_codes` | string[] | yes | e.g. `["pro"]`. |
| `eligible_user_segments` | string[] | no | e.g. `new_user`, `returning_user`. |
| `stacking_policy` | enum | yes | `exclusive` first release. |
| `status` | enum | yes | `draft`, `active`, `paused`, `expired`, `archived`. |

Rules:

- Server validates promotion eligibility at redemption time.
- Promotion cannot apply to hidden/deprecated plan unless explicitly allowed.
- Promotion cannot make final price negative.
- Promotion redemption must be idempotent by `(user_id, promotion_id,
  target_plan, billing_interval)`.
- Expired/paused promotion must not be applied even if FE cached old config.
- Coupon code comparison should be case-insensitive and normalized.

## 5. Data model recommendation

Minimum tables:

```text
plans
plan_prices
plan_entitlements
promotions
promotion_redemptions
user_subscriptions
billing_events
commercial_audit_log
```

Optional later:

```text
invoices
payment_provider_customers
payment_provider_checkouts
plan_feature_display_items
```

### 5.1 `user_subscriptions`

Represents the user's current commercial state.

Recommended fields:

| Field | Notes |
| --- | --- |
| `id` | UUID. |
| `user_id` | Supabase auth user ID. |
| `plan_id` | Current plan. |
| `price_id` | Price at subscription start/current cycle. |
| `status` | `active`, `trialing`, `past_due`, `cancelled`, `expired`. |
| `current_period_start` / `current_period_end` | Needed for paid cycle/trial. |
| `cancel_at_period_end` | Boolean. |
| `source` | `system`, `admin`, `provider`, `migration`. |
| `created_at` / `updated_at` | Timestamps. |

Free users may have either:

- explicit `user_subscriptions` row with plan `free`; or
- no row and server resolves default free plan.

Pick one approach and document it. Explicit row is easier for audit and future
plan migration; default resolution is simpler for anonymous/auth bootstrap.

### 5.2 `billing_events`

Append-only log for subscription lifecycle:

- `subscription_created`
- `subscription_changed`
- `subscription_cancelled`
- `promotion_redeemed`
- `price_changed`
- `checkout_created`
- `checkout_completed`
- `payment_failed`

Events must not contain raw card/payment sensitive data.

### 5.3 `commercial_audit_log`

Append-only admin/product config audit:

- who changed plan/price/promotion;
- before/after JSON;
- reason;
- request ID/IP/user agent if available;
- timestamp.

Do not allow silent changes to active prices/promotions.

## 6. API contract

### 6.1 Public plan catalog

```http
GET /v1/plans
```

Purpose: FE renders upgrade popup before/after login without hard-code.

Response:

```json
{
  "currency": "VND",
  "plans": [
    {
      "code": "free",
      "display_name": "Free",
      "description": "Tiếp tục hỏi đáp với quyền truy cập cơ bản.",
      "badge_label": null,
      "sort_order": 10,
      "price": {
        "amount_minor": 0,
        "currency": "VND",
        "billing_interval": "month",
        "display": "0đ",
        "display_suffix": "/ tháng",
        "tax_included": true
      },
      "feature_title": "Bao gồm",
      "features": [
        "Hỏi đáp giao thông đường bộ",
        "Dẫn nguồn văn bản chính thức",
        "Lưu lịch sử hỏi đáp cơ bản"
      ]
    },
    {
      "code": "pro",
      "display_name": "Pro",
      "description": "Tối ưu cho người dùng cần tra cứu thường xuyên.",
      "badge_label": "Gợi ý",
      "sort_order": 20,
      "price": {
        "amount_minor": 99000,
        "currency": "VND",
        "billing_interval": "month",
        "display": "99.000đ",
        "display_suffix": "/ tháng",
        "tax_included": true
      },
      "feature_title": "Nâng cấp thêm",
      "features": [
        "Ưu tiên xử lý câu hỏi",
        "Lịch sử hỏi đáp mở rộng",
        "Theo dõi thay đổi văn bản mới",
        "Xuất tóm tắt câu trả lời"
      ]
    }
  ],
  "cache": {
    "version": "plans-2026-07-03-001",
    "max_age_seconds": 300
  }
}
```

Notes:

- `display` is server formatted for Vietnamese UI. FE may display directly.
- Also keep raw `amount_minor`, `currency`, `billing_interval` for future logic.
- Return only active plans and active/scheduled-now prices.

### 6.2 Authenticated account plan

```http
GET /v1/account/plan
Authorization: Bearer <supabase-user-jwt>
X-CSRF-Token: <session-csrf>
```

Response:

```json
{
  "current_plan_code": "free",
  "status": "active",
  "current_period_end": null,
  "entitlements": {
    "questions_per_day": 20,
    "conversations_history_days": 7,
    "priority_queue": false,
    "export_summary": false,
    "law_update_tracking": false
  },
  "eligible_promotions": [
    {
      "promotion_id": "promo_intro_pro_20",
      "code": null,
      "display_label": "Giảm 20% tháng đầu",
      "target_plan_code": "pro",
      "expires_at": "2026-08-01T00:00:00Z"
    }
  ]
}
```

### 6.3 Validate coupon/promotion

```http
POST /v1/promotions/validate
Authorization: Bearer <supabase-user-jwt>
X-CSRF-Token: <session-csrf>
Content-Type: application/json
```

Request:

```json
{
  "coupon_code": "GPROAD20",
  "target_plan_code": "pro",
  "billing_interval": "month"
}
```

Response:

```json
{
  "valid": true,
  "promotion_id": "promo_gproad20",
  "display_label": "Giảm 20%",
  "price_before": {
    "amount_minor": 99000,
    "display": "99.000đ"
  },
  "discount": {
    "amount_minor": 19800,
    "display": "19.800đ"
  },
  "price_after": {
    "amount_minor": 79200,
    "display": "79.200đ"
  },
  "expires_at": "2026-08-01T00:00:00Z"
}
```

Invalid response should be explicit and non-leaky:

```json
{
  "valid": false,
  "reason": "not_eligible"
}
```

Allowed invalid reasons:

- `not_found`
- `expired`
- `paused`
- `not_eligible`
- `already_redeemed`
- `plan_not_supported`
- `currency_not_supported`

### 6.4 Create checkout or subscription intent

If payment provider is not ready, return a safe not-ready state:

```http
POST /v1/billing/checkout
Authorization: Bearer <supabase-user-jwt>
X-CSRF-Token: <session-csrf>
Content-Type: application/json
```

Request:

```json
{
  "target_plan_code": "pro",
  "billing_interval": "month",
  "promotion_id": "promo_gproad20"
}
```

Response when provider is not integrated:

```json
{
  "status": "not_available",
  "message": "Tính năng thanh toán sẽ được mở sau."
}
```

Response when provider is integrated:

```json
{
  "status": "checkout_created",
  "checkout_url": "https://provider.example/checkout/...",
  "expires_at": "2026-07-03T12:15:00Z"
}
```

Rules:

- Server recomputes price and promotion. Do not trust FE-submitted price.
- Use idempotency key per user/request if FE retries.
- Checkout creation must write a billing event.

## 7. Admin/backoffice requirements

Minimum admin capabilities:

- List/create/update plan display fields.
- Create a new price version for a plan.
- Schedule price activation.
- Pause/archive promotions.
- Set promotion caps and validity windows.
- View promotion redemption counts.
- View user current plan and subscription status.
- Manually grant/revoke a plan only with reason and audit.

Security:

- Admin endpoints require server-side role authorization, not just hidden FE.
- Audit every mutation.
- Do not expose admin endpoints to anonymous/browser public origins unless
  protected by existing admin auth and CSRF rules.
- Consider requiring a second confirmation for active price/promotion changes.

## 8. Enforcement points

Plan state must affect backend behavior in these places:

- Daily/monthly quota calculation.
- Queue priority if `priority_queue=true`.
- Conversation history retention/load limit.
- Export/tóm tắt endpoint access.
- Law update tracking endpoint access.
- Future memory/context limits if BE-14 memory is monetized.

FE must never be the only enforcement layer.

## 9. Caching and consistency

- Public `/v1/plans` can be cached for 5 minutes with version.
- Authenticated `/v1/account/plan` should not be publicly cached.
- If plan config changes, version string changes.
- FE should re-fetch plan catalog when upgrade modal opens if cache is stale.
- Checkout must always use fresh server-side price resolution.

## 10. Analytics and metrics

Safe metrics:

- `plan_catalog_fetch_count`
- `checkout_create_count`
- `checkout_create_not_available_count`
- `promotion_validate_count`
- `promotion_validate_invalid_count` by low-cardinality reason
- `promotion_redeemed_count`
- `subscription_status_count` by status/plan

Do not log:

- raw coupon attempts with user PII;
- full JWT claims;
- provider secrets;
- payment instrument details.

## 11. Error handling

Recommended error envelope:

```json
{
  "error": {
    "code": "promotion_expired",
    "message": "Ưu đãi này đã hết hạn.",
    "request_id": "req_..."
  }
}
```

Important cases:

- No current price for active plan: return `500` to FE and alert.
- User already on target plan: return `409 already_on_plan`.
- Promotion expired between validation and checkout: checkout returns fresh
  `promotion_expired`, with current non-discounted price if useful.
- Provider timeout: no subscription mutation until webhook/confirmed provider
  result.

## 12. Suggested slicing

### BE-17A — Static server-owned plan catalog

- Tables or config-backed catalog for plans/prices/features.
- `GET /v1/plans`.
- `GET /v1/account/plan` returning current free/default plan.
- FE can remove hard-code.

### BE-17B — Entitlement enforcement

- Add entitlement resolver for account plan, `/v1/ask` quota, and default Free
  fallback.
- Wire question quota and queue priority gates for `questions_per_day` and
  `priority_queue`.
- Wire history/export/law tracking gates when those feature boundaries are
  product-active.
- Tests proving FE cannot bypass paid-only flags.

### BE-17C — Promotion engine

- Promotion tables.
- Coupon normalization.
- `POST /v1/promotions/validate`.
- Redemption/idempotency model.

### BE-17D — Checkout boundary

- `POST /v1/billing/checkout`.
- If no provider: return `not_available`.
- If provider selected: hosted checkout + webhook skeleton.
- Billing event append-only log.

### BE-17E — Admin operations and audit

- Ops-only admin mutation endpoints for promotion status/caps/windows.
- Ops-only manual subscription grant/revoke.
- Commercial audit log with reason-required mutations.
- Promotion pause/archive.
- Price version scheduling remains out of the minimal BE-17E scope.

## 13. Test plan

Unit tests:

- plan catalog filters hidden/deprecated plans;
- one active price rule;
- VND display formatting;
- entitlement resolver for free/pro;
- coupon normalization and invalid reasons;
- promotion cannot create negative price;
- redemption idempotency.

API tests:

- anonymous `GET /v1/plans`;
- authenticated `GET /v1/account/plan`;
- coupon validation success/failure;
- checkout not available response;
- CSRF/auth required for authenticated mutations.

Security tests:

- FE-sent price ignored;
- hidden plan cannot be purchased;
- expired promotion cannot be applied;
- promotion max redemption cap enforced concurrently;
- admin mutation without admin role denied;
- audit row exists for every admin mutation.

Migration tests:

- existing users resolve to Free safely;
- no subscription row fallback works or explicit Free rows are backfilled;
- old plan/price versions remain readable.

## 14. FE contract notes

Frontend should expect:

- `GET /v1/plans` drives upgrade modal cards.
- `GET /v1/account/plan` marks current plan and user entitlements.
- Plan cards need stable fields: `code`, `display_name`, `description`,
  `badge_label`, `price.display`, `price.display_suffix`, `feature_title`,
  `features`.
- CTA label can be FE-derived:
  - current plan: `Gói hiện tại`;
  - upgradeable plan: `Nâng cấp lên <display_name>`;
  - checkout unavailable: show disabled or toast message from backend.

Do not require FE to know discount math. FE can show server returned
`price_before`, `discount`, and `price_after`.

## 15. Review notes / phản biện

Các điểm dễ sai nếu triển khai vội:

- Hard-code giá trong FE hoặc env rồi quên thay khi chạy khuyến mãi.
- Sửa row price hiện tại thay vì tạo version mới, làm sai lịch sử hóa đơn.
- Validate coupon ở FE rồi checkout tin vào giá đã validate trước đó.
- Cho phép nhiều promotion stack với nhau khi chưa có rule rõ.
- Không audit admin sửa giá hoặc pause promotion.
- Không xử lý race condition ở `max_redemptions`.
- Tạo subscription paid trước khi provider xác nhận thanh toán.
- Quên fallback cho user cũ chưa có subscription row.
- Dùng `aria/current plan` trong UI làm enforcement thay vì BE entitlement.
- Log raw coupon/user/payment data quá chi tiết.

Khuyến nghị sản phẩm: ship BE-17A trước để FE bỏ mock pricing, sau đó mới mở
promotion/checkout. Đừng gắn provider thanh toán trước khi model plan/price và
entitlement đã ổn.

## 16. Implementation decisions to lock before coding

These decisions must be explicit in the BE-17 implementation PR. Do not leave
them as hidden assumptions in handlers or tests.

### 16.1 First implementation scope

Recommended first shippable scope is `BE-17A` only:

- server-owned plan catalog;
- server-owned price display;
- server-owned feature list;
- authenticated account plan resolver;
- default Free entitlement resolver;
- no real checkout provider;
- no admin mutation UI/API yet.

`BE-17A` may use a config-backed seed or SQLite-backed tables, but the API
shape must already match the future database-backed contract. If config-backed
is chosen first, code must isolate the catalog provider behind a small service
interface so later migration to tables does not touch every route.

### 16.2 Free user resolution

Use this rule unless product decides otherwise:

- anonymous users can call `GET /v1/plans`;
- authenticated users without a subscription row resolve to plan `free`;
- paid/trial users must have an explicit `user_subscriptions` row;
- BE-17A does not need to backfill Free rows for every historical user.

This keeps rollout safe and avoids a migration that writes one row per existing
user before there is a real paid subscription lifecycle.

### 16.3 Money representation

- Store all amounts as integer `amount_minor`.
- For `VND`, `amount_minor` equals whole VND, e.g. `99000`.
- Never use float for price, discount, tax, or final amount.
- Server returns both raw fields and formatted Vietnamese display strings.
- FE must not format by guessing locale rules when `price.display` is present.

### 16.4 Currency and billing interval in first release

First release supports:

- currency: `VND`;
- billing interval: `month`;
- plans: `free`, `pro`.

Return `400 unsupported_currency` or `400 unsupported_billing_interval` for
unsupported inputs to mutation/validation endpoints. Do not silently coerce.

### 16.5 API compatibility

All new API fields should be additive. If a future field is unknown to FE, FE
must be able to ignore it. If a required field is missing from server config,
BE should fail readiness/tests rather than return partial plan cards.

## 17. Detailed BE-17A requirements

`BE-17A` is ready for implementation when the following requirements are
accepted.

### 17.1 Catalog service

Create a service/module responsible for commercial catalog resolution. It should
provide at least:

- `list_public_plans(now, currency, billing_interval)`;
- `get_plan_by_code(code)`;
- `resolve_current_price(plan_code, currency, billing_interval, now)`;
- `resolve_entitlements(plan_code)`;
- `resolve_account_plan(user_id, now)`;
- `catalog_version()`.

The API layer should not manually assemble prices/features/entitlements from
raw rows or config scattered across handlers.

### 17.2 Required seed data

Initial catalog must include:

```text
Plan free:
  display_name: Free
  price: 0 VND / month
  status: active
  entitlements:
    questions_per_day: current Free quota decision
    conversations_history_days: current Free history decision
    priority_queue: false
    export_summary: false
    law_update_tracking: false

Plan pro:
  display_name: Pro
  price: 99000 VND / month
  status: active
  badge_label: Gợi ý
  entitlements:
    questions_per_day: current Pro quota decision
    conversations_history_days: current Pro history decision
    priority_queue: true/false per product decision
    export_summary: true
    law_update_tracking: true
```

If exact quota values are not finalized, the implementation must use named
constants and mark them in the PR. Do not hide placeholder values inside tests.

### 17.3 Feature display source

Feature display items should be server-owned. They may live in a JSON config or
table for BE-17A, but they must be returned by `/v1/plans`. FE must not keep a
separate plan-feature matrix.

Required feature item shape:

```json
{
  "label": "Ưu tiên xử lý câu hỏi",
  "included": true,
  "sort_order": 10
}
```

The response may expose `features` as strings for the current FE, but the
internal model should support `included` and `sort_order` so comparison tables
can be added without another data migration.

### 17.4 Account plan resolver

`GET /v1/account/plan` must:

- require the same authenticated session/JWT expectations as other account APIs;
- return Free for authenticated users with no subscription row;
- return the current active/trialing subscription if present;
- include entitlements resolved from backend state;
- never trust a plan code sent by FE;
- return `409 subscription_conflict` if multiple active subscriptions exist for
  the same user and alert/log for operator investigation.

### 17.5 Checkout boundary in BE-17A

If `POST /v1/billing/checkout` is implemented in BE-17A, it must only return:

```json
{
  "status": "not_available",
  "message": "Tính năng thanh toán sẽ được mở sau."
}
```

It must still validate auth, CSRF, target plan existence, supported interval,
and "already on plan" before returning `not_available`. This prevents FE from
building flows around invalid target plans.

## 18. Implementation checklist

Use this checklist during the implementation PR.

### 18.1 BE-17A checklist

- [x] Add commercial catalog service/module.
- [x] Add seed/config or migrations for `free` and `pro`.
- [x] Add deterministic VND display through server-owned catalog config with
  contract tests.
- [x] Add `GET /v1/plans`.
- [x] Add `GET /v1/account/plan`.
- [x] Add optional `POST /v1/billing/checkout` returning `not_available`.
- [x] Add account plan resolver fallback for users without subscription rows.
- [x] Add catalog version and cache metadata.
- [x] Add structured error codes for unsupported plan/currency/interval.
- [x] Add metrics counters for catalog/account-plan/checkout-not-available.
- [x] Add docs handoff for FE after API contract is verified.

Implementation notes:

- Catalog seed lives in `config/commercial/catalog.json`.
- Catalog validation and public/account response shaping live in
  `traffic_rag/commercial/catalog.py`.
- Current subscription lookup uses the SQLite `user_subscriptions` table.
- Existing users without an active/trialing subscription row resolve to Free.
- Checkout boundary validates auth, CSRF, target plan, billing interval, and
  already-current-plan state, then returns `not_available` until a payment
  provider is selected.

### 18.2 BE-17B checklist

- [x] Add entitlement resolver integration with question quota calculation.
- [x] Enforce `questions_per_day` in `/v1/ask` through backend quota scope
  `user:questions_daily`.
- [x] Add entitlement gate for history retention/load limits.
- [x] Add entitlement gate for export summary endpoint placeholder.
- [x] Add entitlement gate for law update tracking endpoint placeholder.
- [x] Add priority-aware admission queue and wire `priority_queue=true` to Pro
  requests.
- [x] Add tests proving direct `/v1/ask` calls cannot bypass question quota.
- [x] Add operator/debug endpoint or logs to explain entitlement decisions.

Implementation notes:

- Existing global/project/session RPM and daily quotas remain in force as
  infrastructure guardrails. Plan quota is an additional layer.
- Free users without a subscription row resolve to Free before quota
  calculation.
- Paid/trialing users resolve from `user_subscriptions`; multiple active rows
  reject with `409 subscription_conflict`.
- `priority_queue=true` maps to a lower numeric queue priority. Equal-priority
  requests preserve FIFO order.
- Conversation history list/message load is filtered by
  `conversations_history_days`.
- Export summary and law update tracking currently return `not_available` for
  entitled users, but reject non-entitled users before the placeholder response.
- Memory caps still need endpoint-specific enforcement when that product surface
  is finalized.

### 18.3 BE-17C checklist

- [x] Add promotion tables and migrations.
- [x] Add coupon normalization helper.
- [x] Add promotion eligibility resolver.
- [x] Add `POST /v1/promotions/validate`.
- [x] Add idempotent redemption model.
- [x] Add concurrency-safe max redemption enforcement.
- [x] Add invalid reason contract tests.
- [x] Add sanitized logging for invalid coupon attempts.

Implementation notes:

- Coupon matching is normalized server-side and case-insensitive.
- Validation recomputes target plan price from the commercial catalog; FE price
  fields are rejected by the endpoint contract.
- Invalid validation attempts write safe audit events with low-cardinality
  reason, target plan, and billing interval only. Raw coupon attempts are not
  logged.
- Redemption reservation/consumption is modeled in SQLite and protected by an
  immediate transaction plus unique idempotency key.
- Checkout still recomputes promotions later in BE-17D before provider/session
  creation.

### 18.4 BE-17D checklist

- [ ] Pick payment provider and hosted checkout mode.
- [x] Add checkout session persistence.
- [x] Add idempotency key handling.
- [x] Add provider webhook fail-closed skeleton.
- [ ] Add provider webhook verification after provider selection.
- [x] Add subscription mutation only after verified provider success.
- [x] Add billing event append-only writes.
- [x] Add tests for provider-disabled checkout, idempotent retry, stale promotion,
  and fail-closed webhook.
- [ ] Add tests for timeout, duplicate webhook, and failed payment once a provider
  adapter exists.

Implementation notes:

- Provider remains disabled, so checkout returns `not_available`.
- Checkout still persists a safe checkout intent and append-only
  `checkout_not_available` billing event.
- Checkout recomputes price and optional `promotion_id` at submit time; expired
  promotions fail before checkout intent creation.
- Duplicate checkout retries with the same idempotency key return the same
  checkout intent and do not append duplicate billing events.
- `idempotency_key` is optional, but duplicate requests with the same key return
  the same `checkout_id` and do not duplicate billing events.
- Checkout recomputes catalog price and promotion server-side; FE-submitted
  price fields are ignored.
- No subscription row is created or changed by checkout while provider/webhook
  verification is absent.

### 18.5 BE-17E checklist

- [x] Add admin role authorization for ops commercial mutations.
- [x] Add admin mutation endpoints:
  - `GET /ops/commercial/promotions`;
  - `PATCH /ops/commercial/promotions/{promotion_id}`;
  - `POST /ops/commercial/subscriptions/grant`;
  - `POST /ops/commercial/subscriptions/revoke`.
- [x] Add `commercial_audit_log` append-only audit rows for each admin
  mutation.
- [x] Require an audit reason for promotion and subscription mutations.
- [x] Store only `reason_hash`, actor hash, target user hash, and safe
  before/after snapshots; do not store raw admin notes, raw user IDs, coupon
  codes, or raw subscription IDs in audit JSON.
- [x] Add promotion pause/archive and manual grant/revoke tests.
- [ ] Price version scheduling tests are deferred until price-management API is
  introduced.
- [x] Add rollback/runbook notes: disable ops commercial mutation routes or
  revert to read-only catalog/promotions; do not drop commercial/billing audit
  tables.

### 18.6 BE-17E implementation notes

- Admin operations are hosted only on the ops zone and require the existing
  Cloudflare Access principal. Current accepted admin role is `owner`.
- Mutations are not exposed on `/v1`; browser-facing FE must not call these
  endpoints.
- Audit reason is required but persisted as `reason_hash` to avoid storing
  free-form PII in SQLite/logs.
- Manual grant uses `source=admin`, cancels any active/trialing subscription
  before inserting the new active row, and writes a billing event.
- Manual revoke cancels current active/trialing subscriptions and records an
  audited safe before/after snapshot.
- Promotion admin updates support status/cap/window changes. First-release UI
  should prefer pause/archive over deleting rows.

## 19. Migration and rollout plan

### 19.1 Safe rollout order

1. Add catalog service and tests without changing FE.
2. Add `/v1/plans` and `/v1/account/plan` behind normal API auth/session rules.
3. Deploy BE and verify endpoints in production-like VPS.
4. Add FE docs and update FE to consume API instead of hard-code.
5. Keep old FE fallback copy for one release only if needed.
6. Remove FE fallback after API adoption is verified.

### 19.2 Database migration requirements

If SQLite tables are used in BE-17A:

- migration must be idempotent;
- migration must not delete existing user/session/history data;
- seed inserts must use stable IDs or stable `code` upserts;
- uniqueness must enforce `plans.code`;
- current price uniqueness must be enforced by code or checked in service/tests;
- rollback should disable endpoints or fall back to config, not drop billing data.

If config-backed catalog is used in BE-17A:

- config validation must run at startup/readiness;
- invalid config must fail fast with clear operator logs;
- future DB migration must preserve public `plan.code` and price IDs if exposed.

### 19.3 Existing users

- Existing authenticated users resolve to Free if no subscription exists.
- Existing anonymous session behavior must not change.
- No paid plan should be granted by migration unless an explicit source of truth
  exists.
- If a manual grant is needed, use `source=admin` and require an audit reason.

## 20. Debugging and verification guide

This section is for the engineer implementing BE-17 and for production triage.

### 20.1 Local smoke commands

Use equivalent local host/port for the running API:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/v1/plans"
```

Expected:

- HTTP 200;
- `plans` contains `free` and `pro`;
- `pro.price.amount_minor` is `99000`;
- `pro.price.display` is `99.000đ`;
- `cache.version` is present.

Authenticated account plan requires the same session/JWT setup as current account
APIs. Expected for a user with no subscription row:

```json
{
  "current_plan_code": "free",
  "status": "active"
}
```

### 20.2 Debug symptoms and likely causes

| Symptom | Likely cause | Check |
| --- | --- | --- |
| `/v1/plans` returns 500 | missing current price or invalid catalog seed | startup logs, catalog validation test |
| Pro shows `99000` instead of `99.000đ` | FE ignored `price.display` or BE formatter failed | API JSON, FE plan card mapping |
| FE still shows hard-coded price | FE not wired to `/v1/plans` or stale cache | browser network tab, cache version |
| Auth user has no current plan | account resolver lacks Free fallback | `/v1/account/plan`, subscription lookup |
| Free user can ask more than plan limit | `/v1/ask` missing `user:questions_daily` layer or wrong catalog path | quota rows for scope `user:questions_daily`, catalog entitlements |
| Pro user still limited like Free | active subscription row missing/expired or conflict fallback not resolved | `user_subscriptions`, `/v1/account/plan` |
| Pro request does not jump queue | `priority_queue` false in catalog or queue admitted with default priority | catalog entitlement, `QueuedRequest.priority` |
| Hidden/deprecated plan visible | catalog filter missing status check | plan status seed, service filter test |
| Coupon validates but checkout differs | checkout recomputes fresh price/promo | compare validation and checkout logs |
| Promotion cap exceeded under load | no transactional/idempotent redemption guard | DB unique constraints, concurrency test |
| User upgraded without payment | subscription mutation before verified provider event | billing events, provider webhook logs |

### 20.3 Logs and observability

Add structured logs with low-cardinality fields:

- `request_id`;
- `user_id_hash` or internal safe user reference;
- `plan_code`;
- `billing_interval`;
- `currency`;
- `promotion_result_reason`;
- `checkout_status`;
- `catalog_version`.

Do not log:

- full JWT;
- raw provider payloads containing secrets;
- card/payment instrument data;
- full coupon attempts tied to PII;
- stack traces in API responses.

### 20.4 Readiness checks

Production readiness should fail or alert if:

- no active Free plan exists;
- no active Pro plan exists;
- active plan has no current price for `VND/month`;
- active plan has no entitlement record;
- two current prices resolve for the same `(plan, currency, interval)`;
- catalog version cannot be generated.

## 21. Expanded test matrix

### 21.1 Contract tests

- `/v1/plans` response matches documented JSON shape.
- `/v1/account/plan` response matches documented JSON shape.
- Unknown fields are not required by FE, but documented required fields are
  always present.
- Error envelope includes `error.code`, `error.message`, and `request_id`.

### 21.2 Catalog tests

- Active plans are returned sorted by `sort_order`.
- Hidden/deprecated plans are excluded from public catalog.
- Missing active price fails catalog validation.
- Multiple active current prices fail catalog validation.
- VND display formats `0`, `99000`, `1000000` deterministically.
- Catalog version changes when plan/price/feature config changes.

### 21.3 Account plan tests

- Anonymous user cannot call `/v1/account/plan`.
- Authenticated user with no subscription resolves to Free.
- User with active Pro subscription resolves to Pro.
- User with expired/cancelled Pro resolves according to documented fallback.
- Multiple active subscriptions returns `409 subscription_conflict`.
- Entitlements in response match resolved plan, not FE input.

### 21.3.1 Entitlement enforcement tests

- Free `questions_per_day=1` allows the first `/v1/ask` and rejects the second
  with `429`.
- Pro `questions_per_day=2` allows two `/v1/ask` calls and rejects the third.
- Plan quota rejection happens before queue admission and returns `Retry-After`.
- Pro `priority_queue=true` dequeues before Free when both are waiting.
- Equal-priority queue entries preserve FIFO order.
- Existing global/project/session quota layers still reject independently.

### 21.4 Promotion tests

- Coupon normalization is case-insensitive and trims whitespace.
- Expired/paused/draft promotion does not validate.
- Promotion cannot reduce price below zero.
- Amount discount requires matching currency.
- Promotion only applies to eligible plan and interval.
- Per-user redemption cap is enforced.
- Global redemption cap is enforced under concurrent requests.
- Validation result does not leak whether another user redeemed a code.

### 21.5 Checkout tests

- Checkout ignores FE-submitted price.
- Checkout rejects hidden/deprecated target plan.
- Checkout rejects already-current plan with `409 already_on_plan`.
- Checkout returns `not_available` when provider is disabled.
- Checkout writes a `checkout_not_available` billing event while provider is
  disabled.
- Duplicate checkout retries are idempotent.
- Subscription changes only after verified provider success/webhook.
- Provider webhook endpoint fails closed while provider is disabled.

### 21.6 Security tests

- Authenticated endpoints require auth and CSRF according to existing API policy.
- Admin mutations require admin role.
- Admin mutation without audit reason is rejected.
- API responses do not expose internal plan IDs unless intentionally documented.
- Logs and metrics avoid high-cardinality raw coupon/PII data.

## 22. Acceptance criteria

BE-17A is complete when:

- `/v1/plans` drives the full Free/Pro upgrade modal without FE hard-coded price,
  badge, description, or feature list.
- `/v1/account/plan` marks the current authenticated user's plan and
  entitlements.
- Existing users without subscription rows resolve safely to Free.
- Invalid catalog config fails tests/readiness instead of producing partial UI.
- All BE tests for catalog/account plan/error envelopes pass.
- FE handoff docs are updated with endpoint examples, required fields, cache
  behavior, and migration notes away from hard-coded pricing.

BE-17 overall is complete when:

- backend enforces entitlements at every paid feature boundary;
- promotions are validated and redeemed server-side with idempotency;
- checkout boundary never trusts FE price/discount;
- paid subscription state changes only from audited admin action or verified
  provider event;
- commercial config mutations are audited;
- FE no longer contains product pricing or entitlement truth.
