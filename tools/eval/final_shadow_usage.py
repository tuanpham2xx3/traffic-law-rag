"""Create-only, public usage accounting for declared shadow result artifacts."""
import argparse
import hashlib
import json
from pathlib import Path


def summarize(paths):
    runs = []
    for path in paths:
        payload = json.loads(path.read_text(encoding='utf-8'))
        rows = payload['results']
        if len({r['id'] for r in rows}) != len(rows):
            raise ValueError('duplicate_attempt_id')
        sums = {k: sum((r.get('usage') or {}).get(k, 0) or 0 for r in rows)
                for k in ('input_tokens', 'output_tokens', 'thought_tokens', 'total_tokens', 'cached_tokens')}
        elapsed = sorted(r['elapsed_ms'] for r in rows if isinstance(r.get('elapsed_ms'), (int, float)))
        def percentile(p):
            if not elapsed:
                return None
            import math
            return elapsed[max(0, math.ceil(len(elapsed) * p) - 1)]
        runs.append({'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                     'provider': payload.get('provider'), 'model': payload.get('model'),
                     'attempts': len(rows), 'ok': sum(r.get('ok') is True for r in rows),
                     'usage_missing': sum(not isinstance(r.get('usage'), dict) for r in rows),
                     'usage': sums, 'reported_total_minus_input_output_thought': sums['total_tokens'] -
                     sums['input_tokens'] - sums['output_tokens'] - sums['thought_tokens'],
                     'single_call_p50_ms': percentile(.5), 'single_call_p95_ms': percentile(.95)})
    return {'not_pipeline_latency': True, 'not_money_or_quota_estimate': True,
            'attempts': sum(r['attempts'] for r in runs), 'runs': runs}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, action='append', required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    report = summarize(a.results)
    with a.output.open('x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({'attempts': report['attempts'], 'runs': len(report['runs'])}))


if __name__ == '__main__':
    main()
