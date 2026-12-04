"""One explicit shadow ledger schema retry; preserve raw results and source budgets."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.requirement_ledger import ledger_prompt, validate_ledger
from traffic_rag.runtime.semantic_coverage import CoverageContractError

SOURCE = Path('reports/v83-quality-improvement/requirement-expanded8-ledger')
DEFAULT_DIR = Path('reports/v83-quality-improvement/requirement-expanded8-schema-retry-v1')
CORPUS = Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl')
VERSION = 'source-ledger-schema-retry-shadow-v1'
INPUTS = ('contracts.json', 'corpus-manifest.json', 'ledger-jobs.json', 'ledger-results.json')


def _hash(value):
    return hashlib.sha256(value).hexdigest()


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def _indexed(rows, allowed=None):
    if not isinstance(rows, list):
        raise ValueError('invalid_records')
    indexed = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str):
            raise ValueError('invalid_record_id')
        if row['id'] in indexed or (allowed is not None and row['id'] not in allowed):
            raise ValueError('unknown_or_duplicate_record_id')
        indexed[row['id']] = row
    return indexed


def _load(source, corpus_path):
    inputs = {name: source.joinpath(name).read_bytes() for name in INPUTS}
    values = {name: json.loads(body.decode('utf-8')) for name, body in inputs.items()}
    corpus_bytes = corpus_path.read_bytes()
    if _hash(corpus_bytes) != values['corpus-manifest.json']['sha256']:
        raise ValueError('corpus_hash_drift')
    corpus = {c['chunk_id']: c['text'] for c in
              (json.loads(line) for line in corpus_bytes.decode('utf-8').splitlines() if line.strip())}
    contracts = {}
    for contract in values['contracts.json']:
        case_id = contract['case_id']
        binding = {'question': contract['question'], 'support_pack': contract['support_pack']}
        if case_id in contracts and contracts[case_id] != binding:
            raise ValueError('inconsistent_case_contract')
        contracts[case_id] = binding
        for aspect in binding['support_pack']['aspects']:
            for support in aspect['extractive_supports']:
                # Frozen packs sometimes use an exact point/clause excerpt rather
                # than the corpus chunk's prefixed heading and trailing material.
                if (support['chunk_id'] not in corpus or not support['source_context']
                        or support['source_context'] not in corpus[support['chunk_id']]):
                    raise ValueError('source_body_drift')
    jobs = _indexed(values['ledger-jobs.json'], contracts)
    if set(jobs) != set(contracts):
        raise ValueError('missing_original_job')
    for case_id, job in jobs.items():
        binding = contracts[case_id]
        if job['prompt'] != ledger_prompt(binding['question'], binding['support_pack']):
            raise ValueError('original_prompt_contract_mismatch')
    results = _indexed(values['ledger-results.json']['results'], jobs)
    hashes = {name: _hash(body) for name, body in inputs.items()}
    return contracts, jobs, results, hashes, _hash(corpus_bytes)


def _diagnose(record, pack):
    if not record:
        return {'valid': False, 'error': 'missing_original_result', 'eligible': False}
    if record.get('ok') is not True:
        return {'valid': False, 'error': 'original_provider_failed', 'eligible': False}
    payload = record.get('response')
    try:
        validate_ledger(payload, pack)
        return {'valid': True, 'eligible': False}
    except (CoverageContractError, KeyError, TypeError, ValueError) as exc:
        error = str(exc) if isinstance(exc, CoverageContractError) else type(exc).__name__
    feedback = []
    try:
        # Diagnostic-only copy: retain original output verbatim. Substituting a valid
        # source prefix lets the unchanged validator detect any OTHER schema errors.
        diagnostic = copy.deepcopy(payload)
        sources = {a['aspect_id']: {s['chunk_id']: s['source_context']
                   for s in a['extractive_supports']} for a in pack['aspects']}
        for aspect in diagnostic['aspects']:
            for requirement in aspect['requirements']:
                quote = requirement['quote']
                if isinstance(quote, str) and len(quote.strip()) > 160:
                    body = sources[aspect['aspect_id']][requirement['chunk_id']]
                    if ' '.join(quote.split()) not in ' '.join(body.split()):
                        raise ValueError('overlength_quote_not_source')
                    feedback.append({'requirement_id': requirement['id'],
                                     'error': 'quote_exceeds_maximum',
                                     'observed_chars': len(quote.strip()), 'maximum_chars': 160})
                    requirement['quote'] = body[:8]
        validate_ledger(diagnostic, pack)
        eligible = error == 'invalid_text' and bool(feedback)
    except (CoverageContractError, KeyError, TypeError, ValueError):
        eligible = False
    return {'valid': False, 'error': error, 'eligible': eligible,
            'schema_feedback': feedback if eligible else []}


def _prompt(original, feedback):
    return (original + '\nTECHNICAL SCHEMA RETRY (attempt 1 of 1). The prior output '
            'failed only the quoted-text length constraint below. Regenerate the ledger '
            'using the SAME source data and schema above. Every quote must be an exact '
            'source span of 8 to 160 characters. Extract atomic predicates while preserving '
            'their actor and condition scope. Do not truncate the prior quotes mechanically '
            'or change any schema limit. No further retry is permitted. Return ONLY the '
            'original ledger JSON schema.\n' + json.dumps({'schema_feedback': feedback}, ensure_ascii=False))


def prepare(directory, source=SOURCE, corpus_path=CORPUS):
    contracts, originals, results, hashes, digest = _load(source, corpus_path)
    jobs, rows = [], []
    for case_id, original in originals.items():
        record = results.get(case_id)
        if record and record.get('prompt_sha256') not in (None, _hash(original['prompt'].encode('utf-8'))):
            raise ValueError('original_result_prompt_hash_drift')
        diagnosis = _diagnose(record, contracts[case_id]['support_pack'])
        row = {'id': case_id, 'original': diagnosis, 'retry_attempts_permitted': int(diagnosis['eligible'])}
        if diagnosis['eligible']:
            prompt = _prompt(original['prompt'], diagnosis['schema_feedback'])
            jobs.append({'id': case_id, 'prompt': prompt})
            row['retry_prompt_sha256'] = _hash(prompt.encode('utf-8'))
        rows.append(row)
    if directory.exists() and any(directory.iterdir()):
        raise ValueError('retry_directory_already_used')
    directory.mkdir(parents=True, exist_ok=True)
    _write(directory / 'jobs.json', jobs)
    _write(directory / 'retry-manifest.json', {
        'version': VERSION, 'shadow_only': True, 'source_directory': str(source.resolve()),
        'corpus_sha256': digest, 'input_hashes': hashes,
        'jobs_sha256': _hash((directory / 'jobs.json').read_bytes()), 'rows': rows,
        'max_schema_retries': 1, 'quote_max_chars': 160})
    return {'raw_ledgers': len(rows), 'raw_valid_ledgers': sum(r['original']['valid'] for r in rows),
            'retry_jobs': len(jobs), 'max_schema_retries': 1}


def report(directory, source=SOURCE, corpus_path=CORPUS):
    manifest = _read(directory / 'retry-manifest.json')
    contracts, originals, original_results, hashes, digest = _load(source, corpus_path)
    if hashes != manifest['input_hashes'] or digest != manifest['corpus_sha256']:
        raise ValueError('original_input_drift')
    if str(source.resolve()) != manifest['source_directory']:
        raise ValueError('source_directory_drift')
    if _hash((directory / 'jobs.json').read_bytes()) != manifest['jobs_sha256']:
        raise ValueError('retry_job_drift')
    jobs = _indexed(_read(directory / 'jobs.json'), originals)
    indexed_rows = _indexed(manifest['rows'], originals)
    if (set(indexed_rows) != set(originals) or manifest['version'] != VERSION
            or manifest['max_schema_retries'] != 1 or manifest['quote_max_chars'] != 160):
        raise ValueError('retry_manifest_drift')
    for case_id, row in indexed_rows.items():
        diagnosis = _diagnose(original_results.get(case_id), contracts[case_id]['support_pack'])
        if row['original'] != diagnosis or row['retry_attempts_permitted'] != int(diagnosis['eligible']):
            raise ValueError('retry_manifest_drift')
        if diagnosis['eligible']:
            expected_prompt = _prompt(originals[case_id]['prompt'], diagnosis['schema_feedback'])
            if (case_id not in jobs or jobs[case_id]['prompt'] != expected_prompt
                    or row.get('retry_prompt_sha256') != _hash(expected_prompt.encode('utf-8'))):
                raise ValueError('retry_manifest_drift')
        elif case_id in jobs:
            raise ValueError('ineligible_retry_job')
    results_path = directory / 'results.json'
    results = _indexed(_read(results_path)['results'], jobs) if results_path.exists() else {}
    rows = []
    for original_row in manifest['rows']:
        row = copy.deepcopy(original_row)
        case_id = row['id']
        if case_id in jobs:
            record = results.get(case_id, {})
            row['retry'] = {'attempts': int(bool(record)), 'recovered': False}
            if not record:
                row['retry']['error'] = 'missing_retry_result'
            elif record.get('prompt_sha256') != row['retry_prompt_sha256']:
                row['retry']['error'] = 'retry_result_prompt_hash_mismatch'
            elif record.get('ok') is not True:
                row['retry']['error'] = 'retry_provider_failed'
            else:
                diagnosis = _diagnose(record, contracts[case_id]['support_pack'])
                row['retry']['recovered'] = diagnosis['valid']
                if not diagnosis['valid']:
                    row['retry']['error'] = diagnosis['error']
            row['retry']['usage'] = record.get('usage')
            row['retry']['elapsed_ms'] = record.get('elapsed_ms')
        rows.append(row)
    output = {'version': VERSION, 'shadow_only': True, 'promoted': False,
              'sample_is_acceptance': False, 'raw_ledgers': len(rows),
              'raw_valid_ledgers': sum(r['original']['valid'] for r in rows),
              'schema_retry_jobs': len(jobs), 'retry_results_present': len(results),
              'recovered_ledgers': sum(r.get('retry', {}).get('recovered', False) for r in rows),
              'max_schema_retries': 1, 'rows': rows,
              'limitations': ['Schema validity is not requirement completeness or legal correctness.',
                              'Raw and retry counts are separate; original outputs remain untouched.',
                              'No answer repair, provider retry, serving integration or acceptance claim.']}
    _write(directory / 'report.json', output)
    return {k: output[k] for k in ('raw_ledgers', 'raw_valid_ledgers', 'schema_retry_jobs',
                                 'retry_results_present', 'recovered_ledgers')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--dir', type=Path, default=DEFAULT_DIR)
    parser.add_argument('--chunks', type=Path, default=CORPUS)
    args = parser.parse_args()
    print(json.dumps((prepare if args.stage == 'prepare' else report)(args.dir, args.source, args.chunks)))


if __name__ == '__main__':
    main()
