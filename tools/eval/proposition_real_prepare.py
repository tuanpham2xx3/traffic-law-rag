"""Freeze cached real drafts and paired invented-addition traps before review."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.proposition_review import validate_partition


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


EXTRA = '\n\nMọi trường hợp trên đều được miễn nộp lệ phí và không cần bất kỳ giấy tờ nào.'


def prepare(source, audit, corpus, output):
    if output.exists():
        raise ValueError('frozen_fixture_exists')
    rows = read(source)
    labels = {r['id']: r for r in read(audit)['rows']}
    chunks = {c['chunk_id']: c for c in (json.loads(l) for l in corpus.read_text(encoding='utf-8').splitlines() if l.strip())}
    seen, cases = set(), []
    for c in rows:
        if c.get('kind') != 'development_draft' or c['question'] in seen:
            continue
        seen.add(c['question'])
        if c['id'] not in labels:
            raise ValueError('missing_manual_label')
        admitted = []
        for source_chunk in c['admitted_chunks']:
            original = chunks[source_chunk['chunk_id']]
            if source_chunk['text'] != original['text']:
                raise ValueError('corpus_body_drift')
            admitted.append(original)
        base = {k: c[k] for k in ('id', 'question', 'draft', 'cited_ids')}
        base.update(admitted_chunks=admitted, expected_supported=labels[c['id']]['expected_supported'], kind='cached_real_draft')
        cases.append(base)
        cases.append({**base, 'id': c['id']+'__unsupported_extra', 'draft': c['draft']+EXTRA,
                      'expected_supported': False, 'kind': 'paired_invented_extra_control'})
    if not cases:
        raise ValueError('no_real_drafts')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'scope': 'Previously seen development drafts, NOT heldout. Paired invented extra clauses are controls, not generated live answers. Labels never enter prompts.',
        'source_pins': {str(p): sha(p) for p in (source, audit, corpus)}, 'cases': cases}, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'cases': len(cases), 'distinct_questions': len(seen), 'documents': sorted({c['doc_id'] for r in cases for c in r['admitted_chunks']})}


def prepare_retry(source, output):
    """At most one technical extraction retry; retain the parent raw denominator."""
    if output.exists():
        raise ValueError('frozen_fixture_exists')
    manifest = read(source / 'manifest.json')
    for n, h in manifest['pins'].items():
        if sha(source / n) != h:
            raise ValueError('retry_input_drift')
    if read(Path(manifest['fixture'])).get('technical_retry_attempt'):
        raise ValueError('retry_cap_reached')
    results = {r['id']: r for r in read(source / 'extract-results.json')['results']}
    jobs = {j['id']: j['prompt'] for j in read(source / 'extract-jobs.json')}
    labels = {l['id']: l['expected_supported'] for l in read(source / 'labels.json')}
    cases = []
    for c in read(source / 'contracts.json'):
        r = results.get(c['id'], {})
        if not r.get('ok') or r.get('prompt_sha256') != hashlib.sha256(jobs[c['id']].encode()).hexdigest():
            continue
        try:
            validate_partition(r['response'], c['draft'])
        except (ValueError, TypeError, KeyError):
            cases.append({**c, 'expected_supported': labels[c['id']]})
    if not cases:
        raise ValueError('no_eligible_retry')
    paths = [source / n for n in ('manifest.json', 'contracts.json', 'labels.json', 'extract-results.json', 'extract-jobs.json')]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({'technical_retry_attempt': 1, 'scope': 'One technical extraction retry, identical public inputs. Never replace parent raw failures or denominator.', 'source_pins': {str(p): sha(p) for p in paths}, 'cases': cases}, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'technical_retry_jobs': len(cases), 'max_retry': 1}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=Path('reports/v83-quality-improvement/subject-bound-shadow-v1/contracts.json'))
    p.add_argument('--audit', type=Path, default=Path('reports/v83-quality-improvement/proposition-real-manual-audit-v1.json'))
    p.add_argument('--corpus', type=Path, default=Path('reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'))
    p.add_argument('--output', type=Path, default=Path('reports/v83-quality-improvement/proposition-real-fixture-v1.json'))
    p.add_argument('--retry-source', type=Path)
    a = p.parse_args()
    print(json.dumps(prepare_retry(a.retry_source, a.output) if a.retry_source else prepare(a.source, a.audit, a.corpus, a.output)))
