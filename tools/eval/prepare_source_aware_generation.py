"""Freeze candidate K source packs for the existing bounded generation/support shadow."""
import json
from pathlib import Path
from tools.eval import final_grounded_shadow as shadow
from tools.eval import run_source_aware_benchmark_daytona as benchmark
from tools.eval.proposition_shadow import read, sha, write

ROOT = Path('reports/source-aware-grounded90-v1')
ENVELOPE = Path('reports/source-aware-retrieval-next-v1/generation-k-v1')
FIXTURE = Path('frontend/e2e/fixtures/live-gold-cases.expanded-v83.json')


def prepare():
    if ROOT.exists() or ENVELOPE.exists():
        raise ValueError('immutable_run_exists')
    verification = read(benchmark.ROOT / 'source-aware-verification.json')
    if verification['validated'] is not True or 'candidate_k' not in verification['eligible_packet_candidates']:
        raise ValueError('unverified_retrieval_candidate')
    for name, pin in verification['pins'].items():
        if sha(benchmark.ROOT / name) != pin:
            raise ValueError('retrieval_result_drift')
    packs = read(benchmark.ROOT / 'source-aware-sources.json')['arms']['candidate_k']['cases']
    if any(p['evidence_packet']['auxiliary_ids'] for p in packs):
        raise ValueError('unexpected_auxiliary_sources')
    pins = {str(benchmark.ROOT / name): sha(benchmark.ROOT / name) for name in
            ('source-aware-verification.json', 'source-aware-request.json', 'source-aware-result.json', 'source-aware-sources.json', 'PROTOCOL.md')}
    ENVELOPE.mkdir(parents=True)
    write(ENVELOPE, 'generation-source-packs.json', {'shadow_only': True, 'promoted': False,
        'input_pins': pins, 'cases': packs, 'selected_arm': 'candidate_k'})
    # Reuse the previously frozen diagnostics; these are NOT extra provider jobs.
    diagnostics = read(Path('reports/final-acceptance/E2/fresh-grounded90-v1/diagnostic-selection.json'))['ids']
    result = shadow.prepare(ROOT, FIXTURE, ENVELOPE / 'generation-source-packs.json',
                            benchmark.files()['corpus.jsonl'], diagnostics)
    write(ROOT, 'source-aware-stage-policy.json', {'shadow_only': True, 'promoted': False,
        'selected_arm': 'candidate_k', 'max_provider_attempts': 180, 'retries': 0,
        'generation_jobs': 90, 'support_jobs_max': 90, 'completeness_deferred': True,
        'full_flow_acceptance': False, 'live_service_changes': 0,
        'adapter_sha256': sha(Path(__file__)), 'generation_uses_gold_answers': False})
    print(json.dumps(result))


if __name__ == '__main__': prepare()
