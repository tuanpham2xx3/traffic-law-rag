"""Transfer one file to/from an existing Daytona sandbox without printing credentials."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from daytona import Daytona, DaytonaConfig


def _client() -> Daytona:
    config_path = Path(os.environ["APPDATA"]) / "daytona" / "config.json"
    raw = json.loads(config_path.read_text(encoding="utf-8-sig"))
    active = str(raw.get("activeProfile") or "")
    profiles = raw.get("profiles") or []
    profile = next((item for item in profiles if str(item.get("id")) == active), profiles[0] if profiles else None)
    if not isinstance(profile, dict):
        raise RuntimeError("Daytona CLI profile is missing")
    api = profile.get("api") if isinstance(profile.get("api"), dict) else {}
    common = {
        "api_url": str(api.get("url") or "") or None,
        "organization_id": str(profile.get("activeOrganizationId") or "") or None,
    }
    key = str(api.get("key") or "")
    token_record = api.get("token") if isinstance(api.get("token"), dict) else {}
    access_token = str(token_record.get("accessToken") or "")
    config = DaytonaConfig(
        api_key=key or None,
        jwt_token=None if key else access_token or None,
        **common,
    )
    return Daytona(config)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direction", choices=("download", "upload"))
    parser.add_argument("--sandbox", required=True)
    parser.add_argument("--local", type=Path, required=True)
    parser.add_argument("--remote", required=True)
    args = parser.parse_args()
    sandbox = _client().get(args.sandbox)
    if args.direction == "download":
        args.local.parent.mkdir(parents=True, exist_ok=True)
        content = sandbox.fs.download_file(args.remote)
        if not isinstance(content, bytes):
            raise RuntimeError("Daytona download returned no bytes")
        args.local.write_bytes(content)
        print(json.dumps({"direction": "download", "bytes": len(content), "remote": args.remote}))
    else:
        sandbox.fs.upload_file(str(args.local.resolve(strict=True)), args.remote)
        print(json.dumps({"direction": "upload", "bytes": args.local.stat().st_size, "remote": args.remote}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
