import ast
from pathlib import Path
import pytest
from tools.eval.source_aware_retrieval_benchmark import candidates
from tools.eval.run_source_aware_benchmark_daytona import files, command, REMOTE


def test_full100_inventory_not_old50_pool():
    corpus = {str(i): {'chunk_id': str(i), 'text': str(i)} for i in range(100)}
    ids, proof = candidates(corpus, list(corpus)[:50], list(corpus)[50:])
    assert ids == list(corpus) and len(proof) == 100
    assert proof['50']['dense_only'] and not proof['0']['dense_only']


def test_conflicting_id_no_alias_or_synthetic_source():
    corpus = {'a': {'chunk_id': 'a', 'text': 'original'}}
    assert candidates(corpus, ['a'], ['a'])[0] == ['a']
    with pytest.raises(KeyError): candidates(corpus, ['missing'], [])


def test_staging_explicit_no_weights_secrets_or_serving_destination():
    selected = files()
    assert len(selected) == 21 and all(p.is_file() for p in selected.values())
    assert all(p.suffix not in ('.env', '.pem', '.onnx', '.safetensors') for p in selected.values())
    assert '/incoming/' in REMOTE and '/app/current/' not in REMOTE
    assert '/venv/bin/python -B ' in command() and '--progress ' in command()


def test_worker_no_provider_generation_or_extra_score_api():
    tree = ast.parse(Path('tools/eval/source_aware_retrieval_benchmark.py').read_text(encoding='utf-8'))
    calls = [node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
    assert calls.count('rerank_with_fallback') == 2
    assert 'generate' not in calls and 'score' not in calls


def test_packet_rejects_labels():
    from traffic_rag.runtime.source_aware_evidence_packet import select_packet
    corpus = {'a': {'chunk_id': 'a', 'text': 'source'}}
    with pytest.raises(ValueError, match='Gold_fields'):
        select_packet([{'chunk_id': 'a', 'required_facts': []}], [{'chunk_id': 'a'}], corpus, include_date_provenance=False)
