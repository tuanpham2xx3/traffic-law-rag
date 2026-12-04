"""Frozen source-relation controls and matched shadow drafts; no live deployment."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.source_relation_obligations import (
    relation_catalogue, relation_review_prompt, validate_relation_review,
    augment_support_pack, relation_synthesis_prompt, citation_obligation_report,
)
from traffic_rag.runtime.semantic_coverage import verified_support_pack, synthesis_prompt


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(root, name, data):
    (root / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def prepare(root, candidate, original):
    if root.exists():
        raise ValueError('directory_already_used')
    raw = (candidate / 'corpus_v1_chunks.candidate.jsonl').read_bytes()
    correction = read(candidate / 'correction_manifest.json')
    digest = hashlib.sha256(raw).hexdigest()
    if digest != correction['candidate_corpus_sha256']:
        raise ValueError('candidate_corpus_drift')
    corpus_rows = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    by_id = {c['chunk_id']: c for c in corpus_rows}
    if len(by_id) != len(corpus_rows):
        raise ValueError('duplicate_corpus_id')
    closure = read(candidate / 'reference-closure.json')
    if closure['input_hashes']['corpus'] != digest:
        raise ValueError('closure_corpus_drift')
    chunks = [by_id[n['chunk_id']] for n in closure['nodes']]
    for n in closure['nodes']:
        if 'sha256:' + hashlib.sha256(by_id[n['chunk_id']]['text'].encode()).hexdigest() != n['source_body_sha256']:
            raise ValueError('closure_node_drift')
    catalogue = relation_catalogue(chunks, closure['seed_ids'])
    original_pack = read(original / 'packs.json')[0]
    question = read(original / 'questions.json')[0]
    if original_pack['case_id'] != question['id']:
        raise ValueError('cached_question_pack_mismatch')
    assessor = read(original / 'assessor-results.json')['results'][0]
    if not assessor['ok'] or assessor['id'] != original_pack['id']:
        raise ValueError('cached_assessor_unavailable')
    support = verified_support_pack(assessor['response'], original_pack['plan'], chunks)
    # Freeze manual expectations before any model output. Source-derived controls
    # are not Gold and never enter review prompts as labels.
    prefix = 'TT-65-2024-BCA::dieu_6::'
    a = prefix + 'khoan_3::diem_a::0022'
    e = prefix + 'khoan_3::diem_e::0027'
    four = prefix + 'khoan_4::0060'
    ba = prefix + 'khoan_5::diem_a::0028'
    bb = prefix + 'khoan_5::diem_b::0029'
    specs = [
        ('a1_theory_duration', 'Bài kiểm tra lý thuyết hạng A1 có thời gian bao lâu?', []),
        ('d1_theory_threshold', 'Bài kiểm tra lý thuyết hạng D1 cần đạt bao nhiêu điểm?', []),
        ('simulation_threshold', 'Bài kiểm tra kiến thức theo mô phỏng đạt yêu cầu ở bao nhiêu điểm?', []),
        ('a1_full_recovery', 'Người có giấy phép lái xe mô tô hạng A1 bị trừ hết điểm phải đạt nội dung kiểm tra nào để phục hồi điểm?',
         [{'source_id': ba, 'target_ids': [a]}]),
        ('d1_full_recovery', 'Người có giấy phép lái xe ô tô hạng D1 bị trừ hết điểm phải đạt những nội dung kiểm tra nào để phục hồi điểm?',
         [{'source_id': bb, 'target_ids': [e, four]}]),
    ]
    contracts = [{'id': 'development', 'question': question['question'], 'plan': original_pack['plan'],
                  'kind': 'development', 'case_id': question['id'], 'support_pack': support}]
    labels = []
    for cid, text, expected in specs:
        plan = {'aspects': [{'id': 'a1', 'source_span': text, 'role': 'người dự kiểm tra', 'query': text}]}
        contracts.append({'id': cid, 'question': text, 'plan': plan, 'kind': 'manual_control'})
        labels.append({'id': cid, 'expected_relations': expected})
    jobs = [{'id': c['id'], 'prompt': relation_review_prompt(c['question'], c['plan'], chunks, catalogue)}
            for c in contracts]
    root.mkdir(parents=True)
    for name, data in [('contracts.json', contracts), ('control-labels.json', labels),
                       ('sources.json', chunks), ('catalogue.json', catalogue), ('jobs.json', jobs)]:
        write(root, name, data)
    pins = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in
            ('contracts.json', 'control-labels.json', 'sources.json', 'catalogue.json', 'jobs.json')}
    write(root, 'manifest.json', {'shadow_only': True, 'promoted': False, 'candidate_corpus_sha256': digest,
          'pins': pins, 'original_assessor_reused': True, 'not_unseen_holdout': True,
          'cached_assessor_sha256': hashlib.sha256((original / 'assessor-results.json').read_bytes()).hexdigest()})
    print(json.dumps({'review_jobs': len(jobs), 'controls': len(labels)}))


def pinned(root):
    for name, digest in read(root / 'manifest.json')['pins'].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError('frozen_input_drift')


def review_report(root):
    pinned(root)
    if any((root / name).exists() for name in ('review-report.json', 'draft-jobs.json', 'draft-contracts.json', 'draft-pins.json')):
        raise ValueError('draft_contracts_already_frozen')
    chunks, catalogue = read(root / 'sources.json'), read(root / 'catalogue.json')
    contracts = read(root / 'contracts.json')
    records = read(root / 'results.json')['results']
    known = {c['id'] for c in contracts}
    if len({r['id'] for r in records}) != len(records) or any(r['id'] not in known for r in records):
        raise ValueError('duplicate_or_unknown_result')
    results = {r['id']: r for r in records}
    prompts = {j['id']: j['prompt'] for j in read(root / 'jobs.json')}
    expected = {l['id']: l['expected_relations'] for l in read(root / 'control-labels.json')}
    rows, jobs, draft_contracts = [], [], []
    for c in contracts:
        r = results.get(c['id'], {})
        row = {'id': c['id'], 'kind': c['kind'], 'usage': r.get('usage'), 'elapsed_ms': r.get('elapsed_ms')}
        try:
            if not r.get('ok'):
                raise ValueError('provider_or_missing_result')
            if r.get('prompt_sha256') != hashlib.sha256(prompts[c['id']].encode()).hexdigest():
                raise ValueError('prompt_drift')
            checked = validate_relation_review(r.get('response'), c['plan'], chunks, catalogue)
            row['checked'] = checked
            if c['kind'] == 'manual_control':
                by_relation = {x['relation_id']: x for x in catalogue['relations']}
                observed = [{'source_id': by_relation[s['relation_id']]['source_id'], 'target_ids': sorted(s['target_ids'])}
                            for a in checked['aspects'] for s in a['relations']]
                key = lambda x: (x['source_id'], tuple(sorted(x['target_ids'])))
                row['expected_matched'] = sorted(observed, key=key) == sorted(expected[c['id']], key=key)
            else:
                augmented = augment_support_pack(c['support_pack'], checked, chunks, catalogue)
                row['citation_obligations'] = augmented['citation_obligations']
                # Three paired runs, same source pool and model settings. Planner/
                # assessor are cached in BOTH arms; extra relation review counted.
                for arm, pack in [('baseline', c['support_pack']), ('candidate', augmented)]:
                    for repeat in range(3):
                        jid = f'{arm}-{repeat + 1}'
                        prompt = synthesis_prompt(c['question'], pack) if arm == 'baseline' else relation_synthesis_prompt(c['question'], pack)
                        jobs.append({'id': jid, 'prompt': prompt})
                        draft_contracts.append({'id': jid, 'case_id': c['case_id'], 'question': c['question'],
                                                'arm': arm, 'pack': pack})
        except ValueError as exc:
            row['error_class'] = str(exc)
        rows.append(row)
    write(root, 'review-report.json', {'shadow_only': True, 'rows': rows})
    write(root, 'draft-jobs.json', jobs)
    write(root, 'draft-contracts.json', draft_contracts)
    write(root, 'draft-pins.json', {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                   for name in ('draft-jobs.json', 'draft-contracts.json')})
    print(json.dumps({'valid_reviews': sum('checked' in r for r in rows), 'draft_jobs': len(jobs)}))


def draft_report(root):
    pinned(root)
    if (root / 'draft-report.json').exists():
        raise ValueError('draft_report_already_frozen')
    from traffic_rag.runtime.gemini import validate_structured_response, GeminiRuntimeError
    from traffic_rag.runtime.legal_candidate_verifier import verify_claim_aware_answer
    from traffic_eval.gold_v2.core import load_cases, evaluate_answer
    for name, digest in read(root / 'draft-pins.json').items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError('draft_input_drift')
    gold = {c['id']: c for split in ('dev', 'validation') for c in load_cases([Path('evals/gold') / f'{split}.yaml'])}
    records = read(root / 'draft-results.json')['results']
    jobs = {j['id']: j['prompt'] for j in read(root / 'draft-jobs.json')}
    if len({r['id'] for r in records}) != len(records) or any(r['id'] not in jobs for r in records):
        raise ValueError('duplicate_or_unknown_draft')
    results = {r['id']: r for r in records}
    chunks = read(root / 'sources.json')
    rows = []
    for c in read(root / 'draft-contracts.json'):
        r = results.get(c['id'], {})
        row = {'id': c['id'], 'arm': c['arm'], 'usage': r.get('usage'), 'elapsed_ms': r.get('elapsed_ms')}
        try:
            if not r.get('ok'):
                raise ValueError('provider_or_missing_result')
            if r.get('prompt_sha256') != hashlib.sha256(jobs[c['id']].encode()).hexdigest():
                raise ValueError('prompt_drift')
            draft = validate_structured_response(r.get('response'))
            ids = {s['chunk_id'] for a in c['pack']['aspects'] for s in a['extractive_supports']}
            admitted = [s for s in chunks if s['chunk_id'] in ids]
            row['draft'] = draft
            row['relation_citations'] = citation_obligation_report(c['pack'], draft['citations'])
            row['old_hard_verifier'] = verify_claim_aware_answer(query=c['question'], answer=draft['answer'],
                                               citations=draft['citations'], admitted_chunks=admitted)
            row['legacy_gold_metrics'] = evaluate_answer(gold[c['case_id']], draft['answer'],
                                                        citations=draft['citations'], refused=False)
        except (ValueError, GeminiRuntimeError) as exc:
            row['error_class'] = exc.error_class if isinstance(exc, GeminiRuntimeError) else str(exc)
        rows.append(row)
    write(root, 'draft-report.json', {'shadow_only': True, 'promoted': False, 'not_unseen_holdout': True, 'rows': rows})
    print(json.dumps({'drafts': len(rows), 'hard_passed': sum(r.get('old_hard_verifier', {}).get('verdict') == 'passed' for r in rows)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'review-report', 'draft-report'])
    parser.add_argument('--dir', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, default=Path('reports/v83-quality-improvement/tt65-heading-candidate-v1'))
    parser.add_argument('--original', type=Path, default=Path('reports/v83-quality-improvement/tt65-relation-shadow-v1'))
    args = parser.parse_args()
    if args.stage == 'prepare':
        prepare(args.dir, args.candidate, args.original)
    elif args.stage == 'review-report':
        review_report(args.dir)
    else:
        draft_report(args.dir)
