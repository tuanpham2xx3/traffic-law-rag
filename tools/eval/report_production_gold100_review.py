"""Read-only Gold review aggregation; AI review is never human certification."""
import argparse
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
from urllib.parse import urlsplit


def aggregate(cases, payload, review_path='', adjudications=None, adjudication_provenance=None):
    if not isinstance(cases, list):
        raise ValueError('cases_not_list')
    ids = [case.get('id') for case in cases]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError('invalid_case_ids')
    adjudicated = {}
    if adjudications is not None:
        records = adjudications.get('reviews') if isinstance(adjudications, dict) else None
        if not isinstance(records, list): raise ValueError('invalid_adjudication_schema')
        for record in records:
            if not isinstance(record, dict) or record.get('id') not in ids:
                raise ValueError('unknown_adjudication_id')
            if record['id'] in adjudicated: raise ValueError('duplicate_adjudication_id')
            if (record.get('verdict') not in ('pass', 'reject', 'unknown') or
                    not isinstance(record.get('reasons'), list) or not record['reasons'] or
                    any(not isinstance(r, str) or not r.strip() for r in record['reasons']) or
                    not isinstance(record.get('missing_conditions'), list) or
                    any(not isinstance(c, str) or not c.strip() for c in record['missing_conditions'])):
                raise ValueError('invalid_adjudication_schema')
            adjudicated[record['id']] = record
    reviews = {}; failures = []; duplicates = set()
    for job in payload.get('results', []):
        if not job.get('ok'):
            failures.append({'job': job.get('id'), 'error': job.get('error_class', 'review_job_failed')})
            continue
        rows = job.get('response', {}).get('reviews')
        if not isinstance(rows, list):
            failures.append({'job': job.get('id'), 'error': 'reviews_not_list'})
            continue
        for review in rows:
            if not isinstance(review, dict) or review.get('id') not in ids:
                failures.append({'job': job.get('id'), 'error': 'invalid_or_unknown_review_id'})
                continue
            cid = review['id']
            if cid in reviews:
                duplicates.add(cid)
            reviews[cid] = (review, job)
    rows = []
    for case in cases:
        review, job = reviews.get(case['id'], ({}, {}))
        original_review = review
        if case['id'] in adjudicated: review = adjudicated[case['id']]
        issues = list(case.get('issues') or [])
        if case['id'] in adjudicated and not original_review:
            issues.append('missing_original_review')
        category = case.get('category')
        answerable = ('multi_intent', 'slang_missing_details', 'procedure', 'single_fact')
        if category not in (*answerable, 'source_gap', 'out_of_scope'):
            issues.append('invalid_category')
        pdf = case.get('pdf_evidence') or {}
        issues += list(pdf.get('errors') or [])
        verdict = review.get('verdict')
        incomplete_review = False
        if case['id'] in duplicates:
            issues.append('duplicate_review')
        if verdict not in ('pass', 'reject', 'unknown'):
            issues.append('missing_or_invalid_review')
        reasons = review.get('reasons')
        conditions = review.get('missing_conditions')
        if review and (not isinstance(reasons, list) or
                       any(not isinstance(reason, str) or not reason.strip() for reason in reasons) or
                       not isinstance(conditions, list) or
                       any(not isinstance(condition, str) for condition in conditions)):
            issues.append('invalid_review_schema')
            incomplete_review = True
        if verdict == 'pass' and not reasons:
            issues.append('incomplete_review_reason')
            incomplete_review = True
        if conditions:
            issues.append('review_missing_conditions')
        source = case.get('source')
        if category in answerable and not source:
            issues.append('answerable_missing_source')
        if source:
            text = source.get('text', '')
            facts = case.get('required_facts')
            if not isinstance(facts, list) or not facts:
                issues.append('missing_facts')
            for fact in facts or []:
                start, end = fact.get('source_start'), fact.get('source_end')
                if (not isinstance(start, int) or not isinstance(end, int) or
                        not 0 <= start < end <= len(text) or text[start:end] != fact.get('source_quote')):
                    issues.append('invalid_exact_fact_offsets')
            if not case.get('question') or not case.get('expected_answer'):
                issues.append('missing_question_or_answer')
            if not pdf.get('pdf_page_url'):
                issues.append('missing_pdf_link')
        if incomplete_review:
            status = 'pending'
        elif verdict == 'reject' or (verdict == 'pass' and issues):
            status = 'rejected'
        elif verdict == 'pass':
            status = 'AI-reviewed source-relative'
        else:
            status = 'pending'
        rows.append({'case': case, 'status': status, 'issues': sorted(set(issues)),
                     'review': review, 'reviewer_provenance': {
                         'path': review_path, 'job': job.get('id'),
                         'provider': payload.get('provider'), 'model': payload.get('model'),
                         'prompt_sha256': job.get('prompt_sha256')}})
        if job.get('carry_forward'):
            rows[-1]['reviewer_provenance'] = job.get('original_reviewer_provenance', {})
            rows[-1]['inherited_review'] = True
            rows[-1]['original_review'] = job.get('original_review', original_review)
        if case['id'] in adjudicated:
            rows[-1]['original_review'] = original_review
            rows[-1]['original_reviewer_provenance'] = rows[-1]['reviewer_provenance']
            specific = {'path': (adjudication_provenance or {}).get('path'),
                        'sha256': (adjudication_provenance or {}).get('sha256'),
                        'provider': adjudications.get('provider', 'codex-independent-policy-adjudication'),
                        'reviewer': review.get('reviewer') or adjudications.get('reviewer'),
                        'model': adjudications.get('model')}
            rows[-1]['adjudication_provenance'] = specific
            rows[-1]['reviewer_provenance'] = specific
    counts = Counter(row['status'] for row in rows)
    categories = Counter(case.get('category') for case in cases)
    expected = {'multi_intent': 20, 'slang_missing_details': 20, 'procedure': 20,
                'single_fact': 20, 'source_gap': 10, 'out_of_scope': 10}
    ready = (len(rows) == 100 and counts['AI-reviewed source-relative'] == 100 and
             not failures and dict(categories) == expected)
    return {'version': 'production-gold100-review-report-v1', 'denominator': len(cases),
            'expected_denominator': 100, 'counts': dict(counts), 'rows': rows,
            'review_failures': failures, 'missing_reviews': sum(not row['review'] for row in rows),
            'category_counts': dict(categories), 'category_design_valid': dict(categories) == expected,
            'source_relative_ai_review_complete': ready,
            'gold_preparation_gate': 'PASS_SOURCE_RELATIVE_AI' if ready else 'STOP_NOT_MET',
            'p4_holdout_gate': 'NOT_RUN',
            'gate': 'STOP_NOT_MET', 'human_certified': False, 'production_sealed': False,
            'gate_reason': 'Separate independent source-review/novelty freeze and P4 benchmark have not been certified by this preparation report.'}


def render(report):
    escape = lambda value: html.escape(str(value), quote=True)
    blocks = []
    for row in report['rows']:
        case = row['case']; pdf = case.get('pdf_evidence') or {}
        url = pdf.get('pdf_page_url', '')
        link = ''
        if isinstance(url, str) and urlsplit(url).scheme in ('https', 'http'):
            if '#page=' not in url and pdf.get('page_start'):
                url = url.split('#')[0] + '#page=' + str(pdf['page_start'])
            link = '<a target="_blank" rel="noopener noreferrer" href="' + escape(url) + '">PDF nguồn</a>'
        details = json.dumps({'required_facts': case.get('required_facts', []),
                              'issues': row['issues'], 'review': row['review'],
                              'author_provenance': case.get('author_provenance'),
                              'reviewer_provenance': row['reviewer_provenance']}, ensure_ascii=False, indent=2)
        if 'original_review' in row:
            details += '\n' + json.dumps({'original_review': row['original_review'],
                                        'adjudication_provenance': row.get('adjudication_provenance'),
                                        'inherited_review': row.get('inherited_review', False)}, ensure_ascii=False, indent=2)
        blocks.append('<article><h2>' + escape(case['id']) + ' · ' + escape(row['status']) +
                      '</h2><p>' + escape(case.get('category', '')) + '</p><p>' +
                      escape(case.get('question', '')) + '</p><p>' +
                      escape(case.get('expected_answer', '')) + '</p>' + link +
                      '<pre>' + escape(details) + '</pre></article>')
    summary = {k: v for k, v in report.items() if k != 'rows'}
    return ('<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>Gold100 source review</title><style>body{font:16px system-ui;max-width:1100px;margin:24px auto;padding:16px}'
            'article{border:1px solid #bbb;border-radius:8px;padding:20px;margin:20px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}'
            '</style><h1>Gold100 — AI review, không phải chứng nhận pháp lý</h1><pre>' +
            escape(json.dumps(summary, ensure_ascii=False, indent=2)) + '</pre>' + ''.join(blocks) + '</html>')


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--draft-dir', type=Path, required=True)
    parser.add_argument('--adjudications', type=Path)
    parser.add_argument('--output-tag', choices=['adjudicated'])
    parser.add_argument('--cases-file', type=Path)
    parser.add_argument('--review-file', type=Path)
    args = parser.parse_args(); root = args.draft_dir
    if bool(args.adjudications) != bool(args.output_tag):
        raise ValueError('adjudications_require_output_tag')
    source = args.cases_file or root / 'provisional-gold100.json'
    preferred = root / 'review-local-pro-low-results.json'
    review_path = args.review_file or (preferred if preferred.exists() else root / 'review-local-38-high-results.json')
    cases = json.loads(source.read_text(encoding='utf-8'))
    payload = json.loads(review_path.read_text(encoding='utf-8')) if review_path.exists() else {}
    adjudications = json.loads(args.adjudications.read_text(encoding='utf-8')) if args.adjudications else None
    provenance = {'path': str(args.adjudications), 'sha256': hashlib.sha256(args.adjudications.read_bytes()).hexdigest()} if args.adjudications else None
    report = aggregate(cases, payload, str(review_path), adjudications, provenance)
    report['input_hashes'] = {source.name: hashlib.sha256(source.read_bytes()).hexdigest()}
    if review_path.exists():
        report['input_hashes'][review_path.name] = hashlib.sha256(review_path.read_bytes()).hexdigest()
    if args.adjudications:
        report['adjudication_provenance'] = provenance
        report['input_hashes']['adjudications:' + str(args.adjudications)] = provenance['sha256']
    prefix = 'gold100-review' + ('-' + args.output_tag if args.output_tag else '')
    if any((root / name).exists() for name in (prefix + '-report.json', prefix + '.html')):
        raise ValueError('immutable_output_exists')
    for name, content in [(prefix + '-report.json', json.dumps(report, ensure_ascii=False, indent=2)),
                          (prefix + '.html', render(report))]:
        with (root / name).open('x', encoding='utf-8') as file:
            file.write(content)
    print(json.dumps({k: v for k, v in report.items() if k not in ('rows', 'review_failures')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
