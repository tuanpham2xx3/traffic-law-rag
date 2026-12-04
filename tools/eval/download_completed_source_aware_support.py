"""Read-only recovery download after completed remote jobs; never executes provider."""
import hashlib
import json
from pathlib import Path
from tools.deploy.daytona_fs import _client
from tools.eval.next_identity_retrieval import SANDBOX


def main():
    root = Path('reports/source-aware-grounded90-v1')
    output = root / 'support-results.json'
    jobs = json.loads((root / 'support-jobs.json').read_text(encoding='utf-8'))
    expected = {j['id']: hashlib.sha256(j['prompt'].encode()).hexdigest() for j in jobs}
    raw = _client().get(SANDBOX).fs.download_file(
        '/home/daytona/traffic-rag/incoming/source-aware-grounded90-support-v1-results.json')
    data = json.loads(raw)
    rows = data['results']
    if len(rows) != len(expected) or {r['id'] for r in rows} != set(expected):
        raise ValueError('remote_jobs_not_complete')
    if any(r['prompt_sha256'] != expected[r['id']] for r in rows):
        raise ValueError('remote_prompt_drift')
    if data['provider'] != 'antigravity' or data['model'] != 'gemini-3.7-flash-medium':
        raise ValueError('provider_identity')
    if output.exists():
        if output.read_bytes() != raw: raise ValueError('local_output_drift')
    else:
        with output.open('xb') as f: f.write(raw)
    print(json.dumps({'downloaded_complete_jobs': len(rows), 'new_provider_calls': 0}))


if __name__ == '__main__':
    try: main()
    except Exception:
        print(json.dumps({'download_failed': True}))
        raise SystemExit(1)
