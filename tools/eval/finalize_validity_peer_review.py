"""Close all three advisory attempts, including malformed/truncated responses."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from tools.eval.audit_validity_source_links import CORPUS, sha

ROOT = Path('reports/source-aware-retrieval-next-v1')


def payload(response):
    if not isinstance(response, dict):
        raise ValueError('response_not_object')
    if set(response) in ({'sources'}, {'issues', 'limits'}):
        return response
    text = response.get('answer')
    if not isinstance(text, str):
        raise ValueError('missing_structured_response')
    if text.strip().startswith('```'):
        text = text.strip().split('\n', 1)[1]
        if not text.endswith('```'):
            raise ValueError('truncated_fenced_response')
        text = text[:-3]
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError('structured_response_not_object')
    return value


def main():
    output = ROOT / 'peer-review-verification.json'
    if output.exists(): raise ValueError('immutable_peer_review_report')
    request, results, jobs = [json.loads((ROOT / n).read_text(encoding='utf-8')) for n in
                             ('peer-review-request.json', 'peer-review-results.json', 'peer-review-jobs.json')]
    if any(sha(Path(p)) != h for p, h in request['input_pins'].items()) or sha(ROOT / 'peer-review-jobs.json') != request['jobs_sha256']:
        raise ValueError('frozen_input_drift')
    prompts = {j['id']: j['prompt'] for j in jobs}
    records = results['results']
    if len(records) != 3 or len({r['id'] for r in records}) != 3 or {r['id'] for r in records} != set(prompts):
        raise ValueError('attempt_inventory')
    if (results['provider'], results['model'], results['max_output_tokens'], results['timeout_seconds']) != ('antigravity', request['model'], 3072, 60):
        raise ValueError('provider_settings_drift')
    corpus = {r['chunk_id']: r for r in map(json.loads, CORPUS.read_text(encoding='utf-8').splitlines())}
    checks, votes, code_issues = [], [], []
    for record in records:
        if record['prompt_sha256'] != hashlib.sha256(prompts[record['id']].encode()).hexdigest():
            raise ValueError('prompt_record_drift')
        try:
            if record['ok'] is not True: raise ValueError('provider_attempt_failed')
            value = payload(record['response'])
            if record['id'] == 'validity_code_review':
                if set(value) != {'issues', 'limits'} or not isinstance(value['limits'], str) or not isinstance(value['issues'], list) or len(value['issues']) > 8:
                    raise ValueError('invalid_code_review_schema')
                codes = [Path(p).read_text(encoding='utf-8') for p in request['input_pins'] if p.endswith('.py')]
                for issue in value['issues']:
                    if (set(issue) != {'severity', 'code_quote', 'reason'} or issue['severity'] not in ('high', 'medium', 'low')
                            or not isinstance(issue['code_quote'], str) or not issue['code_quote']
                            or not any(issue['code_quote'] in code for code in codes) or not isinstance(issue['reason'], str)):
                        raise ValueError('unattested_code_issue')
                code_issues = value['issues']
            else:
                expected = json.loads(prompts[record['id']].split('\n', 1)[1])
                expected_ids = {r['chunk_id'] for r in expected}
                rows = value.get('sources')
                if (set(value) != {'sources'} or not isinstance(rows, list) or len(rows) != len(expected_ids)
                        or {r['chunk_id'] for r in rows} != expected_ids): raise ValueError('source_review_inventory')
                for row in rows:
                    if (set(row) != {'chunk_id', 'classification', 'quote', 'exception_present', 'reason'}
                            or row['classification'] not in ('general_document_start', 'provision_specific_start', 'no_explicit_start', 'unclear')
                            or type(row['exception_present']) is not bool or not isinstance(row['reason'], str)
                            or not isinstance(row['quote'], str) or len(row['quote']) > 450
                            or (not row['quote'] and row['classification'] in ('general_document_start', 'provision_specific_start'))
                            or row['quote'] not in corpus[row['chunk_id']]['text']): raise ValueError('unattested_source_vote')
                votes.extend(rows)
            checks.append({'id': record['id'], 'contract_valid': True, 'vote_advisory_only': True})
        except (ValueError, KeyError, TypeError, IndexError):
            checks.append({'id': record['id'], 'contract_valid': False, 'vote_advisory_only': True,
                           'reason': 'malformed_or_unattested_response_retained_no_retry'})
    report = {'observed_attempts': 3, 'transport_ok': sum(r['ok'] is True for r in records), 'retries': 0,
              'checks': checks, 'validated_source_votes': votes, 'classification_counts': dict(Counter(r['classification'] for r in votes)),
              'code_issues': code_issues, 'votes_advisory_only': True, 'promotion_allowed': False,
              'all21_sources_reviewed': len(votes) == 21, 'applicability_verified': False,
              'pins': {n: sha(ROOT / n) for n in ('peer-review-request.json', 'peer-review-jobs.json', 'peer-review-results.json')},
              'validator_sha256': sha(Path(__file__)), 'usage_reported': [r.get('usage') for r in records]}
    with output.open('x', encoding='utf-8') as f: json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ('observed_attempts', 'transport_ok', 'checks', 'classification_counts', 'all21_sources_reviewed')}))


if __name__ == '__main__': main()
