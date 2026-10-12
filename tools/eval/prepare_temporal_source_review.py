"""Prepare and validate eight PDF date witnesses independently of generated Gold."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from tools.eval.build_temporal_metadata_candidate import (
    PINNED_SHA256, SOURCES, EXCEPTION_SOURCES, load_pinned_rows,
)


DEFAULT_CORPUS = Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save_new(path, data):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def prepare(root: Path, corpus: Path = DEFAULT_CORPUS):
    if root.exists():
        raise ValueError('immutable_output_exists')
    rows = load_pinned_rows(corpus)
    lookup = {r['chunk_id']: r for r in rows}
    by_source = {}
    for doc, (cid, date) in SOURCES.items():
        by_source.setdefault(cid, []).append({'date': date, 'role': 'general_start',
            'target': doc.removesuffix('-P1').removesuffix('-P2')})
    for prefix, (cid, date) in EXCEPTION_SOURCES.items():
        by_source.setdefault(cid, []).append({'date': date, 'role': 'provision_start',
            'target': prefix.rstrip(':')})
    records = []
    for index, (cid, dates) in enumerate(sorted(by_source.items()), 1):
        source = lookup[cid]
        records.append({'id': f'date_source{index:02}',
            'expected_dates': dates, 'document_id': source['doc_id'],
            'official_symbol': source.get('official_symbol'), 'title': source.get('title'),
            'source': {'chunk_id': cid, 'text': source['text'],
                'text_sha256': sha(source['text'].encode('utf-8')),
                'page_start': source['page_start'], 'page_end': source['page_end'],
                'source_pdf': source.get('source_pdf'), 'source_md': source.get('source_md')},
            'review_status': 'pending_original_pdf'})
    root.mkdir(parents=True)
    save_new(root / 'source-selection.json', records)
    save_new(root / 'source-review-manifest.json', {'corpus_sha256': PINNED_SHA256,
        'source_selection_sha256': sha((root / 'source-selection.json').read_bytes()),
        'legal_currentness_certified': False, 'source_count': len(records)})
    return records


def assemble(root: Path):
    import fitz
    target = root / 'review-jobs.json'
    if target.exists():
        raise ValueError('immutable_output_exists')
    records = json.loads((root / 'source-selection.json').read_text(encoding='utf-8'))
    manifest = json.loads((root / 'source-review-manifest.json').read_text(encoding='utf-8'))
    if sha((root / 'source-selection.json').read_bytes()) != manifest['source_selection_sha256']:
        raise ValueError('source_selection_hash_mismatch')
    audit = json.loads((root / 'pdf-source-audit.json').read_text(encoding='utf-8'))
    if audit.get('bounds_metadata_failures') or len(audit['rows']) != len(records):
        raise ValueError('pdf_audit_incomplete_or_failed')
    by_id = {r['id']: r for r in audit['rows']}
    if len(by_id) != len(records):
        raise ValueError('duplicate_pdf_audit_id')
    image_dir = root / 'images'
    image_dir.mkdir(exist_ok=True)
    enriched = []
    for record in records:
        pdf = by_id[record['id']]
        source = record['source']
        if pdf.get('errors') or pdf.get('citation_id') != source['chunk_id']:
            raise ValueError('pdf_audit_source_mismatch')
        if pdf.get('source_text_sha256') != source['text_sha256']:
            raise ValueError('pdf_audit_source_hash_mismatch')
        if (pdf.get('page_start'), pdf.get('page_end')) != (source['page_start'], source['page_end']):
            raise ValueError('pdf_audit_page_mismatch')
        path = Path(pdf['pdf_file'])
        if sha(path.read_bytes()) != pdf['pdf_sha256']:
            raise ValueError('pdf_file_hash_mismatch')
        images = []
        with fitz.open(path) as document:
            for page in range(source['page_start'], source['page_end'] + 1):
                output = image_dir / f'{record["id"]}-p{page}.png'
                document[page - 1].get_pixmap(matrix=fitz.Matrix(1.65, 1.65)).save(output)
                images.append({'case_id': record['id'], 'path': str(output), 'physical_page': page})
        enriched.append(dict(record, pdf_audit=pdf, images=images))
    jobs = []
    for offset in range(0, len(enriched), 2):
        cases = enriched[offset:offset + 2]
        prompt = ('Review exact commencement dates against attached ORIGINAL PDF pages. '
            'Confirm document/title, source text, general versus specific provision target, '
            'and every stated exception. A commencement date does not certify current legal validity. '
            'Do not rewrite corpus text. Return JSON {"reviews":[{"id":...,"verdict":"pass|reject|pending",'
            '"reasons":[nonempty specific reasons],"missing_conditions":[],"source_text_sha256":..., '
            '"dates":[{"date":"YYYY-MM-DD","role":"general_start|provision_start","target":...}]}]}. '
            'For pass, dates must exactly match supplied expected_dates and the PDF; include all dates '
            'in the source, including the ND166 exception. Reject ambiguous or unreadable source.\n'
            + json.dumps([{k: v for k, v in case.items() if k != 'images'} for case in cases], ensure_ascii=False))
        jobs.append({'id': f'source_review_{offset // 2 + 1:02}',
            'case_ids': [case['id'] for case in cases], 'prompt': prompt,
            'images': [image for case in cases for image in case['images']]})
    save_new(root / 'review-jobs.json', jobs)
    save_new(root / 'assembled-source-pages.json', enriched)
    return jobs


def collect(root: Path, payload: dict):
    records = json.loads((root / 'source-selection.json').read_text(encoding='utf-8'))
    manifest = json.loads((root / 'source-review-manifest.json').read_text(encoding='utf-8'))
    if manifest.get('corpus_sha256') != PINNED_SHA256 or sha((root / 'source-selection.json').read_bytes()) != manifest['source_selection_sha256']:
        raise ValueError('source_selection_hash_mismatch')
    jobs = json.loads((root / 'review-jobs.json').read_text(encoding='utf-8'))
    job_map = {job['id']: job for job in jobs}
    reviews = {}
    job_errors = []
    seen_jobs = set()
    for result in payload.get('results', []):
        jid = result.get('id')
        if jid in seen_jobs or jid not in job_map:
            raise ValueError('unknown_or_duplicate_job')
        seen_jobs.add(jid)
        job = job_map[jid]
        if result.get('prompt_sha256') != sha(job['prompt'].encode('utf-8')):
            raise ValueError('review_prompt_hash_mismatch')
        if result.get('ok') is not True:
            job_errors.append({'id': jid, 'reason': 'provider_job_failed'})
            continue
        responses = (result.get('response') or {}).get('reviews')
        if not isinstance(responses, list):
            job_errors.append({'id': jid, 'reason': 'review_response_shape'})
            continue
        for review in responses:
            rid = review.get('id')
            if rid in reviews:
                raise ValueError('duplicate_review')
            if rid not in job['case_ids']:
                raise ValueError('review_outside_assigned_job')
            reviews[rid] = review
    approved, output = [], []
    for case in records:
        review = reviews.get(case['id'])
        issues = []
        if not isinstance(review, dict):
            issues.append('missing_review')
            review = {}
        reasons = review.get('reasons')
        if review.get('verdict') != 'pass':
            issues.append('review_not_pass')
        if not isinstance(reasons, list) or not reasons or any(not isinstance(r, str) or not r.strip() for r in reasons):
            issues.append('review_reasons_incomplete')
        if review.get('missing_conditions') != []:
            issues.append('review_conditions_incomplete')
        if review.get('source_text_sha256') != case['source']['text_sha256']:
            issues.append('source_text_hash_mismatch')
        # Exact expected roles/targets prevent silently accepting the general date for a delayed provision.
        if review.get('dates') != case['expected_dates']:
            issues.append('review_dates_or_targets_mismatch')
        if not issues:
            approved.append(case['source']['chunk_id'])
        output.append({'id': case['id'], 'source_chunk_id': case['source']['chunk_id'],
            'source_text_sha256': case['source']['text_sha256'], 'review': review,
            'approved': not issues, 'issues': issues})
    missing_jobs = sorted(set(job_map) - seen_jobs)
    return {'version': 'temporal-source-pdf-review-v1', 'corpus_sha256': PINNED_SHA256,
        'gate': 'PASS_SOURCE_DATES' if len(approved) == len(records) and not job_errors and not missing_jobs else 'STOP_NOT_MET',
        'source_count': len(records), 'approved_source_ids': approved,
        'current_validity_certified': False, 'human_certified': False,
        'reviewer_model': payload.get('model'), 'provider_results_sha256': sha(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()),
        'missing_jobs': missing_jobs, 'job_errors': job_errors, 'rows': output}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--stage', choices=['prepare', 'assemble', 'collect'], required=True)
    parser.add_argument('--results', type=Path)
    args = parser.parse_args()
    if args.stage == 'prepare':
        value = prepare(args.root)
        print(json.dumps({'sources': len(value)}))
    elif args.stage == 'assemble':
        value = assemble(args.root)
        print(json.dumps({'jobs': len(value)}))
    else:
        path = args.results or args.root / 'review-local-pro-low-results.json'
        report = collect(args.root, json.loads(path.read_text(encoding='utf-8')))
        report['provider_results_file_sha256'] = sha(path.read_bytes())
        save_new(args.root / 'date-source-review-report.json', report)
        print(json.dumps({k: v for k, v in report.items() if k != 'rows'}))


if __name__ == '__main__':
    main()
