"""Bounded question-drafting contract, deliberately separate from TRAIN admission.

Freezes selected source facts and component assignments. It never certifies the
global semantic denominator, independent evaluation, positives or negatives.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage

SOURCE_ROOT = ROOT / 'data/laws/unified37/v1'
OUT = ROOT / 'reports/all33-luna-draft50-release-v1'
TOKENIZER = Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')


def digest(row):
    return sha_bytes(json.dumps(row, ensure_ascii=False, sort_keys=True).encode())


def validate_contract(seeds, assignments, receipts, queue, ledger):
    errors = []
    if len(seeds) != 50 or len({r['slot_id'] for r in seeds}) != 50 or len({r['unit_id'] for r in seeds}) != 50:
        errors.append('cardinality_or_duplicate')
    protected = {r['instrument'] for r in ledger if r['disposition'] == 'protected_or_relation_protected'}
    by_family = {}
    for row in assignments:
        for family in row['families']:
            if family in by_family:
                errors.append('duplicate_family_assignment:' + family)
            by_family[family] = row
    for r in seeds:
        if r['instrument_id'] in protected:
            errors.append('protected_instrument:' + r['instrument_id'])
        assignment = by_family.get(r['family'], {})
        if r['split'] != 'train' or assignment.get('split') != 'train' or assignment.get('component_id') != r['component_id']:
            errors.append('wrong_split:' + r['slot_id'])
        if r['train_admitted'] or r['runtime_chunk_admitted'] or r['current_law_certified']:
            errors.append('unsupported_admission:' + r['slot_id'])
        if len(r['required_facts']) != 1 or not r['required_facts'][0]['fact'].strip() or r['required_facts'][0]['quote'] not in r['evidence_text']:
            errors.append('missing_fact_or_quote:' + r['slot_id'])
        if sha_bytes(r['evidence_text'].encode()) != r['evidence_sha256']:
            errors.append('evidence_changed:' + r['slot_id'])
    reviews = {r['pair_id']: r for r in receipts}
    if len(reviews) != len(receipts) or set(reviews) != {r['pair_id'] for r in queue}:
        errors.append('review_queue_identity')
    for pair in queue:
        receipt = reviews.get(pair['pair_id'], {})
        if receipt.get('pair_sha256') != digest(pair) or receipt.get('verdict') != 'DISTINCT_SCOPED_FACTS' or not receipt.get('reason'):
            errors.append('missing_or_stale_semantic_review:' + pair['pair_id'])
    return errors


def validate_outputs(rows, seeds, tokenizer):
    """Shape/token gate only. Successful output still needs semantic admission."""
    errors = []
    expected = {r['slot_id']: r for r in seeds}
    if len(rows) != len(expected) or len({r.get('slot_id') for r in rows}) != len(rows) or {r.get('slot_id') for r in rows} != set(expected):
        errors.append('missing_extra_or_duplicate_output')
    for row in rows:
        if set(row) != {'slot_id', 'seed_sha256', 'question', 'expected_answer'}:
            errors.append('worker_changed_contract_fields')
        seed = expected.get(row.get('slot_id'))
        if not seed:
            continue
        if row.get('seed_sha256') != digest(seed):
            errors.append('seed_binding_changed')
        q = row.get('question', '')
        if not isinstance(q, str) or not q.strip() or not isinstance(row.get('expected_answer'), str) or not row.get('expected_answer', '').strip():
            errors.append('empty_question_or_answer')
            continue
        if len(tokenizer.encode(q, add_special_tokens=False).ids) > seed['query_token_budget'] or len(tokenizer.encode(q, seed['evidence_text']).ids) > seed['pair_max_length']:
            errors.append('query_or_pair_token_overflow')
    return errors


def prepare():
    seeds_path = ROOT / 'reports/all33-authoring-fact-seeds-v2/fact-seeds.jsonl'
    split_path = ROOT / 'reports/all33-lineage-repaired-split-v2/component-split.jsonl'
    ledger_path = ROOT / 'reports/train33-eligibility-ledger-v4/instrument-ledger.json'
    review_path = ROOT / 'reports/all33-authoring-review-receipts-v1/receipts.jsonl'
    queue_path = ROOT / 'reports/all33-authoring-novelty-v2/manual-review-queue.jsonl'
    audit_path = ROOT / 'reports/all33-lineage-repaired-split-v2/split-audit.json'
    seeds, assignments = load_jsonl(seeds_path), load_jsonl(split_path)
    ledger = json.loads(ledger_path.read_text(encoding='utf-8-sig'))
    receipts, queue = load_jsonl(review_path), load_jsonl(queue_path)
    protected = {r['instrument'] for r in ledger if r['disposition'] == 'protected_or_relation_protected'}
    # Freeze a derivative, never rewrite the global proposal. Protected documents
    # and any component connected to them cannot be used by the draft worker.
    for row in assignments:
        if protected.intersection(row['instruments']):
            row['split'] = 'quarantine'
            row['bounded_freeze_reason'] = 'carry_forward_relation_protected_document'
        row['status'] = 'frozen_for_bounded_draft_only'
    errors = validate_contract(seeds, assignments, receipts, queue, ledger)
    audit = json.loads(audit_path.read_text(encoding='utf-8'))
    if audit['baseline_lineage_overlap_after_repair']:
        errors.append('baseline_training_leakage')
    if errors:
        raise ValueError(errors)
    policy = {
        'scope': 'AUTHOR_DRAFTS_ONLY', 'slots': 50, 'source_relative_only': True,
        'train_admission_authorized': False, 'model_training_authorized': False,
        'global_coverage_certified': False, 'blind_evaluation_certified': False,
        'old_gold_status': 'historical_observed_regression_only_for_this_revision',
        'worker_allowed_fields': ['slot_id', 'seed_sha256', 'question', 'expected_answer'],
        'semantic_review': 'root self-review of source scopes and nearest-neighbor queue, not independent exhaustive certification',
        'after_worker': ['source/runtime exact alignment', 'question and positive semantic review', 'independent zero-fact negative review', 'full split and protected-scope admission gates'],
    }
    job = [{'slot_id': r['slot_id'], 'seed_sha256': digest(r), 'instrument_id': r['instrument_id'],
            'heading_context': r['heading_context'], 'required_facts': r['required_facts'], 'evidence_text': r['evidence_text'],
            'source_pages': r['source_pages'], 'source_pdf_bindings': r['source_pdf_bindings'],
            'query_token_budget': r['query_token_budget'], 'pair_max_length': r['pair_max_length']} for r in seeds]
    write_stage(OUT, {'fact-seeds.jsonl': seeds, 'component-split.jsonl': assignments,
                     'semantic-review-receipts.jsonl': receipts, 'review-queue.jsonl': queue,
                     'protected-ledger.json': ledger, 'worker-job.jsonl': job, 'policy.json': policy,
                     'summary.json': {'gate': 'READY_FOR_LUNA_DRAFT50', 'draft_slots': 50,
                         'instruments': len({r['instrument_id'] for r in seeds}), 'new_questions': 0,
                         'train_admissions': 0, 'provider_calls': 0, 'reviewed_neighbor_pairs': len(receipts),
                         'scope': 'bounded draft authoring; global all33 preflight remains STOP'}},
                schema='luna-bounded-draft50-release-v1', inputs=[seeds_path, split_path, ledger_path,
                    review_path, queue_path, audit_path, TOKENIZER, Path(__file__)], passed=True)


def verify(folder=OUT):
    errors = []
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8-sig'))
    for row in manifest['files']:
        path = folder / row['path']
        if not path.is_file() or sha_bytes(path.read_bytes()) != row['sha256']:
            errors.append('release_hash:' + row['path'])
    for row in manifest['inputs']:
        path = Path(row['path'])
        if not path.is_file() or sha_bytes(path.read_bytes()) != row['sha256']:
            errors.append('input_hash:' + row['path'])
    if errors:
        return errors
    seeds = load_jsonl(folder / 'fact-seeds.jsonl')
    assignments = load_jsonl(folder / 'component-split.jsonl')
    errors += validate_contract(seeds, assignments, load_jsonl(folder / 'semantic-review-receipts.jsonl'),
                                load_jsonl(folder / 'review-queue.jsonl'), json.loads((folder / 'protected-ledger.json').read_text(encoding='utf-8')))
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_truncation()
    for r in seeds:
        raw = (SOURCE_ROOT / r['source_md']).read_bytes()
        text = raw.decode('utf-8-sig')
        span = text[r['source_char_start']:r['source_char_end']]
        if sha_bytes(raw) != r['source_sha256'] or sha_bytes(span.encode()) != r['source_raw_quote_sha256'] or normalized(span) != r['required_facts'][0]['quote']:
            errors.append('exact_source_binding:' + r['slot_id'])
        for pdf in r['source_pdf_bindings']:
            if sha_bytes((SOURCE_ROOT / pdf['path']).read_bytes()) != pdf['sha256'] or any(p < 1 or p > pdf['page_count'] for p in r['source_pages']):
                errors.append('pdf_hash_or_page:' + r['slot_id'])
        if len(tokenizer.encode('', r['evidence_text']).ids) + r['query_token_budget'] > r['pair_max_length']:
            errors.append('evidence_budget:' + r['slot_id'])
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true')
    parser.add_argument('--check-output', type=Path)
    args = parser.parse_args()
    if args.prepare:
        prepare()
    errors = verify()
    if args.check_output and not errors:
        tokenizer = Tokenizer.from_file(str(TOKENIZER)); tokenizer.no_truncation()
        errors += validate_outputs(load_jsonl(args.check_output), load_jsonl(OUT / 'fact-seeds.jsonl'), tokenizer)
    print(json.dumps({'gate': 'STOP' if errors else ('DRAFT_SHAPE_PASS_SEMANTIC_REVIEW_REQUIRED' if args.check_output else 'READY_FOR_LUNA_DRAFT50'),
                      'errors': errors, 'train_admitted': False}, indent=2))
    raise SystemExit(2 if errors else 0)


if __name__ == '__main__':
    main()
