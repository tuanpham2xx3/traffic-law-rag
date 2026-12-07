"""Sequential resumable 2MB chunk uploader for p5-exp2 lite payload using colab-cli StateStore + persistent Session."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import time
import requests

from colab_cli.common import state
from colab_cli.contents import ContentsClient
from colab_cli.state import StateStore

CFG = "/root/.config/colab-cli/exp2-sessions.json"
SESS_NAME = "p5-exp2"
DIR_LITE = Path("/mnt/c/PROJECT/GP/reports/overnight-2026-12-07/p5-v2-loop/colab-exp2/upload_parts_lite")


def main() -> None:
    store = StateStore(CFG)
    s = store.get(SESS_NAME)
    assert s is not None, f"{SESS_NAME} missing from {CFG}"

    def refresh_token() -> None:
        assigns = state.client.list_assignments()
        match = [a for a in assigns if a.endpoint == s.endpoint]
        if match:
            s.token = match[0].runtime_proxy_info.token
            s.url = match[0].runtime_proxy_info.url
            store.add(s)
        else:
            raise RuntimeError(f"Endpoint {s.endpoint} for {SESS_NAME} not found in active assignments: {[a.endpoint for a in assigns]}")

    refresh_token()
    client = ContentsClient(s)
    listing = client.list_dir("/content")
    existing = {item["name"] for item in listing.get("content", [])}

    meta = json.loads((DIR_LITE / "p5_exp2_payload.parts.json").read_text(encoding="utf-8"))
    all_names = ["p5_exp2_payload.parts.json"] + list(meta["parts"])
    pending = [DIR_LITE / name for name in all_names if name not in existing]
    print(
        f"[upload_exp2_lite] Pending files: {len(pending)}/{len(all_names)} (skipping {len(all_names) - len(pending)} existing), total={meta['zip_mb']} MB",
        flush=True,
    )

    http = requests.Session()
    t0 = time.perf_counter()
    for idx, p in enumerate(pending, 1):
        b64_content = base64.b64encode(p.read_bytes()).decode("ascii")
        payload = {
            "name": p.name,
            "path": f"/content/{p.name}",
            "type": "file",
            "format": "base64",
            "content": b64_content,
            "chunk": 1,
        }
        for attempt in range(1, 7):
            url = f"{s.url.rstrip('/')}/api/contents/content/{p.name}"
            try:
                resp = http.put(
                    url,
                    params={"authuser": "0", "colab-runtime-proxy-token": s.token},
                    json=payload,
                    timeout=(60, 180),
                )
                if resp.status_code in (401, 403):
                    refresh_token()
                    continue
                resp.raise_for_status()
                break
            except Exception as exc:
                print(f"[upload_exp2_lite] RETRY {p.name} attempt={attempt}: {exc}", flush=True)
                if attempt >= 3:
                    http.close()
                    http = requests.Session()
                    refresh_token()
                time.sleep(min(10, 2 * attempt))
        else:
            raise RuntimeError(f"Failed to upload {p.name}")

        elapsed = time.perf_counter() - t0
        print(
            f"[upload_exp2_lite] Uploaded {idx}/{len(pending)}: {p.name} ({len(p.read_bytes())/1024:.1f} KB) elapsed={elapsed:.1f}s",
            flush=True,
        )

    print("[upload_exp2_lite] ALL_LITE_UPLOADS_DONE", flush=True)


if __name__ == "__main__":
    main()
