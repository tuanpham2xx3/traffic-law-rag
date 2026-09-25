"""Print only non-secret provider routing fields from a running process."""

from __future__ import annotations

import sys
from pathlib import Path


ALLOWED = {
    "GEMINI_PROVIDER",
    "GEMINI_PRIMARY_MODEL",
    "GEMINI_BASE_URL",
    "ANTIGRAVITY_BASE_URL",
}


pid = int(sys.argv[1])
for entry in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0"):
    if b"=" not in entry:
        continue
    key, value = entry.split(b"=", 1)
    name = key.decode(errors="replace")
    if name in ALLOWED:
        print(f"{name}={value.decode(errors='replace')}")
