"""Freeze public input/code hashes and safe live observations; no deploy/secrets."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public_preflight():
    import httpx
    rows = []
    for url in ('https://pl.tuanpq.com', 'https://apipl.tuanpq.com/health/ready'):
        try:
            response = httpx.get(url, timeout=15, follow_redirects=True)
            rows.append({'url': url, 'status': response.status_code})
        except Exception as exc:
            rows.append({'url': url, 'status': None, 'error_class': type(exc).__name__})
    return rows


def live_inventory(sandbox_id):
    # Fixed read-only command. Never return environment, credentials, or raw errors.
    code = """import json,hashlib,os,shutil
from pathlib import Path
root=Path('/home/daytona/traffic-rag/app/current')
names=['traffic_rag/runtime/__init__.py','traffic_rag/runtime/gemini.py','traffic_rag/api/app.py','traffic_rag/config.py']
pins={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in names if (root/n).is_file()}
disk=shutil.disk_usage('/home/daytona')
print(json.dumps({'release':root.resolve().name,'code_pins':pins,'disk_free_bytes':disk.free,'logical_cpus':os.cpu_count()}))
"""
    try:
        from tools.deploy.daytona_fs import _client
        import shlex
        box = _client().get(sandbox_id)
        result = box.process.exec('python3 -c ' + shlex.quote(code), timeout=30)
        data = json.loads(str(result.result).strip())
        if set(data) != {'release', 'code_pins', 'disk_free_bytes', 'logical_cpus'}:
            raise ValueError('unexpected_inventory')
        return {'verified': True, 'sandbox_id': sandbox_id, **data}
    except Exception as exc:
        return {'verified': False, 'sandbox_id': sandbox_id, 'error_class': type(exc).__name__}


def prepare(root, sandbox_id, remote=True):
    if root.exists():
        raise ValueError('immutable_run_exists')
    paths = [Path(p) for p in (
        'reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl',
        'reports/v83-quality-improvement/baseline-evaluator-v4/gold-summary.json',
        'frontend/e2e/fixtures/live-gold-cases.expanded-v83.json',
        'evals/gold/dev.yaml', 'evals/gold/validation.yaml',
        'docs/06-campaigns/end-to-end-final-acceptance-plan-2026-10-04.md',
        'tools/eval/score_live_playwright_gold.py',
        'frontend/package.json', 'frontend/package-lock.json', 'pyproject.toml',
    )]
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise ValueError('missing_frozen_input:' + ','.join(missing))
    serving = sorted(Path('traffic_rag').rglob('*.py'))
    manifest = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'plan_status': 'execution_started_not_accepted', 'promoted': False,
        'git_head': subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
        'inputs': {str(p): sha(p) for p in paths},
        'local_python_source_pins': {str(p): sha(p) for p in serving},
        'baseline_kind': 'historical_v83_scored_same_evaluator_not_fresh_matched_run',
        'live': live_inventory(sandbox_id) if remote else {'verified': False, 'reason': 'not_requested'},
        'public_preflight': public_preflight() if remote else [],
        'credentials_included': False,
        'gate_version': 'final-acceptance-v1',
        'gates_full90': {'fact_recall_min': .85, 'citation_id_recall_min': .90,
            'citation_precision_min': .85, 'success_rate_min': .95,
            'answerable_refusals_max': 2, 'overclarification_max': 0,
            'expected_refusal_correct': 3, 'expected_refusal_total': 3,
            'hard_failure_reasons_max': 0, 'terminal_p95_ms_max': 15000},
        'additional_gates': {'wrong_accept_controls_max': 0, 'recall20_min': .99,
            'all_hit10_min': .90, 'semantic_citation_coverage_min': .95,
            'new_answerable_false_refusal_rate_max': .05, 'journey_success_min': .95,
            'load_5_users_p95_ms_max': 20000, 'load_5xx_rate_max': .01},
        'budget': {'per_root_cause_iterations': 2, 'provider_calls_per_iteration_max': 500,
            'schema_retry_max': 1, 'answer_repair_max': 1},
        'unmeasured': ['fresh_matched_baseline','candidate_quality','pipeline_latency',
            'all_call_tokens','cpu_ram_load','current_law_validity'],
    }
    root.mkdir(parents=True)
    (root/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'path': str(root/'manifest.json'), 'live_verified': manifest['live']['verified'],
            'release': manifest['live'].get('release'), 'public_preflight': manifest['public_preflight']}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=Path('reports/final-acceptance/E0/freeze-v1'))
    p.add_argument('--sandbox', default='75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
    a = p.parse_args()
    print(json.dumps(prepare(a.output, a.sandbox)))
