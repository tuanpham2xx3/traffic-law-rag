"""Prepare one bounded input-only retrieval repair from validated shadow missing IDs."""
import argparse
import json
from pathlib import Path
from traffic_rag.runtime.semantic_coverage import repair_plan_prompt, validate_coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    def read(name):
        return json.loads((args.source / name).read_text(encoding='utf-8'))
    questions = {c['id']: c for c in read('questions.json')}
    results = {r['id']: r for r in read('assessor-results.json')['results']}
    jobs, contracts, seen = [], [], set()
    for pack in read('packs.json'):
        if pack['variant'] != 'per_aspect' or pack['case_id'] in seen:
            continue
        seen.add(pack['case_id'])
        result = results[pack['id']]
        if not result['ok']:
            continue
        coverage = validate_coverage(result['response'], pack['plan'], pack['sources'])
        missing = [r['aspect_id'] for r in coverage['coverage'] if r['status'] != 'supported']
        if missing:
            case = questions[pack['case_id']]
            jobs.append({'id': case['id'], 'prompt': repair_plan_prompt(case['question'], pack['plan'], missing)})
            contracts.append({'case_id': case['id'], 'original_plan': pack['plan'], 'missing_aspect_ids': missing})
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in [('planner-jobs.json', jobs), ('repair-contracts.json', contracts), ('questions.json', [questions[c['case_id']] for c in contracts])]:
        (args.output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
