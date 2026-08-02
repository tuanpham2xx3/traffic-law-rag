"""Small, fail-closed Supabase PostgREST client used by repositories.

The service-role credential is intentionally accepted only by backend code.
Callers must still send an owner predicate for every product-data operation.
"""

from __future__ import annotations

from typing import Any, Mapping
from urllib.parse import quote

import httpx


class SupabaseError(RuntimeError):
    """A product-data operation could not be completed safely."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        error_detail: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.error_detail = error_detail


class SupabaseRestClient:
    def __init__(
        self,
        *,
        url: str,
        service_role_key: str,
        timeout_seconds: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not url.startswith("https://") or not service_role_key:
            raise ValueError("valid Supabase URL and service credential are required")
        self.base_url = f"{url.rstrip('/')}/rest/v1"
        self._key = service_role_key
        self._timeout = timeout_seconds
        self._transport = transport

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        json: Any = None,
        prefer: str | None = None,
    ) -> Any:
        headers = {
            "apikey": self._key,
            "authorization": f"Bearer {self._key}",
            "accept": "application/json",
        }
        if prefer:
            headers["prefer"] = prefer
        try:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=self._timeout,
                follow_redirects=False,
            ) as client:
                response = await client.request(
                    method,
                    f"{self.base_url}/{path.lstrip('/')}",
                    params=params,
                    json=json,
                    headers=headers,
                )
            if response.status_code >= 400:
                error_code = None
                error_detail = None
                try:
                    payload = response.json()
                    if isinstance(payload, dict):
                        candidate = str(payload.get("code") or "")
                        if candidate.replace("_", "").isalnum() and len(candidate) <= 32:
                            error_code = candidate
                        message = str(payload.get("message") or "")
                        details = str(payload.get("details") or "")
                        safe_detail = " ".join(part for part in (message, details) if part)
                        if safe_detail:
                            error_detail = safe_detail[:240]
                except ValueError:
                    pass
                raise SupabaseError(
                    f"Supabase operation failed ({response.status_code})",
                    status_code=response.status_code,
                    error_code=error_code,
                    error_detail=error_detail,
                )
            if response.status_code == 204 or not response.content:
                return None
            return response.json()
        except SupabaseError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            raise SupabaseError("Supabase operation unavailable") from exc

    async def rpc(self, function: str, payload: Mapping[str, Any]) -> Any:
        if not function.replace("_", "").isalnum():
            raise ValueError("invalid RPC function")
        return await self.request(
            "POST",
            f"rpc/{function}",
            json=dict(payload),
            prefer="return=representation",
        )

    @staticmethod
    def eq(value: str) -> str:
        return f"eq.{quote(value, safe='')}"
