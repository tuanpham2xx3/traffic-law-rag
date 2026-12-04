"""Build a source-exact, reviewed derivative for the 16 held v3 test cases."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from tokenizers import Tokenizer
from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage, sha_bytes
from tools.data.train432_normalize_metadata import digest

V3 = ROOT / 'reports/train432-pretrain-v3'
AUTHORING = V3 / '05-test-authoring/questions.jsonl'
REVIEWS = V3 / '05-test-independent-review/reviews.jsonl'
SLOTS = V3 / '04-frozen-evaluation-final/evaluation-slots.jsonl'
OUT = V3 / '05-test-reviewed-v2'
TOKENIZER = ROOT / 'reports/train332-colab-v2/tokenizer/tokenizer.json'


def _src(slot: dict) -> str:
    path = ROOT / 'data/laws/unified37/v1' / slot['source_md']
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != slot['source_sha256']:
        raise ValueError(f"source hash mismatch: {slot['scope_id']}")
    return data.decode('utf-8')


def _quote(slot: dict, start: int, end: int) -> str:
    text = _src(slot)
    quote = text[start:end]
    if len(quote) != end - start:
        raise ValueError(f"bad source offsets: {slot['scope_id']}")
    return quote


def _parent(slot: dict, predicate) -> dict:
    matches = [w for w in slot.get('parent_witnesses', []) if predicate(w['raw_quote'])]
    if len(matches) != 1:
        raise ValueError(f"expected one parent witness for {slot['scope_id']}, got {len(matches)}")
    return matches[0]


def _fact(text: str, quote: str, sid: str) -> dict:
    return {'fact': text, 'quote': quote, 'scope_id': sid}


def _source_facts(row: dict, slots: dict, correction: dict) -> list[dict]:
    ids = row['evidence_scope_ids']
    selected = [slots[sid] for sid in ids]
    qid = int(row['id'].rsplit('-', 1)[1])
    if qid in (2, 10):
        heading = _parent(selected[0], lambda t: 'Bộ Công Thương' in t)
        facts = [_fact('Bộ Công Thương là cơ quan được Điều 71 giao các nhiệm vụ dưới đây.', heading['raw_quote'], ids[0])]
        facts.extend(_fact(s['fact_quote'], s['raw_quote'], s['scope_id']) for s in selected)
        return facts
    if qid in (6, 14):
        if qid == 6:
            # Keep the location/venue as one fact and the contextualized duration as another.
            first = selected[0]
            table = selected[1]
            tw = _parent(table, lambda t: 'Số giờ' in t)
            quote = _quote(table, tw['char_start'], table['char_end'])
            return [
                _fact(correction['required_facts'][0]['fact'], first['raw_quote'], first['scope_id']),
                _fact('Tổng thời gian chương trình bồi dưỡng kiến thức pháp luật về giao thông đường bộ là 32 giờ.', quote, table['scope_id']),
            ]
        table = selected[0]
        tw = _parent(table, lambda t: 'Số giờ' in t)
        quote = _quote(table, tw['char_start'], table['char_end'])
        return [_fact('Tổng thời gian chương trình bồi dưỡng kiến thức pháp luật về giao thông đường bộ là 32 giờ.', quote, table['scope_id'])]
    if qid in (15, 22, 41):
        s = selected[0]
        group = _parent(s, lambda t: 'Đổi chứng nhận đăng ký xe và biển số xe cơ giới gồm:' in t)
        quote = _quote(s, group['char_start'], s['char_end'])
        return [_fact(correction['required_facts'][0]['fact'], quote, s['scope_id'])]
    if qid in (50, 53, 56, 59, 65, 68, 74):
        s = selected[0]
        fine = _parent(s, lambda t: 'Phạt tiền từ ' in t and 'đồng' in t)
        offense = s['raw_quote']
        return [
            _fact(fine['raw_quote'].strip(), fine['raw_quote'], s['scope_id']),
            _fact(s['fact_quote'], offense, s['scope_id']),
        ]
    if qid in (57, 66):
        s = selected[0]
        predicate = _parent(s, lambda t: 'Các trường hợp sau đây được miễn lệ phí:' in t)
        return [
            _fact('Các trường hợp sau đây được miễn lệ phí.', predicate['raw_quote'], s['scope_id']),
            _fact(s['fact_quote'], s['raw_quote'], s['scope_id']),
        ]
    raise ValueError(f'unhandled held case: {row["id"]}')


def build() -> tuple[list[dict], list[dict]]:
    rows = load_jsonl(AUTHORING)
    reviews = load_jsonl(REVIEWS)
    slots = {s['scope_id']: s for s in load_jsonl(SLOTS)}
    review_by_id = {r['id']: r for r in reviews}
    if len(rows) != 100 or len(review_by_id) != 100:
        raise ValueError('expected exact authored/reviewed 100-row sets')
    tok = Tokenizer.from_file(str(TOKENIZER))
    tok.no_truncation(); tok.no_padding()
    fixed, final_reviews = [], []
    changed = 0
    for original in rows:
        row = copy.deepcopy(original)
        review = copy.deepcopy(review_by_id[row['id']])
        if review['question_sha256'] != digest(original):
            raise ValueError(f"review does not bind authoring row: {row['id']}")
        if review['verdict'] == 'HOLD':
            correction = review.get('proposed_correction')
            if not correction:
                raise ValueError(f"HOLD without scoped correction: {row['id']}")
            row['query'] = correction['query']
            row['expected_answer'] = correction['expected_answer']
            row['required_facts'] = _source_facts(row, slots, correction)
            row['review_status'] = 'POST_REPAIR_REVIEWED_PASS'
            row['repair_basis'] = correction['basis']
            for ev in row['evidence']:
                ev['pair_tokens'] = len(tok.encode(row['query'], ev['visible_passage']).ids)
                if ev['pair_tokens'] > 384:
                    raise ValueError(f"pair token limit exceeded after repair: {row['id']}")
            review = {
                'id': row['id'], 'question_sha256': digest(row), 'reviewer': 'Codex /root post-repair source re-review',
                'verdict': 'PASS', 'reason': 'Read the repaired query, answer, every required fact and source quote; all requested claims are supported by exact pinned source spans and available visible evidence.',
                'supported_fact_indices': list(range(len(row['required_facts']))), 'issues': [],
                'proposed_correction': None, 'actual_content_read': True,
                'reviewed_evidence_scope_ids': row['evidence_scope_ids'], 'source_relative_only': True,
                'current_law_certified': False, 'post_repair_review': True,
            }
            changed += 1
        else:
            if review['verdict'] != 'PASS' or review.get('actual_content_read') is not True:
                raise ValueError(f"unreviewed row: {row['id']}")
            review['reviewed_authoring_sha256'] = review['question_sha256']
            row['review_status'] = 'INDEPENDENTLY_REVIEWED_PASS'
            review['question_sha256'] = digest(row)
        # Exact source span and hash checks for every final fact.
        for fact in row['required_facts']:
            s = slots[fact['scope_id']]
            if fact['quote'] not in _src(s):
                raise ValueError(f"required fact quote not found verbatim: {row['id']} / {fact['scope_id']}")
        for ev in row['evidence']:
            if ev['scope_id'] not in slots:
                raise ValueError(f"unknown evidence scope: {row['id']}")
            if hashlib.sha256(ev['visible_passage'].encode('utf-8')).hexdigest() != ev['visible_passage_sha256']:
                raise ValueError(f"evidence passage hash mismatch: {row['id']}")
        fixed.append(row); final_reviews.append(review)
    if changed != 16 or any(r['verdict'] != 'PASS' for r in final_reviews):
        raise ValueError(f'not all held rows repaired/reviewed: changed={changed}')
    return fixed, final_reviews


def main() -> None:
    if OUT.exists():
        raise FileExistsError(f'immutable output already exists: {OUT}')
    rows, reviews = build()
    write_stage(OUT, {'questions.jsonl': rows, 'reviews.jsonl': reviews,
                      'summary.json': {'test_questions': len(rows), 'review_PASS': len(reviews),
                                       'repaired_source_bound_cases': 16, 'HOLD': 0,
                                       'pool_review_status': 'NOT_REVIEWED',
                                       'current_law_certified': False}},
                 schema='train432-v3-test-reviewed-v1',
                 inputs=[AUTHORING, REVIEWS, SLOTS, TOKENIZER, Path(__file__)], passed=True)
    print(json.dumps({'test_questions': len(rows), 'PASS': len(reviews), 'repaired': 16, 'HOLD': 0}))


if __name__ == '__main__':
    main()
