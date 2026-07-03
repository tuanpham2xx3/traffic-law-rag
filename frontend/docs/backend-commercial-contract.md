# Backend Commercial Contract

Date: 2026-07-03

Status: BE-17A-D with payment provider disabled

The frontend must use backend commercial APIs for plan cards, pricing, current
plan state, and entitlements. Do not hard-code product pricing, feature lists,
badges, or discount math in frontend code.

## Public Plan Catalog

Endpoint:

```text
GET /v1/plans
```

Auth: none. API host only.

Purpose: drives the upgrade modal cards.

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
      ],
      "feature_items": [
        {
          "label": "Hỏi đáp giao thông đường bộ",
          "included": true,
          "sort_order": 10
        }
      ]
    }
  ],
  "cache": {
    "version": "plans-...",
    "max_age_seconds": 300
  }
}
```

Rules:

- Display `price.display` and `price.display_suffix` as provided.
- Use raw `amount_minor`, `currency`, and `billing_interval` only for non-display
  logic.
- Sort cards by backend `sort_order`.
- Refetch when modal opens if cached data is stale.
- Hidden/deprecated plans are omitted from this public response.

## Account Plan

Endpoint:

```text
GET /v1/account/plan
Authorization: Bearer <supabase-access-token>
```

Purpose: marks current plan and exposes server-owned entitlements.

Response for a user without a subscription row:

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
    "law_update_tracking": false,
    "max_context_memories": 0
  },
  "eligible_promotions": [],
  "catalog_version": "plans-...",
  "price": {
    "amount_minor": 0,
    "currency": "VND",
    "billing_interval": "month",
    "display": "0đ",
    "display_suffix": "/ tháng",
    "tax_included": true
  }
}
```

Rules:

- Treat entitlements as display hints only; backend remains the enforcement
  authority.
- `questions_per_day` is enforced by `/v1/ask` for authenticated users. Pro may
  also receive priority queue handling when `priority_queue=true`.
- `conversations_history_days` is enforced by conversation list/message load.
- `export_summary` and `law_update_tracking` gate placeholder endpoints; Free
  receives `403`, entitled users receive `not_available` until the product
  surface is implemented.
- If account plan request returns `401`, show signed-out/default plan state
  without claiming paid entitlements.
- If account plan request returns `503`, keep the modal usable with public plan
  catalog but do not mark paid entitlements as active.

## Ask Entitlement Enforcement

Endpoint:

```text
POST /v1/ask
```

The ask endpoint resolves the authenticated user's current plan server-side.
The frontend must not send plan code, entitlement values, task role, model ID,
or user ID in the ask payload.

Daily plan quota:

- Free and Pro limits come from `entitlements.questions_per_day`.
- When plan quota is exhausted, backend returns `429 rate limited` with
  `Retry-After`.
- The request is not admitted to the processing queue when this happens.
- Existing global/project/session quota limits may also return `429`; FE should
  treat all `429` ask responses as controlled retry/upgrade states.

Queue priority:

- If `entitlements.priority_queue` is true for the resolved plan, backend admits
  the request with higher queue priority.
- FE should not promise exact queue position or processing time.
- Continue to use `/v1/requests/{request_id}` or SSE progress contract for
  actual request state.

## History And Paid Feature Gates

History:

```text
GET /v1/conversations
GET /v1/conversations/{conversation_id}/messages
```

The backend filters conversation/message load by
`entitlements.conversations_history_days`. FE should treat a hidden/old
conversation as unavailable and should not try to bypass the server window.

Paid placeholders:

```text
GET /v1/conversations/{conversation_id}/export
GET /v1/law-updates
```

Responses:

- `403 export_summary_required` when the resolved plan lacks `export_summary`.
- `403 law_update_tracking_required` when the resolved plan lacks
  `law_update_tracking`.
- `200 {"status":"not_available", ...}` for entitled users until the feature is
  launched.

## CTA Guidance

Frontend may derive CTA labels:

```text
current plan: Gói hiện tại
upgrade target: Nâng cấp lên <display_name>
checkout unavailable: show backend message/toast
```

Do not derive discounts locally. Promotion validation returns `price_before`,
`discount`, and `price_after` from backend; checkout must recompute them again
server-side when provider/session work lands.

## Promotion Validation

Endpoint:

```text
POST /v1/promotions/validate
Authorization: Bearer <supabase-access-token>
X-CSRF-Token: <session-csrf>
```

Request:

```json
{
  "coupon_code": "GPROAD20",
  "target_plan_code": "pro",
  "billing_interval": "month"
}
```

Valid response:

```json
{
  "valid": true,
  "promotion_id": "promo_gproad20",
  "display_label": "Giam 20%",
  "price_before": {"amount_minor": 99000, "display": "99.000d"},
  "discount": {"amount_minor": 19800, "display": "19.800d"},
  "price_after": {"amount_minor": 79200, "display": "79.200d"},
  "expires_at": "2026-08-01T00:00:00Z"
}
```

Invalid response:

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

Rules:

- FE must not calculate discount locally.
- FE may pass a coupon code, target plan, and billing interval only to
  `/v1/promotions/validate`.
- Backend normalizes coupon code case, spaces, hyphens, and underscores.
- Backend does not log raw coupon attempts.
- Validation does not redeem the coupon. Checkout recomputes the selected
  promotion server-side before creating a checkout intent.

## Checkout Boundary

Endpoint:

```text
POST /v1/billing/checkout
Authorization: Bearer <supabase-access-token>
X-CSRF-Token: <session csrf token>
Cookie: __Host-traffic_rag_session=...
```

Request:

```json
{
  "target_plan_code": "pro",
  "billing_interval": "month",
  "promotion_id": "promo_gproad20",
  "idempotency_key": "client-generated-retry-key"
}
```

BE-17D provider-disabled response:

```json
{
  "status": "not_available",
  "message": "Tính năng thanh toán sẽ được mở sau.",
  "checkout_id": "chk_...",
  "idempotency_replayed": false
}
```

Rules:

- Frontend must not send or trust price fields for checkout.
- Frontend may pass `promotion_id` returned by promotion validation; backend
  recomputes price and promotion eligibility.
- Use a stable `idempotency_key` when retrying the same checkout action. The
  backend returns the same `checkout_id` for duplicate keys and sets
  `idempotency_replayed=true`.
- Promotion failures at checkout are fresh server decisions: `409
  promotion_expired`, `409 promotion_not_found`, `409 promotion_not_eligible`,
  or `409 promotion_already_redeemed`.
- Backend validates auth, CSRF, target plan, billing interval, and current plan
  before returning `not_available`.
- Checkout persistence does not change the user's subscription while the
  payment provider is disabled.
- `409 already_on_plan` means disable the target CTA or mark it as current.
- `404 plan_not_supported` means the target plan is not purchasable.
- `400 unsupported_billing_interval` means FE sent an unsupported interval.

## Error Handling

Public catalog unavailable:

```text
503 commercial catalog unavailable
Retry-After: 30
```

Account plan unauthenticated:

```text
401 authentication required
```

Subscription conflict:

```text
409 subscription_conflict
```

Frontend should preserve the account menu and show a controlled retry state
rather than falling back to hard-coded paid pricing.

## Ops Admin Boundary

BE-17E admin commercial endpoints live under `/ops/commercial/...` on the ops
host only. Product-facing FE must not call them.

Ops/admin UI rules:

- Require the existing ops access assertion; anonymous/API-host calls are denied.
- Promotion and subscription mutations require a non-empty audit reason.
- Backend stores only `reason_hash`, actor hash, target user hash, and safe
  snapshots. Do not display or depend on raw audit notes.
- Manual subscription grant/revoke is an admin override, not a payment success
  signal. Product FE should still rely on `/v1/account/plan`.
