"""Shadow citation-proposition binding; immutable inputs, no Gold in prompts."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.gemini import validate_structured_response
from traffic_rag.runtime.requirement_ledger import validate_ledger
from traffic_rag.runtime.semantic_coverage import evidence_payload
from traffic_rag.runtime.subject_bound_coverage import subject_bound_review_prompt, validate_subject_bound_review
from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path):
    result = {}
    for record in read(path)['results']:
        if record['id'] in result:
            raise ValueError('duplicate_result_id')
        result[record['id']] = record
    return result


def prepare(directory, sources, calibration, corpus):
    if directory.exists():
        raise ValueError('experiment_directory_already_used')
    chunks = {c['chunk_id']: c for c in (json.loads(l) for l in corpus.read_text(encoding='utf-8').splitlines() if l.strip())}
    jobs, contracts, failures, hashes = [], [], [], {str(corpus): digest(corpus)}
    for source in sources:
        paths = [source / n for n in ('contracts.json', 'ledger-results.json', 'original-drafts.json', 'corpus-manifest.json')]
        if read(source / 'corpus-manifest.json')['sha256'] != digest(corpus):
            raise ValueError('corpus_hash_drift')
        repairs_path = source / 'repair-results.json'
        if repairs_path.exists():
            paths.append(repairs_path)
        hashes.update({str(p): digest(p) for p in paths})
        ledgers, drafts = records(source / 'ledger-results.json'), records(source / 'original-drafts.json')
        repairs = records(repairs_path) if repairs_path.exists() else {}
        for c in read(source / 'contracts.json'):
            job_id = source.name + '/' + c['id']
            try:
                record = ledgers[c['case_id']]
                if not record['ok']:
                    raise ValueError('ledger_provider_failed')
                ledger = validate_ledger(record['response'], c['support_pack'])
                record = repairs.get(c['id'], drafts[c['id']])
                if not record['ok']:
                    raise ValueError('draft_provider_failed')
                draft = validate_structured_response(record['response'])
                admitted = [chunks[s['chunk_id']] for s in c['admitted_chunks']]
                if evidence_payload(admitted) != c['admitted_chunks']:
                    raise ValueError('source_body_drift')
                contract = {'id': job_id, 'question': c['question'], 'pack': c['support_pack'],
                            'ledger': ledger, 'draft': draft['answer'], 'cited_ids': draft['citations'],
                            'admitted_chunks': admitted, 'kind': 'development_draft'}
                jobs.append({'id': job_id, 'prompt': subject_bound_review_prompt(
                    contract['question'], contract['pack'], ledger, draft['answer'], draft['citations'], admitted)})
                contracts.append(contract)
            except (ValueError, KeyError, TypeError) as exc:
                failures.append({'id': job_id, 'error_class': type(exc).__name__})
    if calibration:
        paths = [calibration / n for n in ('contracts.json', 'cases.json', 'corpus-manifest.json')]
        if read(calibration / 'corpus-manifest.json')['sha256'] != digest(corpus):
            raise ValueError('calibration_corpus_hash_drift')
        hashes.update({str(p): digest(p) for p in paths})
        for c in read(calibration / 'contracts.json'):
            ids = sorted({r['chunk_id'] for a in c['ledger']['aspects'] for r in a['requirements']})
            cited = c.get('cited_ids', ids)
            admitted_ids = sorted(set(ids) | set(cited))
            contract = {'id': 'control/' + c['id'], 'question': c['question'], 'pack': c['support_pack'],
                        'ledger': c['ledger'], 'draft': c['draft'], 'cited_ids': cited,
                        'admitted_chunks': [chunks[cid] for cid in admitted_ids], 'kind': 'manual_control'}
            jobs.append({'id': contract['id'], 'prompt': subject_bound_review_prompt(
                contract['question'], contract['pack'], contract['ledger'], contract['draft'], cited, contract['admitted_chunks'])})
            contracts.append(contract)
    if len({j['id'] for j in jobs}) != len(jobs):
        raise ValueError('duplicate_job_id')
    write(directory / 'jobs.json', jobs)
    write(directory / 'contracts.json', contracts)
    write(directory / 'prepare-failures.json', failures)
    hashes[str(directory / 'jobs.json')] = digest(directory / 'jobs.json')
    hashes[str(directory / 'contracts.json')] = digest(directory / 'contracts.json')
    hashes[str(directory / 'prepare-failures.json')] = digest(directory / 'prepare-failures.json')
    write(directory / 'manifest.json', {'input_hashes': hashes, 'calibration': str(calibration) if calibration else None,
        'shadow_only': True, 'raw_development_cases': sum(len(read(s / 'contracts.json')) for s in sources)})
    return {'jobs': len(jobs), 'prepare_failures': len(failures)}


def report(directory):
    manifest = read(directory / 'manifest.json')
    for path, expected in manifest['input_hashes'].items():
        if digest(Path(path)) != expected:
            raise ValueError('input_hash_drift')
    jobs = {j['id']: j for j in read(directory / 'jobs.json')}
    output = records(directory / 'results.json')
    if set(output) - set(jobs):
        raise ValueError('unknown_result_id')
    controls = {c['id']: c['expected'] for c in read(Path(manifest['calibration']) / 'cases.json')} if manifest['calibration'] else {}
    rows = []
    for c in read(directory / 'contracts.json'):
        row = {'id': c['id'], 'kind': c['kind']}
        result = output.get(c['id'], {})
        try:
            if not result.get('ok'):
                raise ValueError('provider_failed_or_missing')
            if result.get('prompt_sha256') != hashlib.sha256(jobs[c['id']]['prompt'].encode()).hexdigest():
                raise ValueError('result_prompt_hash_mismatch')
            row['binding'] = validate_subject_bound_review(result['response'], c['pack'], c['ledger'], c['draft'], c['cited_ids'], c['admitted_chunks'])
            if c['kind'] == 'manual_control':
                expected = controls[c['id'].split('/', 1)[1]]
                row['expected'] = expected
                row['expected_passed'] = row['binding']['citation_complete_advisory'] == (expected == 'covered')
            else:
                row['unchanged_hard_verifier'] = verify_claim_aware_answer(query=c['question'], answer=c['draft'], citations=c['cited_ids'], admitted_chunks=c['admitted_chunks'])
            row['usage'] = result.get('usage')
        except (ValueError, KeyError, TypeError) as exc:
            row['error_class'] = type(exc).__name__
        rows.append(row)
    write(directory / 'report.json', {'shadow_only': True, 'promoted': False, 'sample_is_acceptance': False,
        'raw_development_cases': manifest['raw_development_cases'],
        'prepared_development_cases': sum(c['kind'] == 'development_draft' for c in read(directory / 'contracts.json')),
        'prepare_failures': read(directory / 'prepare-failures.json'), 'rows': rows})
    return {'rows': len(rows), 'valid_reviews': sum('binding' in r for r in rows),
            'controls_expected_passed': sum(r.get('expected_passed', False) for r in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'report'])
    parser.add_argument('--dir', type=Path, required=True)
    parser.add_argument('--source', type=Path, action='append', default=[])
    parser.add_argument('--calibration', type=Path)
    parser.add_argument('--chunks', type=Path, default=Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'))
    args = parser.parse_args()
    print(json.dumps(prepare(args.dir, args.source, args.calibration, args.chunks) if args.stage == 'prepare' else report(args.dir)))


if __name__ == '__main__':
    main()
