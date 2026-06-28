"""CLI wrapper for traffic_rag.corpus_release."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from traffic_rag.corpus_release import main


if __name__ == "__main__":
    raise SystemExit(main())
