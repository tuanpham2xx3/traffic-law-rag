"""Prepare input-only planner jobs and matched bounded coverage jobs; never serve users."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.semantic_coverage import (
    CoverageContractError, assessor_prompt, planner_prompt, retrieve_aspects,
    validate_plan, validate_coverage, validate_repair_plan, evidence_payload,
)
from traffic_rag.runtime.retriever import RuntimeRetriever, RuntimeRetrieverConfig
from traffic_rag.runtime.legal_candidate_selector import _has_precise_official_location


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def read_results(path):
    value = read(path)
    return value['results'] if isinstance(value, dict) else value


def bounded_sources(ids, by_id, limit=20):
    # Same source eligibility as existing selector, NOT a proof of validity or applicability.
    sources, chars = [], 0
    for chunk_id in ids:
        chunk = by_id.get(chunk_id)
        if not chunk or not _has_precise_official_location(chunk):
            continue
        try:
            body = evidence_payload([chunk])[0]['text']
        except CoverageContractError:
            continue
        if len(sources) >= limit or chars + len(body) > 60000:
            continue
        sources.append(chunk)
        chars += len(body)
    return sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['plan', 'assess', 'report'])
    parser.add_argument('--dir', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, default=Path('frontend/e2e/fixtures/live-gold-cases.expanded-v83.json'))
    parser.add_argument('--case-ids', default='gqv2_val_040_rental_driver_license_requirements,gqv2_ret_tt79_online_new_vehicle_registration,gqv2_mh_vehicle_registration_expired_exchange')
    parser.add_argument('--chunks', type=Path, default=Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'))
    parser.add_argument('--repeats', type=int, choices=[1, 2, 3], default=1)
    parser.add_argument('--source-budget', type=int, choices=[20, 50], default=20)
    args = parser.parse_args()
    directory = args.dir
    if args.stage == 'plan':
        selected = args.case_ids.split(',')
        fixture = read(args.fixture)
        cases = [{'id': c['id'], 'question': c['question']} for c in fixture['cases'] if c['id'] in selected]
        if len(set(selected)) != len(selected) or {c['id'] for c in cases} != set(selected):
            raise ValueError('Unknown or duplicate case IDs')
        write(directory / 'questions.json', cases)
        write(directory / 'planner-jobs.json', [{'id': c['id'], 'prompt': planner_prompt(c['question'])} for c in cases])
        return
    if args.stage == 'assess':
        retriever = RuntimeRetriever(RuntimeRetrieverConfig(chunks_path=args.chunks))
        results = {r['id']: r for r in read_results(directory / 'planner-results.json')}
        repairs_path = directory / 'repair-contracts.json'
        repairs = {r['case_id']: r for r in read(repairs_path)} if repairs_path.exists() else {}
        jobs, packs, failures = [], [], []
        for case in read(directory / 'questions.json'):
            result = results.get(case['id'], {})
            try:
                if result.get('error_class') or not result.get('ok'):
                    raise CoverageContractError('planner_provider_failed')
                plan = validate_plan(result.get('response'), case['question'])
                if case['id'] in repairs:
                    contract = repairs[case['id']]
                    plan = validate_repair_plan(plan, case['question'], contract['original_plan'], contract['missing_aspect_ids'])
                baseline = retriever.retrieve(case['question'])['candidate_pool_ids']
                merged = retrieve_aspects(case['question'], plan, retriever.retrieve)
                for variant, ids in [('baseline', baseline), ('per_aspect', merged['candidate_pool_ids'])]:
                    sources = bounded_sources(ids, retriever.chunks_by_id, args.source_budget)
                    job_id = case['id'] + ':' + variant
                    for repeat in range(args.repeats):
                        repeated_id = job_id if args.repeats == 1 else f'{job_id}:repeat{repeat + 1}'
                        jobs.append({'id': repeated_id, 'prompt': assessor_prompt(case['question'], plan, sources)})
                        packs.append({'id': repeated_id, 'case_id': case['id'], 'variant': variant,
                                      'plan': plan, 'pool_ids': ids, 'sources': evidence_payload(sources),
                                      'per_aspect_pool_ids': merged['per_aspect_pool_ids'] if variant == 'per_aspect' else None})
            except CoverageContractError as exc:
                failures.append({'case_id': case['id'], 'error': str(exc)})
        write(directory / 'assessor-jobs.json', jobs)
        write(directory / 'packs.json', packs)
        write(directory / 'planner-failures.json', failures)
        write(directory / 'corpus-manifest.json', {'sha256': hashlib.sha256(args.chunks.read_bytes()).hexdigest(), 'retriever': 'bm25_safe_router', 'pool_budget': 50, 'assessment_max_sources': args.source_budget, 'assessment_max_chars': 60000})
        return
    results = {r['id']: r for r in read_results(directory / 'assessor-results.json')}
    rows = []
    for pack in read(directory / 'packs.json'):
        result = results.get(pack['id'], {})
        row = {'id': pack['id'], 'source_count': len(pack['sources']), 'elapsed_ms': result.get('elapsed_ms'), 'usage': result.get('usage')}
        try:
            if result.get('error_class') or not result.get('ok'):
                raise CoverageContractError('assessor_provider_failed')
            row.update(validate_coverage(result.get('response'), pack['plan'], pack['sources']))
        except CoverageContractError as exc:
            row['error'] = str(exc)
        rows.append(row)
    write(directory / 'report.json', {'shadow_only': True, 'promoted': False, 'answer_quality_measured': False,
                                     'planner_failures': read(directory / 'planner-failures.json'), 'rows': rows})
    print(json.dumps({'rows': len(rows), 'contract_passed': sum('error' not in r for r in rows), 'promoted': False}))


if __name__ == '__main__':
    main()
