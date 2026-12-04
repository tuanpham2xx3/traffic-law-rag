import hashlib
import json
from pathlib import Path

root = Path(__file__).parent
files = {}
for path in sorted(root.rglob("*")):
    if path.is_file() and path.name != "manifest.json":
        files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
manifest = {
    "schema": "nd135-relation-chain-manifest-v1",
    "file_hashes": files,
    "provider_calls": 0,
    "source_corpus_mutated": False,
    "split_issued": False,
    "train_admitted": 0,
}
(root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Wrote manifest for {len(files)} files")
