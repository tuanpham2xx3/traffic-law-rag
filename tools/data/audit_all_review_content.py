"""Review all displayed pairs; Gemini advises on hunks, deterministic gates decide suppression."""
import concurrent.futures
import hashlib
import json
import re
from collections import Counter

from tools.data import pilot_synthetic_questions as api
from tools.data.run_amendment_final_review import BASE, load
from tools.data.amendment_review_columns import tvpl_panel
from tools.data.amendment_content_diff import content_diff

OUT = BASE / 'content-audit-v1'


def main():
    OUT.mkdir(exist_ok=True)
    api.ROOT = OUT
    api.MODEL = 'ag/gemini-3.8-flash-medium'
    rows = []
    jobs = {}
    for group in load(BASE / 'final-acceptance-v10/review-items.json'):
        for item in group['items']:
            packet = item['packet']
            web, note = tvpl_panel(packet)
            result = content_diff(packet['comparison_text'], web,
                aligned=packet.get('kind') == 'target_edition_difference', allow_context=True)
            record = {'id': packet['id'], 'document': packet['document'], 'provision': packet['provision'],
                'ocr_sha256': hashlib.sha256(packet['comparison_text'].encode()).hexdigest(),
                'tvpl_sha256': hashlib.sha256(web.encode()).hexdigest(), 'result': result,
                'disposition': 'keep_blocked_alignment_or_payload' if result['status'] == 'unaligned' else result['status']}
            rows.append(record)
            if result['hunks']:
                key = hashlib.sha256(json.dumps(result['hunks'], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                record['review_key'] = key
                jobs[key] = {'id': key, 'document': packet['document'], 'provision': packet['provision'],
                    'hunks': result['hunks'][:30], 'hunks_truncated': len(result['hunks']) > 30}
    batches = [list(jobs.values())[i:i+6] for i in range(0, len(jobs), 6)]
    if len(batches) > 20:
        raise RuntimeError('STOP_BUDGET_BEFORE_SEND')
    (OUT / 'packets.json').write_text(json.dumps({'all_pair_records': rows, 'worker_packets': list(jobs.values()),
        'request_limit': 20, 'concurrency': 2, 'advisory_only': True}, ensure_ascii=False, indent=2), encoding='utf8')
    def run(pair):
        index, batch = pair
        name = f'batch-{index:02d}'
        prompt = ('Classify differences ONLY using supplied exact OCR/TVPL hunks and context. JSON reviews: '
            'id, classification cosmetic|content_change|scope_mismatch|uncertain, reason. '
            'Whitespace, Vietnamese tone placement and decorative quotes are cosmetic. '
            'Changed number, operator, unit, negation or legal scope is NEVER cosmetic. '
            'Scope mismatch means different fragment boundaries, not source OCR corruption. '
            'If truncated or ambiguous use uncertain. No rewrite, current-law certification or admission.\n' +
            json.dumps(batch, ensure_ascii=False))
        path = OUT / (name + '.request.json')
        if not path.exists():
            path.write_text(json.dumps({'prompt': prompt, 'model': api.MODEL}, ensure_ascii=False), encoding='utf8')
        result = api.call(prompt, name, 120)
        payload = result.get('response')
        reviews = payload if isinstance(payload, list) else payload.get('reviews', []) if isinstance(payload, dict) else []
        valid = len(reviews) == len(batch) and {r.get('id') for r in reviews} == {p['id'] for p in batch}
        print(json.dumps({'batch': index, 'ok': result.get('ok'), 'valid_ids': valid}), flush=True)
        return result, reviews if valid else []
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(run, enumerate(batches, 1)))
    judged = {r['id']: r for _, reviews in results for r in reviews}
    for row in rows:
        judgment = judged.get(row.get('review_key'))
        if not judgment:
            continue
        row['gemini_advisory'] = judgment
        hunks = row['result']['hunks']
        protected = any(re.search(r'\d|[<>=≤≥%/]', h['ocr'] + h['tvpl']) or
            re.search(r'không|chưa|trừ|miễn', h['before'] + h['ocr'] + h['tvpl'] + h['after'], re.I) for h in hunks)
        row['protected_difference'] = bool(protected)
        if judgment.get('classification') == 'cosmetic' and not protected and len(hunks) <= 30:
            # Advisory alone does not suppress text; cosmetic_key must also
            # prove no non-formatting difference. Otherwise keep for evidence.
            row['disposition'] = 'cosmetic_advisory_requires_source_check'
        elif judgment.get('classification') == 'scope_mismatch':
            row['disposition'] = 'blocked_scope_alignment_not_confirmed_content_error'
    summary = {'all_pairs_reviewed': len(rows), 'unique_worker_packets': len(jobs), 'requests': len(batches),
        'validated_worker_reviews': len(judged), 'pair_status': dict(Counter(r['result']['status'] for r in rows)),
        'dispositions': dict(Counter(r['disposition'] for r in rows)),
        'gemini_classifications': dict(Counter(r.get('classification') for r in judged.values())),
        'reported_total_tokens': sum(r.get('usage', {}).get('total_tokens', 0) for r, _ in results),
        'admitted': False, 'source_modified': False}
    (OUT / 'audit.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf8')
    (OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
