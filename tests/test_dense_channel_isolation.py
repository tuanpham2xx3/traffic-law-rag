"""Independent dense worker preflight; no encoder/provider/retriever execution."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

from tools.eval.dense_retrieval_benchmark import dense_top_ids


def test_dense_staged_imports_use_pinned_sibling_allocation(tmp_path):
    root = Path(__file__).resolve().parents[1]
    sources = {
        "dense_retrieval_benchmark.py": "tools/eval/dense_retrieval_benchmark.py",
        "aspect_allocation.py": "traffic_rag/runtime/aspect_allocation.py",
        "benchmark_reranker_ab.py": "tools/eval/benchmark_reranker_ab.py",
    }
    for name, source in sources.items():
        shutil.copyfile(root / source, tmp_path / name)
    code = """
import runpy, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
ns = runpy.run_path(str(Path(sys.argv[1]) / 'dense_retrieval_benchmark.py'))
assert Path(ns['allocation'].__file__).resolve().parent == Path(sys.argv[1]).resolve()
assert ns['ARMS'] == ('baseline', 'candidate_e', 'candidate_f')
assert callable(ns['run'])
print('dense-isolation-no-inference-pass')
"""
    env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(
        [sys.executable, "-B", "-c", code, str(tmp_path)],
        env=env, cwd=tmp_path, capture_output=True, text=True, timeout=40,
    )
    assert result.returncode == 0, result.stderr
    assert "dense-isolation-no-inference-pass" in result.stdout


def test_dense_exact_cosine_ranking_ties_are_exact_id_order_without_gold():
    passages = np.array([[1., 0.], [1., 0.], [0., 1.]], dtype=np.float32)
    query = np.array([1., 0.], dtype=np.float32)
    ranked, scores = dense_top_ids(passages, query, ["source-b", "source-a", "source-c"], 3)
    assert ranked == ["source-a", "source-b", "source-c"]
    assert scores == [1., 1., 0.]
