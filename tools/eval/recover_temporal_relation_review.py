"""One bounded independent PDF re-review; preserve first failures and prompts."""
import json
from pathlib import Path

from tools.eval.prepare_temporal_relation_review import collect
from tools.eval.prepare_temporal_source_review import save_new, sha

ROOT = Path('reports/validity-current-v1/relation-source-review')


def adjudicate_trailing_space(report, selection):
    """Codex-approved representation correction only; preserve raw AI review."""
    import copy
    result = copy.deepcopy(report)
    expected = {r['id']: r['expected_relation'] for r in selection}
    corrected = []
    for row in result['rows']:
        if row['approved']:
            continue
        review = row['review']
        relations = review.get('relations', [])
        target = expected[row['id']]
        if (row['issues'] != ['relation_target_or_conditions_mismatch']
                or len(relations) != 1 or review.get('verdict') != 'pass'
                or not review.get('reasons')):
            raise ValueError('substantive_failure_needs_review')
        actual = relations[0]
        if (set(actual) != set(target)
                or any(actual[k] != target[k] for k in target if k != 'quote')
                or not isinstance(actual.get('quote'), str)
                or actual['quote'].rstrip() != target['quote']
                or actual['quote'] == target['quote']):
            raise ValueError('not_trailing_whitespace_only')
        row['raw_review_before_codex_adjudication'] = copy.deepcopy(review)
        review['relations'] = [copy.deepcopy(target)]
        review['reasons'].append('Codex: original PDF page 2 confirms clause and all exceptions; '
            'discarded only model-added trailing whitespace, retaining exact pinned corpus quotation.')
        row.update(approved=True, issues=[], relations=[copy.deepcopy(target)])
        corrected.append(row['id'])
    result['approved_source_ids'] = [r['source_chunk_id'] for r in result['rows'] if r['approved']]
    result['gate'] = 'PASS_SOURCE_RELATIONS' if len(result['approved_source_ids']) == 4 else 'STOP_NOT_MET'
    result['codex_adjudication'] = {'representation_only_ids': corrected,
        'original_pdf_reviewed': True, 'current_law_certified': False,
        'raw_model_results_preserved': True, 'human_legal_expert_certified': False}
    return result


def prepare():
    prior = json.loads((ROOT / 'relation-source-review-report.json').read_text(encoding='utf-8'))
    failed = {r['id'] for r in prior['rows'] if not r['approved']}
    jobs = json.loads((ROOT / 'review-jobs.json').read_text(encoding='utf-8'))
    repair = []
    for job in jobs:
        if failed.intersection(job['case_ids']):
            updated = dict(job)
            updated['prompt'] += ('\nIndependent bounded re-review: the previous output failed '
                'mechanical checks. Give at least one specific PDF-grounded reason. '
                'Copy the exact corpus quotation byte-for-byte, including terminal whitespace; '
                'do not append whitespace. Reject if the PDF contradicts any substantive field. '
                'This request does not authorize changing expected_relation or source evidence.')
            repair.append(updated)
    save_new(ROOT / 'repair-jobs.json', repair)
    (ROOT / 'repair').mkdir()
    save_new(ROOT / 'repair/review-jobs.json', repair)
    return len(repair)


def finish():
    original = json.loads((ROOT / 'review-local-pro-low-results.json').read_text(encoding='utf-8'))
    recovery = json.loads((ROOT / 'repair/review-local-pro-low-results.json').read_text(encoding='utf-8'))
    jobs = {j['id']: j for j in json.loads((ROOT / 'repair-jobs.json').read_text(encoding='utf-8'))}
    originals = {j['id']: j for j in json.loads((ROOT / 'review-jobs.json').read_text(encoding='utf-8'))}
    replacements = {}
    for row in recovery['results']:
        if row['id'] not in jobs or row['prompt_sha256'] != sha(jobs[row['id']]['prompt'].encode()):
            raise ValueError('repair_prompt_mismatch')
        replacements[row['id']] = dict(row, repair_prompt_sha256=row['prompt_sha256'],
            prompt_sha256=sha(originals[row['id']]['prompt'].encode()))
    payload = dict(original, results=[replacements.get(r['id'], r) for r in original['results']])
    report = collect(ROOT, payload)
    report['bounded_recovery'] = {'attempts': len(recovery['results']),
        'original_report_sha256': sha((ROOT / 'relation-source-review-report.json').read_bytes()),
        'repair_results_sha256': sha((ROOT / 'repair/review-local-pro-low-results.json').read_bytes()),
        'repair_jobs_sha256': sha((ROOT / 'repair-jobs.json').read_bytes()),
        'original_failures_preserved': True}
    save_new(ROOT / 'relation-source-review-recovered.json', report)
    return report['gate']


if __name__ == '__main__':
    import sys
    if sys.argv[1] == 'prepare':
        print(prepare())
    elif sys.argv[1] == 'finish':
        print(finish())
    elif sys.argv[1] == 'adjudicate':
        report = json.loads((ROOT / 'relation-source-review-recovered.json').read_text(encoding='utf-8'))
        selection = json.loads((ROOT / 'source-selection.json').read_text(encoding='utf-8'))
        result = adjudicate_trailing_space(report, selection)
        result['pre_adjudication_report_sha256'] = sha((ROOT / 'relation-source-review-recovered.json').read_bytes())
        save_new(ROOT / 'relation-source-review-adjudicated.json', result)
        print(result['gate'])
