"""Execute one non-interactive command in an existing Daytona sandbox."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from daytona_fs import _client


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sandbox", required=True)
    parser.add_argument("--timeout", type=int, default=120)
    command_source = parser.add_mutually_exclusive_group(required=True)
    command_source.add_argument("--command")
    command_source.add_argument("--command-file", type=Path)
    args = parser.parse_args()
    sandbox = _client().get(args.sandbox)
    command = args.command if args.command is not None else args.command_file.read_text(encoding="utf-8")
    result = sandbox.process.exec(command, timeout=args.timeout)
    print(result.result)
    return int(getattr(result, "exit_code", 0) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
