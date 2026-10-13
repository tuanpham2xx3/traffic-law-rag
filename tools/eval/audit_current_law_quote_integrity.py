"""Exact text-layer quote audit. Scan-only pages remain unknown, never accepted."""
import hashlib
import json
import re
from pathlib import Path
import fitz

ROOT = Path(__file__).resolve().parents[2]


def normalize(text):
    return re.sub(r'\s+', ' ', text).strip()


def body_text(text):
    # Some scanned originals expose only the digital-signature annotation.
    return re.sub(r'Người ký:.*?Thời gian ký:\s*\d{2}\.\d{2}\.\d{4}\s+\d{2}:\d{2}:\d{2}\s*[+-]\d{2}:\d{2}', '', text, flags=re.S).strip()


def audit(graph, sources):
    rows = []
    for event in graph['events']:
        path = sources.get(event['source_snapshot_sha256'])
        row = {'event_id': event['event_id'], 'source_page': event['source_page'],
               'status': 'SOURCE_BYTES_NOT_LOCATED', 'admitted': False}
        if not isinstance(event.get('source_quote'), str) or not event['source_quote'].strip():
            row['status'] = 'INVALID_QUOTE'
            rows.append(row)
            continue
        if path:
            row['source_path'] = str(path.relative_to(ROOT))
            with fitz.open(path) as pdf:
                numbers = event.get('source_pages', [event['source_page']])
                if (not isinstance(numbers, list) or not numbers or
                        any(type(number) is not int or number < 1 or number > len(pdf) for number in numbers) or
                        numbers != list(range(numbers[0], numbers[-1] + 1)) or
                        numbers[0] != event['source_page']):
                    row['status'] = 'PAGE_OUT_OF_RANGE'
                else:
                    row['source_pages'] = numbers
                    text = normalize(' '.join(body_text(pdf[number - 1].get_text()) for number in numbers))
                    quote = normalize(event['source_quote'])
                    row['text_layer_characters'] = len(text)
                    row['status'] = ('TEXT_LAYER_UNAVAILABLE' if len(text) < 100 else
                                     'EXACT_TEXT_MATCH' if quote in text else 'QUOTE_NOT_EXACT_MATCH')
        rows.append(row)
    return {'schema': 'current-law-quote-integrity-v1', 'events': rows,
            'counts': {status: sum(row['status'] == status for row in rows)
                       for status in sorted({row['status'] for row in rows})},
            'admitted_event_count': 0,
            'gate': 'SOURCE_QUOTE_REVIEW_REQUIRED',
            'note': 'Mismatch is not proof of legal error; paraphrases/OCR need visual adjudication. Scan pages cannot pass this audit.'}


def main():
    sources = {}
    candidates = list((ROOT / 'reports/current-law-v1').rglob('*.pdf'))
    manifest = ROOT / 'reports/current-law-v1/snapshots-all-identities-manifest.json'
    if manifest.exists():
        for row in json.loads(manifest.read_text(encoding='utf-8'))['sources']:
            if row.get('media_type', '').startswith('application/pdf'):
                candidates.append(Path(row['archive_path']))
    for path in candidates:
        if path.is_file():
            sources.setdefault(hashlib.sha256(path.read_bytes()).hexdigest(), path)
    graph = json.loads((ROOT / 'reports/current-law-v1/event-graph-partial-v1.json').read_text(encoding='utf-8'))
    result = audit(graph, sources)
    output = ROOT / 'reports/current-law-v1/quote-integrity-audit.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'counts': result['counts'], 'admitted': 0}))


if __name__ == '__main__':
    main()
