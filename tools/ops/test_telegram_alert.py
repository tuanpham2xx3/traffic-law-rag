"""Send a safe Telegram smoke-test alert using a local env file."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traffic_rag.monitoring import AlertEvent, TelegramTransport


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main() -> int:
    env_path = Path(os.environ.get("TRAFFIC_RAG_TELEGRAM_TEST_ENV", ROOT / "config" / "telegram.test.env"))
    if not env_path.is_file():
        print(f"Missing env file: {env_path}")
        print("Copy config/telegram.test.env.example to config/telegram.test.env and fill Telegram values.")
        return 2

    env = load_env(env_path)
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = env.get("TELEGRAM_ALERT_CHAT_ID", "")
    if not token or not chat_id:
        print("TELEGRAM_BOT_TOKEN and TELEGRAM_ALERT_CHAT_ID are required.")
        return 2

    event = AlertEvent(
        severity="WARNING",
        event_code="alert_smoke_test",
        timestamp=time.time(),
        environment=env.get("TRAFFIC_RAG_ENVIRONMENT", "local-test"),
        release_id=env.get("TRAFFIC_RAG_RELEASE_ID", "alert-smoke-local"),
        metric="manual_smoke",
        current="test",
        threshold="delivery",
        suggested_action=f"No action required. Operator={env.get('TELEGRAM_TEST_OPERATOR', 'local-dev')}",
        safe_trace_id="alert-smoke",
    )
    delivery = TelegramTransport(bot_token=token, chat_id=chat_id).send(event)
    if delivery.sent:
        print("Telegram smoke alert sent.")
        return 0
    print(f"Telegram smoke alert failed: {delivery.error_class or 'unknown'}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
