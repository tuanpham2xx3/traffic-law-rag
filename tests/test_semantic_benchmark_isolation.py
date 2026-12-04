"""Pre-execution regression: staged research imports do not need serving copies."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


def test_staged_semantic_worker_uses_process_local_allocation_alias(tmp_path):
    root = Path(__file__).resolve().parents[1]
    files = {
        "semantic_retrieval_benchmark.py": "tools/eval/semantic_retrieval_benchmark.py",
        "benchmark_reranker_ab.py": "tools/eval/benchmark_reranker_ab.py",
        "query_aspects.py": "traffic_rag/runtime/query_aspects.py",
        "semantic_query_proposals.py": "traffic_rag/runtime/semantic_query_proposals.py",
        "aspect_allocation.py": "traffic_rag/runtime/aspect_allocation.py",
        "aspect_evidence_reservation.py": "traffic_rag/runtime/aspect_evidence_reservation.py",
    }
    for destination, source in files.items():
        shutil.copyfile(root / source, tmp_path / destination)
    code = """
import runpy, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
ns = runpy.run_path(str(Path(sys.argv[1]) / 'semantic_retrieval_benchmark.py'))
allocation = ns['allocation']
assert sys.modules['traffic_rag.runtime.aspect_allocation'] is allocation
assert Path(allocation.__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert ns['reservation'].GOLD_FIELDS is allocation.GOLD_FIELDS
assert Path(ns['reservation'].__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert Path(ns['qa'].__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert callable(ns['run'])
print('isolated-import-pass-no-retrieval-or-provider-execution')
"""
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(tmp_path)],
        env=env, cwd=tmp_path, capture_output=True, text=True, timeout=40,
    )
    assert result.returncode == 0, result.stderr
    assert "isolated-import-pass" in result.stdout
