"""Create-only K/L staging; exact public-data allowlist, never serving mutations."""
import json
from pathlib import Path
import shlex

from tools.eval.next_identity_retrieval import BASE, SANDBOX
from tools.eval import run_body_window_benchmark_daytona as body_runner
from tools.eval import body_window_retrieval_benchmark as body

ROOT = Path('reports/source-aware-retrieval-next-v1')
REMOTE = BASE + '/incoming/source-aware-retrieval-benchmark-v1'
HELPERS = ('full_channel_union', 'validity_provenance_links', 'validity_provenance_links_v2', 'source_aware_evidence_packet')


def files():
    selected = body_runner.input_files()
    selected.update({name + '.py': Path('traffic_rag/runtime') / (name + '.py') for name in HELPERS})
    selected.update({'source_aware_retrieval_benchmark.py': Path('tools/eval/source_aware_retrieval_benchmark.py'),
                     'PROTOCOL.md': ROOT / 'PROTOCOL.md',
                     'strict-provenance-v2-audit.json': ROOT / 'strict-provenance-v2-audit.json'})
    return selected


def preflight():
    from traffic_eval.gold_v2.core import load_cases
    if any((ROOT / n).exists() for n in ('source-aware-request.json', 'source-aware-result.json', 'source-aware-sources.json')):
        raise ValueError('immutable_source_aware_run_exists')
    selected = files()
    body.verify_condition(selected['union-preflight.json'], selected['window-dense-ranks.json'])
    pins = {n: body.digest(p) for n, p in selected.items()}
    if pins['corpus.jsonl'] != body.CORPUS_SHA: raise ValueError('source_corpus_drift')
    records = [json.loads(s) for s in selected['corpus.jsonl'].read_text(encoding='utf-8').splitlines()]
    body.verify_cache(body_runner.ROOT / 'cache-v1', records, load_cases([selected['dev.yaml'], selected['validation.yaml']]))
    pre = json.loads(selected['cache-v1/preencode-manifest.json'].read_text(encoding='utf-8'))
    for group in ('input_pins', 'model_pins', 'code_pins', 'old_query_cache_pins'):
        if any(body.digest(Path(p)) != h for p, h in pre[group].items()): raise ValueError('original_cache_attestation_drift')
    audit = json.loads(selected['strict-provenance-v2-audit.json'].read_text(encoding='utf-8'))
    if any(body.digest(Path(p)) != h for p, h in audit['input_pins'].items()): raise ValueError('date_guard_census_drift')
    return selected, pins


def command():
    argv = [BASE + '/venv/bin/python', '-B', REMOTE + '/source_aware_retrieval_benchmark.py', '--gold',
            REMOTE + '/dev.yaml', REMOTE + '/validation.yaml', '--chunks', REMOTE + '/corpus.jsonl',
            '--model', BASE + '/models/legal-reranker-v2-int8/model-int8.onnx', '--cache', REMOTE + '/cache-v1',
            '--union', REMOTE + '/union-preflight.json', '--ranks', REMOTE + '/window-dense-ranks.json',
            '--output', REMOTE + '/result.json', '--sources', REMOTE + '/sources.json', '--progress', REMOTE + '/progress.json']
    return 'env PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=4 PYTHONPATH=' + BASE + '/app/current ' + shlex.join(argv)


def main():
    selected, pins = preflight()
    from tools.deploy.daytona_fs import _client
    box = _client().get(SANDBOX)
    if box.process.exec('mkdir ' + shlex.quote(REMOTE), timeout=20).exit_code != 0: raise ValueError('immutable_remote_run_exists')
    if box.process.exec('mkdir ' + shlex.quote(REMOTE + '/cache-v1'), timeout=20).exit_code != 0: raise ValueError('cache_directory_failed')
    for n, p in selected.items(): box.fs.upload_file(str(p.resolve()), REMOTE + '/' + n)
    runtime = {BASE + '/models/legal-reranker-v2-int8/model-int8.onnx': body.ONNX_SHA,
               BASE + '/models/legal-reranker-v2-int8/tokenizer.json': body.TOKENIZER_SHA,
               BASE + '/app/current/traffic_rag/runtime/retriever.py': body.RETRIEVER_SHA,
               BASE + '/app/current/traffic_rag/runtime/onnx_reranker.py': body.ONNX_CODE_SHA}
    checks = {REMOTE + '/' + n: h for n, h in pins.items()} | runtime
    code = 'import hashlib;from pathlib import Path;checks=' + repr(checks) + ';assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in checks.items())'
    if box.process.exec('python3 -c ' + shlex.quote(code), timeout=45).exit_code != 0: raise ValueError('remote_source_pin_failed')
    request = {'remote_root': REMOTE, 'input_pins': pins, 'runtime_pins': runtime,
               'runner_sha256': body.digest(Path(__file__)), 'provider_calls': 0, 'encoding_calls': 0,
               'serving_changes': 0, 'retries': 0, 'no_e5_model_upload': True,
               'max_scoring_calls': 180, 'raw_global_scores_available': True,
               'max_union_sources': 100, 'max_candidate_sources_with_auxiliary': 102, 'max_final_sources': 20}
    with (ROOT / 'source-aware-request.json').open('x', encoding='utf-8') as f: json.dump(request, f, indent=2)
    print(json.dumps({'started': True, 'inputs': 90, 'arms': 3, 'max_scoring_calls': 180}), flush=True)
    result = box.process.exec(command(), timeout=1200)
    if result.exit_code != 0:
        print(json.dumps({'complete': False, 'error': 'source_aware_worker_failed_no_retry'}))
        return 1
    for local, remote in (('source-aware-result.json', 'result.json'), ('source-aware-sources.json', 'sources.json')):
        with (ROOT / local).open('xb') as f: f.write(box.fs.download_file(REMOTE + '/' + remote))
    print(json.dumps({'complete': True, 'serving_changes': 0}))
    return 0


if __name__ == '__main__':
    try: raise SystemExit(main())
    except Exception:
        print(json.dumps({'complete': False, 'error': 'source_aware_transport_or_pin_failed'}))
        raise SystemExit(1)
