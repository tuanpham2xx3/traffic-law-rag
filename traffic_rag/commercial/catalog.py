"""Server-owned commercial plan catalog."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PLAN_STATUSES = {"active", "hidden", "deprecated"}
PRICE_STATUSES = {"active", "scheduled", "expired", "archived"}
BILLING_INTERVALS = {"month", "year", "one_time"}
SUPPORTED_CURRENCY = "VND"
SUPPORTED_BILLING_INTERVAL = "month"
REQUIRED_ENTITLEMENTS: dict[str, type] = {
    "questions_per_day": int,
    "conversations_history_days": int,
    "priority_queue": bool,
    "export_summary": bool,
    "law_update_tracking": bool,
    "max_context_memories": int,
}


class CommercialCatalogError(ValueError):
    """Raised when commercial catalog configuration is invalid."""


@dataclass(frozen=True)
class CommercialCatalog:
    currency: str
    plans: tuple[dict[str, Any], ...]
    version: str
    max_age_seconds: int = 300

    def public_catalog(self, *, now: datetime | None = None) -> dict[str, Any]:
        current = _utc_now() if now is None else _as_utc(now)
        plans: list[dict[str, Any]] = []
        for plan in sorted(self.plans, key=lambda item: int(item["sort_order"])):
            if plan["status"] != "active":
                continue
            price = _current_price(plan, currency=self.currency, billing_interval=SUPPORTED_BILLING_INTERVAL, now=current)
            if price is None:
                raise CommercialCatalogError(f"active plan has no current price: {plan['code']}")
            plans.append(_public_plan(plan, price))
        return {
            "currency": self.currency,
            "plans": plans,
            "cache": {
                "version": self.version,
                "max_age_seconds": self.max_age_seconds,
            },
        }

    def account_plan(
        self,
        *,
        plan_code: str = "free",
        status: str = "active",
        current_period_end: float | str | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current = _utc_now() if now is None else _as_utc(now)
        plan = self.plan(plan_code)
        if plan is None or plan["status"] not in {"active", "deprecated"}:
            plan = self.plan("free")
            status = "active"
            current_period_end = None
        if plan is None:
            raise CommercialCatalogError("free plan missing")
        price = _current_price(plan, currency=self.currency, billing_interval=SUPPORTED_BILLING_INTERVAL, now=current)
        return {
            "current_plan_code": plan["code"],
            "status": status,
            "current_period_end": current_period_end,
            "entitlements": dict(plan["entitlements"]),
            "eligible_promotions": [],
            "catalog_version": self.version,
            "price": _public_price(price) if price else None,
        }

    def plan(self, code: str) -> dict[str, Any] | None:
        for plan in self.plans:
            if plan["code"] == code:
                return plan
        return None

    def entitlements_for_plan(self, plan_code: str = "free") -> dict[str, Any]:
        plan = self.plan(plan_code)
        if plan is None or plan["status"] not in {"active", "deprecated"}:
            plan = self.plan("free")
        if plan is None:
            raise CommercialCatalogError("free plan missing")
        return dict(plan["entitlements"])

    def assert_active_target_plan(self, *, plan_code: str, billing_interval: str = SUPPORTED_BILLING_INTERVAL) -> None:
        if billing_interval != SUPPORTED_BILLING_INTERVAL:
            raise CommercialCatalogError("unsupported_billing_interval")
        plan = self.plan(plan_code)
        if plan is None or plan["status"] != "active":
            raise CommercialCatalogError("plan_not_supported")
        price = _current_price(
            plan,
            currency=self.currency,
            billing_interval=billing_interval,
            now=_utc_now(),
        )
        if price is None:
            raise CommercialCatalogError("current_price_unavailable")

    def current_public_price(
        self,
        *,
        plan_code: str,
        billing_interval: str = SUPPORTED_BILLING_INTERVAL,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        current = _utc_now() if now is None else _as_utc(now)
        self.assert_active_target_plan(plan_code=plan_code, billing_interval=billing_interval)
        plan = self.plan(plan_code)
        if plan is None:
            raise CommercialCatalogError("plan_not_supported")
        price = _current_price(plan, currency=self.currency, billing_interval=billing_interval, now=current)
        if price is None:
            raise CommercialCatalogError("current_price_unavailable")
        return _public_price(price)

    @staticmethod
    def checkout_unavailable_payload() -> dict[str, str]:
        return {
            "status": "not_available",
            "message": "T\u00ednh n\u0103ng thanh to\u00e1n s\u1ebd \u0111\u01b0\u1ee3c m\u1edf sau.",
        }


def load_commercial_catalog(path: Path | str) -> CommercialCatalog:
    catalog_path = Path(path)
    try:
        raw = catalog_path.read_text(encoding="utf-8")
        payload = json.loads(raw)
    except OSError as exc:
        raise CommercialCatalogError(f"commercial catalog unavailable: {catalog_path}") from exc
    except json.JSONDecodeError as exc:
        raise CommercialCatalogError("commercial catalog is invalid JSON") from exc

    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    version = f"plans-{hashlib.sha256(canonical.encode('utf-8')).hexdigest()[:16]}"
    return _validate_catalog(payload, version=version)


def _validate_catalog(payload: Any, *, version: str) -> CommercialCatalog:
    if not isinstance(payload, dict):
        raise CommercialCatalogError("commercial catalog must be an object")
    currency = str(payload.get("currency") or "").upper()
    if currency != SUPPORTED_CURRENCY:
        raise CommercialCatalogError("commercial catalog currency must be VND")
    raw_plans = payload.get("plans")
    if not isinstance(raw_plans, list) or not raw_plans:
        raise CommercialCatalogError("commercial catalog requires plans")

    plans: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for raw_plan in raw_plans:
        plan = _validate_plan(raw_plan)
        code = str(plan["code"])
        if code in seen_codes:
            raise CommercialCatalogError(f"duplicate plan code: {code}")
        seen_codes.add(code)
        plans.append(plan)

    if "free" not in seen_codes:
        raise CommercialCatalogError("free plan missing")
    if "pro" not in seen_codes:
        raise CommercialCatalogError("pro plan missing")

    current = _utc_now()
    for plan in plans:
        if plan["status"] != "active":
            continue
        if _current_price(plan, currency=currency, billing_interval=SUPPORTED_BILLING_INTERVAL, now=current) is None:
            raise CommercialCatalogError(f"active plan has no current VND monthly price: {plan['code']}")

    return CommercialCatalog(currency=currency, plans=tuple(plans), version=version)


def _validate_plan(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CommercialCatalogError("plan must be an object")
    plan = {
        "code": _non_empty_str(raw, "code"),
        "display_name": _non_empty_str(raw, "display_name"),
        "description": _non_empty_str(raw, "description"),
        "badge_label": raw.get("badge_label"),
        "sort_order": _non_negative_int(raw, "sort_order"),
        "status": _enum(raw, "status", PLAN_STATUSES),
        "feature_title": _non_empty_str(raw, "feature_title"),
        "features": _string_list(raw, "features"),
        "prices": tuple(_validate_price(item) for item in _list(raw, "prices")),
        "entitlements": _validate_entitlements(raw.get("entitlements")),
    }
    if plan["badge_label"] is not None and not isinstance(plan["badge_label"], str):
        raise CommercialCatalogError(f"invalid badge_label for plan {plan['code']}")
    if not plan["prices"]:
        raise CommercialCatalogError(f"plan has no prices: {plan['code']}")
    _assert_no_duplicate_current_prices(plan)
    return plan


def _validate_price(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CommercialCatalogError("price must be an object")
    currency = _non_empty_str(raw, "currency").upper()
    if currency != "VND":
        raise CommercialCatalogError("price currency must be VND")
    amount = _non_negative_int(raw, "amount_minor")
    price = {
        "currency": currency,
        "amount_minor": amount,
        "billing_interval": _enum(raw, "billing_interval", BILLING_INTERVALS),
        "tax_included": _bool(raw, "tax_included"),
        "display": _non_empty_str(raw, "display"),
        "display_suffix": raw.get("display_suffix"),
        "effective_from": _parse_time(_non_empty_str(raw, "effective_from"), "effective_from"),
        "effective_until": None,
        "status": _enum(raw, "status", PRICE_STATUSES),
    }
    if raw.get("effective_until") is not None:
        price["effective_until"] = _parse_time(_non_empty_str(raw, "effective_until"), "effective_until")
        if price["effective_until"] <= price["effective_from"]:
            raise CommercialCatalogError("price effective_until must be after effective_from")
    if price["display_suffix"] is not None and not isinstance(price["display_suffix"], str):
        raise CommercialCatalogError("price display_suffix must be a string")
    return price


def _validate_entitlements(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CommercialCatalogError("entitlements must be an object")
    if set(raw) != set(REQUIRED_ENTITLEMENTS):
        missing = sorted(set(REQUIRED_ENTITLEMENTS) - set(raw))
        extra = sorted(set(raw) - set(REQUIRED_ENTITLEMENTS))
        raise CommercialCatalogError(f"invalid entitlement keys missing={missing} extra={extra}")
    result: dict[str, Any] = {}
    for key, expected_type in REQUIRED_ENTITLEMENTS.items():
        value = raw[key]
        if expected_type is bool:
            if not isinstance(value, bool):
                raise CommercialCatalogError(f"entitlement must be bool: {key}")
        elif not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise CommercialCatalogError(f"entitlement must be non-negative integer: {key}")
        result[key] = value
    return result


def _current_price(
    plan: dict[str, Any],
    *,
    currency: str,
    billing_interval: str,
    now: datetime,
) -> dict[str, Any] | None:
    candidates = []
    for price in plan["prices"]:
        if price["status"] != "active":
            continue
        if price["currency"] != currency or price["billing_interval"] != billing_interval:
            continue
        if price["effective_from"] > now:
            continue
        effective_until = price.get("effective_until")
        if effective_until is not None and effective_until <= now:
            continue
        candidates.append(price)
    if len(candidates) > 1:
        raise CommercialCatalogError(f"multiple current prices for plan: {plan['code']}")
    return candidates[0] if candidates else None


def _assert_no_duplicate_current_prices(plan: dict[str, Any]) -> None:
    active_prices = [price for price in plan["prices"] if price["status"] == "active"]
    for index, left in enumerate(active_prices):
        for right in active_prices[index + 1 :]:
            same_key = (
                left["currency"] == right["currency"]
                and left["billing_interval"] == right["billing_interval"]
            )
            if not same_key:
                continue
            left_until = left.get("effective_until")
            right_until = right.get("effective_until")
            overlaps = left["effective_from"] < (right_until or datetime.max.replace(tzinfo=timezone.utc)) and right[
                "effective_from"
            ] < (left_until or datetime.max.replace(tzinfo=timezone.utc))
            if overlaps:
                raise CommercialCatalogError(f"overlapping active prices for plan: {plan['code']}")


def _public_plan(plan: dict[str, Any], price: dict[str, Any]) -> dict[str, Any]:
    feature_items = [
        {
            "label": label,
            "included": True,
            "sort_order": (index + 1) * 10,
        }
        for index, label in enumerate(plan["features"])
    ]
    return {
        "code": plan["code"],
        "display_name": plan["display_name"],
        "description": plan["description"],
        "badge_label": plan["badge_label"],
        "sort_order": plan["sort_order"],
        "price": _public_price(price),
        "feature_title": plan["feature_title"],
        "features": list(plan["features"]),
        "feature_items": feature_items,
    }


def _public_price(price: dict[str, Any]) -> dict[str, Any]:
    return {
        "amount_minor": price["amount_minor"],
        "currency": price["currency"],
        "billing_interval": price["billing_interval"],
        "display": price["display"],
        "display_suffix": price["display_suffix"],
        "tax_included": price["tax_included"],
    }


def _parse_time(value: str, field: str) -> datetime:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError as exc:
        raise CommercialCatalogError(f"invalid timestamp: {field}") from exc


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _non_empty_str(raw: dict[str, Any], field: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value.strip():
        raise CommercialCatalogError(f"missing string field: {field}")
    return value.strip()


def _non_negative_int(raw: dict[str, Any], field: str) -> int:
    value = raw.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise CommercialCatalogError(f"missing non-negative integer field: {field}")
    return value


def _bool(raw: dict[str, Any], field: str) -> bool:
    value = raw.get(field)
    if not isinstance(value, bool):
        raise CommercialCatalogError(f"missing boolean field: {field}")
    return value


def _enum(raw: dict[str, Any], field: str, allowed: set[str]) -> str:
    value = _non_empty_str(raw, field)
    if value not in allowed:
        raise CommercialCatalogError(f"unsupported {field}: {value}")
    return value


def _list(raw: dict[str, Any], field: str) -> list[Any]:
    value = raw.get(field)
    if not isinstance(value, list):
        raise CommercialCatalogError(f"missing list field: {field}")
    return value


def _string_list(raw: dict[str, Any], field: str) -> tuple[str, ...]:
    values = _list(raw, field)
    if not values or any(not isinstance(item, str) or not item.strip() for item in values):
        raise CommercialCatalogError(f"invalid string list field: {field}")
    return tuple(item.strip() for item in values)
