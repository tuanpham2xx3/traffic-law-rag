"""Commercial promotion validation helpers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from traffic_rag.commercial.catalog import (
    CommercialCatalog,
    CommercialCatalogError,
    SUPPORTED_BILLING_INTERVAL,
    SUPPORTED_CURRENCY,
)
from traffic_rag.storage.sqlite import SQLiteStore


INVALID_REASONS = {
    "not_found",
    "expired",
    "paused",
    "not_eligible",
    "already_redeemed",
    "plan_not_supported",
    "currency_not_supported",
}


@dataclass(frozen=True)
class PromotionValidationInput:
    user_id: str
    coupon_code: str
    target_plan_code: str
    billing_interval: str = SUPPORTED_BILLING_INTERVAL


def normalize_coupon_code(value: str) -> str:
    normalized = re.sub(r"[\s_-]+", "", str(value or "")).upper()
    if not normalized or len(normalized) > 64 or not re.fullmatch(r"[A-Z0-9]+", normalized):
        return ""
    return normalized


def validate_promotion(
    *,
    store: SQLiteStore,
    catalog: CommercialCatalog,
    request: PromotionValidationInput,
    now: float | None = None,
) -> dict[str, Any]:
    current = datetime.now(timezone.utc).timestamp() if now is None else float(now)
    code = normalize_coupon_code(request.coupon_code)
    if not code:
        return _invalid("not_found")

    try:
        catalog.assert_active_target_plan(
            plan_code=request.target_plan_code,
            billing_interval=request.billing_interval,
        )
    except CommercialCatalogError:
        return _invalid("plan_not_supported")

    promotion = store.get_promotion_by_code(code_normalized=code)
    if promotion is None:
        return _invalid("not_found")
    return validate_promotion_record(
        store=store,
        catalog=catalog,
        user_id=request.user_id,
        promotion=promotion,
        target_plan_code=request.target_plan_code,
        billing_interval=request.billing_interval,
        now=current,
    )


def validate_promotion_id(
    *,
    store: SQLiteStore,
    catalog: CommercialCatalog,
    user_id: str,
    promotion_id: str,
    target_plan_code: str,
    billing_interval: str = SUPPORTED_BILLING_INTERVAL,
    now: float | None = None,
) -> dict[str, Any]:
    promotion = store.get_promotion_by_id(promotion_id=promotion_id)
    if promotion is None:
        return _invalid("not_found")
    current = datetime.now(timezone.utc).timestamp() if now is None else float(now)
    return validate_promotion_record(
        store=store,
        catalog=catalog,
        user_id=user_id,
        promotion=promotion,
        target_plan_code=target_plan_code,
        billing_interval=billing_interval,
        now=current,
    )


def validate_promotion_record(
    *,
    store: SQLiteStore,
    catalog: CommercialCatalog,
    user_id: str,
    promotion: dict[str, Any],
    target_plan_code: str,
    billing_interval: str = SUPPORTED_BILLING_INTERVAL,
    now: float | None = None,
) -> dict[str, Any]:
    current = datetime.now(timezone.utc).timestamp() if now is None else float(now)
    status = str(promotion.get("status") or "")
    if status in {"paused", "draft", "archived"}:
        return _invalid("paused")
    if status == "expired" or float(promotion["starts_at"]) > current or float(promotion["ends_at"]) <= current:
        return _invalid("expired")

    currency = promotion.get("currency")
    if currency is not None and str(currency).upper() != SUPPORTED_CURRENCY:
        return _invalid("currency_not_supported")
    if target_plan_code not in set(str(item) for item in promotion.get("eligible_plan_codes") or []):
        return _invalid("not_eligible")
    intervals = set(str(item) for item in promotion.get("eligible_billing_intervals") or [SUPPORTED_BILLING_INTERVAL])
    if billing_interval not in intervals:
        return _invalid("not_eligible")

    counts = store.promotion_redemption_counts(
        promotion_id=str(promotion["promotion_id"]),
        user_id=user_id,
        target_plan_code=target_plan_code,
        billing_interval=billing_interval,
    )
    max_per_user = max(1, int(promotion.get("max_redemptions_per_user") or 1))
    if counts["user"] >= max_per_user:
        return _invalid("already_redeemed")
    max_redemptions = promotion.get("max_redemptions")
    if max_redemptions is not None and counts["global"] >= int(max_redemptions):
        return _invalid("not_eligible")

    try:
        price = catalog.current_public_price(
            plan_code=target_plan_code,
            billing_interval=billing_interval,
        )
    except CommercialCatalogError:
        return _invalid("plan_not_supported")
    if not isinstance(price, dict) or str(price.get("currency") or "").upper() != SUPPORTED_CURRENCY:
        return _invalid("currency_not_supported")
    price_before = int(price.get("amount_minor") or 0)
    discount_amount = _discount_amount(price_before, promotion)
    price_after = max(0, price_before - discount_amount)

    return {
        "valid": True,
        "promotion_id": promotion["promotion_id"],
        "display_label": promotion.get("display_label"),
        "price_before": {
            "amount_minor": price_before,
            "display": _format_vnd(price_before),
        },
        "discount": {
            "amount_minor": discount_amount,
            "display": _format_vnd(discount_amount),
        },
        "price_after": {
            "amount_minor": price_after,
            "display": _format_vnd(price_after),
        },
        "expires_at": _iso_from_timestamp(float(promotion["ends_at"])),
    }


def _discount_amount(price_before: int, promotion: dict[str, Any]) -> int:
    value = promotion.get("value") or {}
    promotion_type = str(promotion.get("promotion_type") or "")
    if promotion_type == "percentage_off":
        percent = int(value.get("percent_off") or value.get("percentage") or 0)
        return min(price_before, max(0, price_before * percent // 100))
    if promotion_type == "amount_off":
        return min(price_before, max(0, int(value.get("amount_minor") or 0)))
    if promotion_type == "intro_price":
        intro_amount = max(0, int(value.get("amount_minor") or price_before))
        return min(price_before, max(0, price_before - intro_amount))
    if promotion_type == "trial_days":
        return price_before
    if promotion_type == "coupon_code":
        if "percent_off" in value or "percentage" in value:
            percent = int(value.get("percent_off") or value.get("percentage") or 0)
            return min(price_before, max(0, price_before * percent // 100))
        return min(price_before, max(0, int(value.get("amount_minor") or 0)))
    return 0


def _invalid(reason: str) -> dict[str, Any]:
    safe_reason = reason if reason in INVALID_REASONS else "not_eligible"
    return {"valid": False, "reason": safe_reason}


def _format_vnd(amount_minor: int) -> str:
    return f"{max(0, int(amount_minor)):,}".replace(",", ".") + "\u0111"


def _iso_from_timestamp(value: float) -> str:
    return datetime.fromtimestamp(value, timezone.utc).isoformat().replace("+00:00", "Z")
