import json
from pathlib import Path

from tools.eval.finalize_refusal_taxonomy_campaign import _read


def test_read_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "rows.jsonl"
    path.write_text(json.dumps({"case_id": "a"}) + "\n\n", encoding="utf-8")
    assert _read(path) == [{"case_id": "a"}]
