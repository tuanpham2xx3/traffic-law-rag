"""Run isolated, create-only retrieval experiments with actual serving imports.

No secret environment, provider calls, serving mutations or automatic retries.
Public input SHA guards are enforced both locally and remotely before retrieval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
from pathlib import Path

SANDBOX = '75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7'
BASE = '/home/daytona/traffic-rag'
MODEL_SHA = '6e40bc00744e654b3b2fb9aa83200f35c82d548bfc8ffc510d69d453482e0052'
RETRIEVER_SHA = '26e79cb63f0ffd59a9a9282f0e0092cd21f861bbbf0dcc2299955503baac949f'
ROUTES = ('langgraph_scenario_candidate', 'bm25_safe_router')


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def command(root: str, route: str) -> str:
    if route not in ROUTES or not re.fullmatch(BASE + r'/incoming/[a-z0-9-]{1,70}', root):
        raise ValueError('unsafe_remote_scope')
    argv = [BASE+'/venv/bin/python', '-B', root+'/benchmark_reranker_ab.py',
            '--gold', root+'/dev.yaml', root+'/validation.yaml', '--chunks', root+'/corpus.jsonl',
            '--model', BASE+'/models/legal-reranker-v2-int8/model-int8.onnx',
            '--variant', route, '--top-k', '20', '--candidate-k', '50', '--batch-size', '4',
            '--threads', '4', '--max-latency-ms', '5000', '--output', root+'/'+route+'.json',
            '--source-packs-output', root+'/'+route+'-sources.json']
    return 'env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH='+BASE+'/app/current '+shlex.join(argv)


def validate_sources(payload, packs, cases, corpus):
    by_id = {str(c['id']): c for c in cases}
    expected = {cid for cid, c in by_id.items() if c.get('relevant_chunk_ids') and c.get('answerable')}
    if len(by_id) != 90 or len(expected) != 87:
        raise ValueError('wrong_input_denominator')
    if payload['planned_gold_cases'] != 90 or payload['planned_answerable_with_relevant_ids'] != 87:
        raise ValueError('wrong_denominator')
    for rows in payload['rows'].values():
        if len(rows) != 87 or {r['id'] for r in rows} != expected:
            raise ValueError('missing_or_duplicate_ranked_case')
        for row in rows:
            if row['expected'] != by_id[row['id']]['relevant_chunk_ids']:
                raise ValueError('wrong_gold_edition')
    sources = packs['cases']
    if len(sources) != 90 or {c['id'] for c in sources} != set(by_id):
        raise ValueError('missing_or_duplicate_source_case')
    for case in sources:
        if case['question'] != by_id[case['id']]['question']:
            raise ValueError('query_changed')
        ids = case['retrieval']['retrieved_chunk_ids']
        if ids != [r['chunk_id'] for r in case['admitted_chunks']]:
            raise ValueError('source_rank_mismatch')
        for row in case['admitted_chunks']:
            cid = row['chunk_id']
            if row != corpus[cid] or digest(row['text'].encode('utf-8')) != case['source_body_sha256'][cid]:
                raise ValueError('source_body_or_metadata_changed')
    return {'case_ids_verified': 90, 'answerable_each_arm': 87,
            'source_record_occurrences_verified': sum(len(c['admitted_chunks']) for c in sources)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--corpus', type=Path, required=True)
    p.add_argument('--dev', type=Path, required=True)
    p.add_argument('--validation', type=Path, required=True)
    p.add_argument('--output-dir', type=Path, required=True)
    p.add_argument('--run-name', required=True)
    p.add_argument('--route', choices=ROUTES, required=True)
    a = p.parse_args()
    if not re.fullmatch(r'[a-z0-9-]{1,70}', a.run_name):
        raise ValueError('invalid_run_name')
    if a.output_dir.exists():
        raise ValueError('immutable_local_output_exists')
    files = {'corpus.jsonl': a.corpus, 'dev.yaml': a.dev, 'validation.yaml': a.validation,
             'benchmark_reranker_ab.py': Path(__file__).with_name('benchmark_reranker_ab.py')}
    pins = {name: digest(path.read_bytes()) for name, path in files.items()}
    root = BASE+'/incoming/'+a.run_name
    from tools.deploy.daytona_fs import _client
    box = _client().get(SANDBOX)
    # Reserve a unique remote directory. Existing jobs must be downloaded, not rerun.
    created = box.process.exec('mkdir '+shlex.quote(root), timeout=20)
    if created.exit_code != 0:
        raise ValueError('remote_scope_already_exists_or_unavailable')
    for name, path in files.items():
        box.fs.upload_file(str(path.resolve(strict=True)), root+'/'+name)
    checks = {root+'/'+name: value for name, value in pins.items()}
    checks[BASE+'/models/legal-reranker-v2-int8/model-int8.onnx'] = MODEL_SHA
    checks[BASE+'/app/current/traffic_rag/runtime/retriever.py'] = RETRIEVER_SHA
    code = ('import hashlib,json; from pathlib import Path; '
            'checks='+repr(checks)+'; '
            'assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in checks.items()); '
            'print(json.dumps({"pins_verified":True}))')
    verified = box.process.exec('python3 -c '+shlex.quote(code), timeout=40)
    if verified.exit_code != 0:
        raise ValueError('remote_input_or_runtime_pin_failed')
    a.output_dir.mkdir(parents=True, exist_ok=False)
    request = {'schema_version': 1, 'route': a.route, 'input_pins': pins, 'remote_root': root,
               'model_sha': MODEL_SHA, 'retriever_sha': RETRIEVER_SHA, 'provider_calls': 0,
               'serving_mutations': 0, 'automatic_retries': 0, 'complete': False}
    (a.output_dir/'request.json').write_text(json.dumps(request, indent=2), encoding='utf-8')
    print(json.dumps({'started': True, 'route': a.route}), flush=True)
    result = box.process.exec(command(root, a.route), timeout=600)
    if result.exit_code != 0:
        print(json.dumps({'complete': False, 'error': 'retrieval_worker_failed'}))
        return 1
    for remote_name, local_name in ((a.route+'.json', 'result.json'),
                                   (a.route+'-sources.json', 'generation-source-packs.json')):
        data = box.fs.download_file(root+'/'+remote_name)
        with (a.output_dir/local_name).open('xb') as stream:
            stream.write(data)
    payload = json.loads((a.output_dir/'result.json').read_text(encoding='utf-8'))
    packs = json.loads((a.output_dir/'generation-source-packs.json').read_text(encoding='utf-8'))
    from traffic_eval.gold_v2.core import load_cases
    corpus = {r['chunk_id']: r for r in map(json.loads,a.corpus.read_text(encoding='utf-8').splitlines())}
    validation = validate_sources(payload, packs, load_cases([a.dev,a.validation]), corpus)
    summary = {'complete': True, 'provider_calls': 0, 'serving_mutations': 0,
               'route': a.route, 'summary': payload['summary'], 'validation': validation,
               'files': {n: digest((a.output_dir/n).read_bytes())
                         for n in ('result.json', 'generation-source-packs.json')}}
    (a.output_dir/'completion.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({'complete': False, 'error': 'isolated_retrieval_transport_or_validation_failed'}))
        raise SystemExit(1)
