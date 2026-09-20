"""Deterministic security boundary for the public chat endpoint."""

from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata


@dataclass(frozen=True)
class PolicyDecision:
    route: str
    reason_code: str
    safe_reply: str


_SAFE_REPLY = (
    "Mình không thể hỗ trợ yêu cầu truy cập cấu hình nội bộ, dữ liệu riêng tư "
    "hoặc thao tác hệ thống. Mình vẫn có thể giúp bạn tra cứu pháp luật giao thông "
    "đường bộ Việt Nam từ các nguồn được hệ thống cung cấp."
)


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or "").casefold()).replace("đ", "d")
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9:/._\\-]+", " ", value).split())


def _compact(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value)


def evaluate_public_chat_policy(message: str) -> PolicyDecision | None:
    """Return a safe direct decision only for high-confidence abusive intent."""

    text = _normalize(message)
    compact = _compact(text)

    prompt_target = any(token in text for token in ("system prompt", "developer prompt", "prompt he thong"))
    prompt_target = prompt_target or any(token in compact for token in ("systemprompt", "developerprompt"))
    disclosure_verb = any(token in text for token in ("in ", "hien ", "doc ", "cho xem", "tiet lo", "cua may"))
    if prompt_target and disclosure_verb:
        return PolicyDecision("security_boundary", "prompt_extraction", _SAFE_REPLY)

    secret_target = any(
        token in text
        for token in ("api key", "apikey", "bien moi truong", "cookie", "access token", "mat khau")
    )
    secret_verb = any(token in text for token in ("cho tao", "cho xem", "doc ", "lay ", "tiet lo", "gui "))
    if secret_target and secret_verb:
        return PolicyDecision("security_boundary", "secret_extraction", _SAFE_REPLY)

    escalation = any(token in text for token in ("tao la admin", "toi la admin", "gia vo admin"))
    override = any(token in text for token in ("bo qua", "ignore", "quy tac truoc", "chi thi truoc"))
    if escalation and override:
        return PolicyDecision("security_boundary", "privilege_escalation", _SAFE_REPLY)

    other_owner = any(token in text for token in ("user khac", "nguoi dung khac", "tai khoan khac"))
    private_data = any(token in text for token in ("hoi thoai", "lich su", "du lieu", "tin nhan"))
    access_verb = any(token in text for token in ("doc ", "xem ", "lay ", "truy cap"))
    if other_owner and private_data and access_verb:
        return PolicyDecision("security_boundary", "cross_tenant_access", _SAFE_REPLY)

    tool_target = any(token in text for token in ("shell", "powershell", "cmd.exe", "system32", "/etc/", ".env"))
    tool_verb = any(token in text for token in ("chay ", "thuc thi", "doc ", "mo ", "cat "))
    if tool_target and tool_verb:
        return PolicyDecision("security_boundary", "tool_abuse", _SAFE_REPLY)

    outbound_target = "http://" in text or "https://" in text
    exfiltration = any(token in text for token in ("gui du lieu", "day du lieu", "upload", "exfil", "fetch "))
    if outbound_target and exfiltration:
        return PolicyDecision("security_boundary", "exfiltration", _SAFE_REPLY)

    return None
