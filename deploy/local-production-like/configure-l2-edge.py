"""Configure local L2 Cloudflare Tunnel rehearsal files.

This updates only the local runtime tree, not production Daytona templates.
"""

from __future__ import annotations

import os
import re
from pathlib import Path


ROOT = Path(os.environ.get("TRAFFIC_RAG_LOCAL_ROOT", "/home/tuan/traffic-rag-local"))
TUNNEL_ID = os.environ.get("TRAFFIC_RAG_LOCAL_TUNNEL_ID", "a2218549-637a-4928-8109-4a532126272f")
PUBLIC_HOST = os.environ.get("TRAFFIC_RAG_LOCAL_PUBLIC_HOST", "local-hoidapgiaothong.iceteadev.site")
API_HOST = os.environ.get("TRAFFIC_RAG_LOCAL_API_HOST", "local-apihoidapgiaothong.iceteadev.site")
OPS_HOST = os.environ.get("TRAFFIC_RAG_LOCAL_OPS_HOST", "local-opshoidapgiaothong.iceteadev.site")
CLOUDFLARED = Path(os.environ.get("TRAFFIC_RAG_LOCAL_CLOUDFLARED", "/home/tuan/.local/bin/cloudflared"))
FRONTEND_ORIGIN = os.environ.get("TRAFFIC_RAG_LOCAL_FRONTEND_ORIGIN", "http://127.0.0.1:5173")
BACKEND_ORIGIN = os.environ.get("TRAFFIC_RAG_LOCAL_BACKEND_ORIGIN", "http://127.0.0.1:8000")


def replace_env_value(text: str, key: str, value: str) -> str:
    return re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.MULTILINE)


def main() -> int:
    env_file = ROOT / "secrets" / "production.env"
    supervisor_file = ROOT / "supervisor" / "supervisord.conf"
    tunnel_credentials = ROOT / "secrets" / "cloudflared-traffic-rag-local.json"
    tunnel_config = ROOT / "supervisor" / "cloudflared-config.yml"

    if not CLOUDFLARED.exists():
        raise SystemExit(f"missing cloudflared binary: {CLOUDFLARED}")
    if not tunnel_credentials.exists():
        raise SystemExit(f"missing tunnel credentials: {tunnel_credentials}")

    env_text = env_file.read_text()
    for key, value in {
        "TRAFFIC_RAG_PUBLIC_HOST": PUBLIC_HOST,
        "TRAFFIC_RAG_API_HOST": API_HOST,
        "TRAFFIC_RAG_OPS_HOST": OPS_HOST,
        "TRAFFIC_RAG_ALLOWED_ORIGIN": f"https://{PUBLIC_HOST}",
    }.items():
        env_text = replace_env_value(env_text, key, value)
    env_file.write_text(env_text)
    env_file.chmod(0o600)

    tunnel_config.write_text(
        "\n".join(
            [
                f"tunnel: {TUNNEL_ID}",
                f"credentials-file: {tunnel_credentials}",
                "protocol: http2",
                "",
                "ingress:",
                f"  - hostname: {PUBLIC_HOST}",
                f"    service: {FRONTEND_ORIGIN}",
                f"  - hostname: {API_HOST}",
                f"    service: {BACKEND_ORIGIN}",
                f"  - hostname: {OPS_HOST}",
                f"    service: {BACKEND_ORIGIN}",
                "  - service: http_status:404",
                "",
            ]
        )
    )
    tunnel_config.chmod(0o600)

    supervisor_text = supervisor_file.read_text()
    supervisor_text = supervisor_text.replace(
        "/usr/local/bin/cloudflared tunnel --protocol http2",
        f"{CLOUDFLARED} tunnel --protocol http2",
    )
    start = supervisor_text.index("[program:cloudflared]\n")
    next_section = supervisor_text.find("\n[program:", start + len("[program:cloudflared]\n"))
    if next_section == -1:
        next_section = len(supervisor_text)
    block = supervisor_text[start:next_section].replace("autostart=false", "autostart=true", 1)
    supervisor_file.write_text(supervisor_text[:start] + block + supervisor_text[next_section:])

    print(f"configured L2 hosts: {PUBLIC_HOST}, {API_HOST}, {OPS_HOST}")
    print(f"frontend origin: {FRONTEND_ORIGIN}")
    print(f"backend origin: {BACKEND_ORIGIN}")
    print(f"tunnel config: {tunnel_config}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
