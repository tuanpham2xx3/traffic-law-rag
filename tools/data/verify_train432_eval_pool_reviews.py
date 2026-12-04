"""Fail-closed verifier for every fixed-pool candidate relevance judgment."""
from __future__ import annotations

import json
import hashlib
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl

V3 = ROOT / 'reports/train432-pretrain-v3'
POOLS = V3 / '05-independent-eval-pools-v2/pools.jsonl'
REVIEW_DIR = V3 / '06-independent-pool-reviews'


def verify(pool_rows: list[dict], review_groups: list[list[dict]]) -> dict:
    expected = {(q['query_id'], c['chunk_id']): c for q in pool_rows for c in q['candidates']}
    receipts: dict[tuple[str, str], dict] = {}
    errors: list[str] = []
    for group in review_groups:
        for r in group:
            key = (r.get('query_id'), r.get('candidate_chunk_id'))
            if key not in expected:
                errors.append(f'unexpected_pair:{key}')
                continue
            if key in receipts:
                errors.append(f'duplicate_review:{key}')
                continue
            candidate = expected[key]
            if r.get('passage_sha256') != candidate.get('passage_sha256'):
                errors.append(f'passage_hash_mismatch:{key}')
            if r.get('pair_tokens') is not None and candidate.get('pair_tokens') != r.get('pair_tokens'):
                errors.append(f'pair_token_count_mismatch:{key}')
            verdict = r.get('verdict')
            if verdict not in {'SUPPORTS_ALL', 'SUPPORTS_PARTIAL', 'ZERO_FACT', 'UNCERTAIN'}:
                errors.append(f'invalid_verdict:{key}')
            query = next(q for q in pool_rows if q['query_id'] == key[0])
            indexes = r.get('supported_fact_indices')
            if not isinstance(indexes, list) or any(type(i) is not int or i < 0 or i >= len(query['required_facts']) for i in indexes):
                errors.append(f'invalid_fact_indexes:{key}')
                indexes = []
            if verdict == 'ZERO_FACT' and indexes:
                errors.append(f'zero_fact_with_support:{key}')
            if verdict == 'SUPPORTS_ALL' and set(indexes) != set(range(len(query['required_facts']))):
                errors.append(f'all_support_missing_fact:{key}')
            if verdict == 'SUPPORTS_PARTIAL' and not indexes:
                errors.append(f'partial_without_support:{key}')
            # supported_fact_indices means that passage evidence touches these
            # required facts. `SUPPORTS_PARTIAL` may name every index when one
            # required fact is compound but only some of its elements are present.
            if not r.get('reason') or not r.get('reviewer'):
                errors.append(f'missing_review_provenance:{key}')
            receipts[key] = r
    missing = sorted(set(expected) - set(receipts))
    if missing:
        errors.append(f'missing_pairs:{len(missing)}')
    uncertain = sum(r.get('verdict') == 'UNCERTAIN' for r in receipts.values())
    result = {
        'schema': 'train432-independent-eval-pool-reviews-verification-v2',
        'expected_pairs': len(expected), 'reviewed_pairs': len(receipts),
        'counts': {v: sum(r.get('verdict') == v for r in receipts.values())
                   for v in ('SUPPORTS_ALL', 'SUPPORTS_PARTIAL', 'ZERO_FACT', 'UNCERTAIN')},
        'unresolved': uncertain,
        'errors': errors,
        'passed': not errors and not uncertain and len(receipts) == len(expected),
        'model_scoring_runs': 0, 'current_law_certified': False,
    }
    return result


def main() -> None:
    pool_rows = load_jsonl(POOLS)
    all_paths = sorted(REVIEW_DIR.glob('reviewer-*.jsonl'))
    corrected = {p.stem.split('-corrected', 1)[0]: p for p in all_paths if '-corrected' in p.stem}
    # A corrected full-batch derivative supersedes, but never mutates, its original.
    base_paths = [p for p in all_paths if '-corrected' not in p.stem]
    paths = [corrected.get(p.stem, p) for p in base_paths]
    # A corrected file whose immutable original was archived outside this directory
    # is still a valid sole receipt source; include it without duplication.
    paths.extend(p for base, p in corrected.items() if not any(q.stem == base for q in base_paths))
    paths = sorted(set(paths))
    if not paths:
        raise FileNotFoundError('no pool review receipts found')
    groups = [load_jsonl(p) for p in paths]
    result = verify(pool_rows, groups)
    digest = hashlib.sha256(b''.join(p.read_bytes() for p in paths)).hexdigest()[:16]
    OUT = REVIEW_DIR / f'verified-summary-{digest}.json'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        raise FileExistsError(f'immutable verifier output exists: {OUT}')
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    if not result['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
