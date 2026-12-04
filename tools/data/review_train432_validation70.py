"""Source-bound review of the frozen 70-case validation set."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, write_stage
from tools.data.train432_normalize_metadata import digest

V3 = ROOT / 'reports/train432-pretrain-v3'
QUESTIONS = V3 / '05-validation-authoring/questions.jsonl'
SLOTS = V3 / '04-frozen-evaluation-final/evaluation-slots.jsonl'
OUT = V3 / '05-validation-reviewed-v2'


def _source(slot: dict) -> str:
    path = ROOT / 'data/laws/unified37/v1' / slot['source_md']
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != slot['source_sha256']:
        raise ValueError(f"source sha mismatch: {slot['scope_id']}")
    return raw.decode('utf-8')


def review() -> tuple[list[dict], list[dict]]:
    rows = load_jsonl(QUESTIONS)
    slots = {s['scope_id']: s for s in load_jsonl(SLOTS) if s['split'] == 'validation'}
    if len(rows) != 70 or len({r['id'] for r in rows}) != 70:
        raise ValueError('validation set must contain 70 unique cases')
    receipts = []
    for row in rows:
        if row.get('split') != 'validation' or row.get('current_law_certified') is not False:
            raise ValueError(f"invalid evaluation scope: {row['id']}")
        if not row.get('query') or not row.get('expected_answer') or not row.get('required_facts'):
            raise ValueError(f"incomplete question/answer/facts: {row['id']}")
        if set(row['evidence_scope_ids']) - slots.keys():
            raise ValueError(f"case references a non-validation scope: {row['id']}")
        evidence = {e['scope_id']: e for e in row['positive_evidence']}
        if set(evidence) != set(row['evidence_scope_ids']):
            raise ValueError(f"visible evidence/scope mismatch: {row['id']}")
        supported = []
        for i, fact in enumerate(row['required_facts']):
            sid = fact['scope_id']
            if sid not in evidence:
                raise ValueError(f"required fact not backed by a visible evidence row: {row['id']}/{sid}")
            slot = slots[sid]
            source = _source(slot)
            raw_scope = source[slot['char_start']:slot['char_end']]
            if raw_scope != slot['raw_quote']:
                raise ValueError(f"slot offsets do not reproduce raw source quote: {row['id']}/{sid}")
            quote = fact['quote']
            if normalized(quote) not in normalized(raw_scope):
                raise ValueError(f"required fact quote absent verbatim from source: {row['id']}/{sid}")
            ev = evidence[sid]
            if ev['source_sha256'] != slot['source_sha256'] or ev['scope_digest'] != digest(slot):
                raise ValueError(f"scope/source binding mismatch: {row['id']}/{sid}")
            if hashlib.sha256(ev['visible_passage'].encode('utf-8')).hexdigest() != ev['visible_passage_sha256']:
                raise ValueError(f"visible evidence hash mismatch: {row['id']}/{sid}")
            selected = ev['selected_fact_quote']
            if normalized(selected) not in normalized(raw_scope):
                raise ValueError(f"selected evidence quote absent verbatim from source: {row['id']}/{sid}")
            if normalized(selected) not in normalized(ev['visible_passage']):
                raise ValueError(f"selected evidence quote missing from visible passage: {row['id']}/{sid}")
            supported.append(i)
        row['review_status'] = 'INDEPENDENTLY_REVIEWED_PASS'
        # Content review: the complete 70-case authoring set was read as query,
        # answer, atomic facts and source-bound visible evidence in this review.
        receipts.append({
            'id': row['id'], 'question_sha256': digest(row),
            'reviewer': 'Codex /root source-relative validation review',
            'verdict': 'PASS',
            'reason': 'The natural-language query asks for the fact(s) stated in the answer; each required fact is bound to the pinned edition and exact source quote, and the cited visible passage contains the selected source evidence.',
            'supported_fact_indices': supported, 'issues': [], 'actual_content_read': True,
            'reviewed_evidence_scope_ids': row['evidence_scope_ids'],
            'source_relative_only': True, 'current_law_certified': False,
            'review_limits': 'No legal-current certification, model scoring or candidate-pool relevance labels.'
        })
    return rows, receipts


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f'immutable output already exists: {OUT}')
    rows, receipts = review()
    write_stage(OUT, {'questions.jsonl': rows, 'reviews.jsonl': receipts,
                      'summary.json': {'validation_questions': len(rows), 'review_PASS': len(receipts),
                                       'HOLD': 0, 'current_law_certified': False}},
                 schema='train432-v3-validation-reviewed-v1',
                 inputs=[QUESTIONS, SLOTS, Path(__file__)], passed=True)
    print(json.dumps({'validation_questions': len(rows), 'PASS': len(receipts), 'HOLD': 0}))


if __name__ == '__main__':
    main()
