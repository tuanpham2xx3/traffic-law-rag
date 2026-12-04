# Commercial Upgrade Integration

This document records the frontend contract for the BE-17 commercial plan,
promotion, and checkout APIs.

## Data Sources

- `GET /v1/plans` drives upgrade modal cards.
- `GET /v1/account/plan` marks the current plan in the account menu and modal.
- `POST /v1/promotions/validate` validates an optional coupon code before
  checkout.
- `POST /v1/billing/checkout` creates a checkout intent.

The frontend must display `price.display` and `price.display_suffix` exactly as
returned by the backend. It must not calculate discounts or submit price fields
to checkout.

## UI Behavior

- The app loads plan catalog once on startup.
- The upgrade modal refetches plan catalog when opened if cached data is older
  than five minutes.
- Authenticated users load `/v1/account/plan`; unauthenticated users do not.
- The account menu defaults to `Free` until the account plan response is loaded.
- The modal disables checkout while the security session is not ready.
- If a coupon is entered, the modal validates it against the selected target
  plan and billing interval before creating checkout.
- Checkout requests include only `target_plan_code`, `billing_interval`,
  optional `promotion_id`, and a client-generated `idempotency_key`.

## Tests

Frontend contract tests cover:

- public plan catalog request without auth headers;
- account plan request with bearer credentials;
- promotion validation payload without client-side price fields;
- checkout payload without client-side price fields;
- existing route and chat behavior after commercial state loads on startup.
