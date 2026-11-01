"""Bind historical quotes to selected source bytes without changing legal gates."""
from __future__ import annotations

import argparse
from array import array
from bisect import bisect_right
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from pypdf import PdfReader


PAGE = re.compile(r'<!--\s*tc_page\s*:\s*(\d+)[^>]*-->', re.I)


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def norm(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip()


def _index(source: dict) -> tuple[str, array]:
    if '_quote_index' in source:
        return source['_quote_index']
    text = source['text']
    masked = list(text)
    # Remove only known Markdown metadata, never punctuation or legal content.
    spans = [m.span() for m in PAGE.finditer(text)]
    if text.startswith('---\n') or text.startswith('---\r\n'):
        match = re.search(r'(?m)^---\s*$', text[4:])
        if match:
            spans.append((0, match.end() + 4))
    for start, end in spans:
        masked[start:end] = ' ' * (end - start)
    clean = ''.join(masked)
    chars, offsets = [], array('I')
    for token in re.finditer(r'\s+|\S+', clean):
        value = token.group()
        if value.isspace():
            if chars and chars[-1] != ' ':
                chars.append(' ')
                offsets.append(token.start())
        else:
            chars.extend(value)
            offsets.extend(range(token.start(), token.end()))
    if chars and chars[-1] == ' ':
        chars.pop()
        offsets.pop()
    result = ''.join(chars), offsets
    source['_quote_index'] = result
    return result


def _pages(source: dict, start: int, end: int) -> list[int]:
    markers = list(PAGE.finditer(source['text']))
    positions = [m.end() for m in markers]
    pages = set()
    index = bisect_right(positions, start) - 1
    if index >= 0:
        pages.add(int(markers[index].group(1)))
    for marker in markers:
        if start < marker.end() < end:
            pages.add(int(marker.group(1)))
    return sorted(pages)


def bind_quote(quote: str | None, instrument: str, sources: list[dict]) -> dict:
    candidates = [s for s in sources if s['instrument_id'] == instrument]
    result = {'quote': quote, 'quote_sha256': sha(quote.encode('utf-8')) if quote else None,
              'instrument_id': instrument, 'normalization': 'whitespace runs to single space; source frontmatter and tc_page comments excluded; all other characters exact',
              'matches': [], 'verified_unique_current_markdown_quote': False}
    if not candidates:
        result['status'] = 'EXTERNAL_INSTRUMENT_NOT_IN_SELECTED37'
        return result
    if not quote or not norm(quote):
        result['status'] = 'NO_HISTORICAL_QUOTE_AVAILABLE'
        return result
    needle = norm(quote)
    for source in candidates:
        normalized, offsets = _index(source)
        cursor = 0
        while True:
            position = normalized.find(needle, cursor)
            if position < 0:
                break
            start = offsets[position]
            end = offsets[position + len(needle) - 1] + 1
            raw = source['text'][start:end]
            result['matches'].append({
                'source_id': source['source_id'], 'part_id': source.get('part_id'),
                'markdown_path': source.get('markdown_path'), 'markdown_sha256': source.get('markdown_sha256'),
                'character_start': start, 'character_end': end,
                'line_start': source['text'].count('\n', 0, start) + 1,
                'line_end': source['text'].count('\n', 0, end) + 1,
                'exact_source_excerpt': raw, 'exact_source_excerpt_sha256': sha(raw.encode('utf-8')),
                'physical_pages': _pages(source, start, end),
                'page_coordinate_system': 'physical_pdf_part_local',
                'page_locator_source': 'selected_markdown_tc_page_marker',
                'pdf_bindings': source.get('pdf_bindings', []),
                'pdf_fidelity_certified': False,
            })
            cursor = position + 1
    count = len(result['matches'])
    result['status'] = ('QUOTE_NOT_FOUND_CURRENT_MARKDOWN' if not count else
                        'PASS_UNIQUE_CURRENT_MARKDOWN_QUOTE' if count == 1 else
                        'AMBIGUOUS_MULTIPLE_CURRENT_MATCHES')
    result['verified_unique_current_markdown_quote'] = count == 1
    return result


def _target_locator(binding: dict, verification: dict, sources: list[dict]) -> dict:
    locator = verification.get('locator') or {}
    article = locator.get('article')
    result = {'historical_locator': locator, 'historical_target_provision': verification.get('target_provision'),
              'status': 'NOT_VERIFIED', 'verified': False}
    if not binding['verified_unique_current_markdown_quote'] or not article:
        result['status'] = 'NO_UNIQUE_QUOTE_OR_ARTICLE_LOCATOR'
        return result
    match = binding['matches'][0]
    source = next(s for s in sources if s['source_id'] == match['source_id'])
    # Article headings must be separate lines; inherited quote references are not headings.
    headings = list(re.finditer(r'(?m)^\s*(?:#{1,6}\s+)?Điều\s+(\d+[a-zđ]?)\s*[.:]', source['text']))
    preceding = [h for h in headings if h.start() <= match['character_start']]
    if preceding:
        heading = preceding[-1]
        result['current_article_heading'] = heading.group()
        result['current_article_heading_character_start'] = heading.start()
        result['article_matches'] = heading.group(1) == str(article)
        result['status'] = 'ARTICLE_HEADING_MATCH_ONLY' if result['article_matches'] else 'ARTICLE_HEADING_MISMATCH'
    else:
        result['status'] = 'NO_CURRENT_ARTICLE_HEADING'
    # Clause/point locators need their own parser/source check, never inferred here.
    return result


def audit_relationship(row: dict, sources: list[dict]) -> dict:
    source_binding = bind_quote(row.get('operative_quote'), row['source_doc'], sources)
    verification = row.get('target_verification') or {}
    target_binding = bind_quote(verification.get('target_quote'), row['target_doc'], sources)
    inherited = row.get('final_acceptance_v13') or {}
    result = {'edge_id': row['edge_id'], 'source_doc': row['source_doc'], 'target_doc': row['target_doc'],
              'operation': row.get('operation'), 'source_provision': row.get('source_provision'),
              'target_provisions': row.get('target_provisions'),
              'source_quote': source_binding, 'target_quote': target_binding,
              'target_locator': _target_locator(target_binding, verification, sources),
              'historical_evidence': row.get('evidence'),
              'historical_source_review_verdict': row.get('verdict'),
              'inherited_closure_disposition': inherited.get('disposition', row.get('inherited_disposition')),
              'inherited_closure_complete': row.get('closure_complete'),
              'inherited_final_acceptance': inherited,
              'source_relative_use': 'quote_supported_in_current_markdown_only' if source_binding['verified_unique_current_markdown_quote'] else 'not_established_by_this_binding',
              'pdf_verification': {'status': 'NOT_RUN', 'pdf_fidelity_certified': False},
              'current_legal_validity_certified': False, 'train_admitted': False}
    if row.get('provenance_override'):
        result['provenance_override'] = row['provenance_override']
    return result


def _verify_pdf(result: dict, bundle: Path, cache: dict) -> None:
    binding = result['source_quote']
    if not binding['verified_unique_current_markdown_quote']:
        result['pdf_verification']['status'] = 'NO_UNIQUE_SOURCE_QUOTE_BINDING'
        return
    match = binding['matches'][0]
    pages = match['physical_pages']
    if not pages:
        result['pdf_verification']['status'] = 'NO_PHYSICAL_PAGE_MARKER'
        return
    evidence = result.get('historical_evidence') or {}
    expected_hash = evidence.get('snapshot_sha256')
    checks = []
    for pdf in match['pdf_bindings']:
        path = bundle / pdf['path']
        digest = pdf['sha256']
        if digest not in cache:
            cache[digest] = PdfReader(str(path))
        reader = cache[digest]
        if any(p < 1 or p > len(reader.pages) for p in pages):
            checks.append({'pdf_path': pdf['path'], 'pdf_sha256': digest, 'status': 'PAGE_OUT_OF_RANGE'})
            continue
        selected = '\n'.join(reader.pages[p - 1].extract_text() or '' for p in pages)
        exact = norm(binding['quote']) in norm(selected)
        check = {'pdf_path': pdf['path'], 'pdf_sha256': digest, 'physical_pages': pages,
                 'selected_pdf_text_sha256': sha(selected.encode('utf-8')),
                 'whitespace_only_quote_match': exact, 'historical_evidence_hash_matches': expected_hash == digest,
                 'historical_evidence_mode': evidence.get('mode'),
                 'historical_physical_pages': result.get('_historical_pages', []),
                 'current_pages_within_historical_pages': bool(result.get('_historical_pages')) and set(pages).issubset(result['_historical_pages']),
                 'status': 'PASS_EXACT_SELECTED_PDF_TEXT_QUOTE' if exact else 'NOT_MATCHED_IN_PDF_TEXT_NO_OCR_ERROR_INFERENCE'}
        checks.append(check)
    passed = any(c.get('whitespace_only_quote_match') for c in checks)
    result['pdf_verification'] = {'status': 'PASS_EXACT_SELECTED_PDF_TEXT_QUOTE' if passed else 'NOT_VERIFIED_BY_PDF_TEXT',
                                  'checks': checks, 'pdf_text_quote_verified': passed,
                                  'pdf_visual_fidelity_certified': False, 'pdf_fidelity_certified': False,
                                  'note': 'Exact searchable PDF text check; no new visual-image review or whole-source fidelity claim.'}


def run_audit(bundle: Path, output: Path | None = None) -> dict:
    bundle = Path(bundle)
    output = Path(output) if output else bundle / 'relationships/current-bindings-v1'
    if output.exists():
        raise FileExistsError(output)
    root = bundle / 'relationships'
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    pins = []
    for row in manifest['files']:
        path = root / row['path']
        if sha(path.read_bytes()) != row['sha256']:
            raise ValueError(f'Pinned relation bytes changed: {path}')
        pins.append({'path': str(path), 'sha256': row['sha256']})
    source_path = bundle / 'sources.jsonl'
    sources = [json.loads(line) for line in source_path.read_text(encoding='utf-8').splitlines()]
    pins.append({'path': str(source_path), 'sha256': sha(source_path.read_bytes())})
    for source in sources:
        path = bundle / source['markdown_path']
        data = path.read_bytes()
        if sha(data) != source['markdown_sha256']:
            raise ValueError(f'Current Markdown hash mismatch: {path}')
        source['text'] = data.decode('utf-8')
        for pdf in source.get('pdf_bindings', []):
            if sha((bundle / pdf['path']).read_bytes()) != pdf['sha256']:
                raise ValueError(f'Current PDF hash mismatch: {pdf["path"]}')
    if len(sources) != 37 or len({s['instrument_id'] for s in sources}) != 33:
        raise ValueError('Expected37 source files/33 instruments')
    path = root / 'legal-effects.jsonl'
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    if len(rows) != 533:
        raise ValueError('Expected533 legal-effect rows')
    results, pdf_cache = [], {}
    for row in rows:
        result = audit_relationship(row, sources)
        result['_historical_pages'] = row.get('physical_pages', [])
        _verify_pdf(result, bundle, pdf_cache)
        result.pop('_historical_pages')
        result['input_row_sha256'] = sha(json.dumps(row, ensure_ascii=False, sort_keys=True).encode('utf-8'))
        results.append(result)
    summary = {'schema': 'unified37-current-relation-bindings-v1', 'provider_calls': 0,
               'reviewer': 'Codex deterministic whitespace-only binding audit',
               'records': len(results), 'source_files': len(sources),
               'source_quote_status_counts': dict(Counter(r['source_quote']['status'] for r in results)),
               'target_quote_status_counts': dict(Counter(r['target_quote']['status'] for r in results)),
               'pdf_status_counts': dict(Counter(r['pdf_verification']['status'] for r in results)),
               'target_locator_status_counts': dict(Counter(r['target_locator']['status'] for r in results)),
               'inherited_closure_dispositions': dict(Counter(r['inherited_closure_disposition'] for r in results)),
               'per_source_instrument': {doc: dict(Counter(r['source_quote']['status'] for r in results if r['source_doc'] == doc)) for doc in sorted({r['source_doc'] for r in results})},
               'no_current_legal_validity_or_train_promotion': True, 'input_pins': pins,
               'input_code_sha256': sha(Path(__file__).read_bytes()),
               'limitations': ['Article heading check does not certify clause/point target locator.',
                              'PDF text match is separate from new visual image fidelity review.',
                              'Missing external source/target text is not an OCR-error verdict.',
                              'No punctuation/accent/d-đ/number normalization; unmatched quote may reflect different edition or OCR and requires diagnosis.']}
    staging = Path(tempfile.mkdtemp(prefix='.current-bindings-', dir=output.parent))
    try:
        def write(name: str, value) -> None:
            (staging / name).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        (staging / 'bindings.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in results), encoding='utf-8')
        write('summary.json', summary)
        write('status-index.json', {side: {status: [r['edge_id'] for r in results if r[side]['status'] == status]
            for status in sorted({r[side]['status'] for r in results})} for side in ('source_quote', 'target_quote', 'pdf_verification')})
        write('manifest.json', {'schema': summary['schema'], 'files': [{'path': p.name, 'sha256': sha(p.read_bytes())} for p in sorted(staging.iterdir())]})
        staging.rename(output)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, default=Path('data/laws/unified37/v1'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    print(json.dumps({k: v for k, v in run_audit(args.bundle, args.output).items() if k != 'input_pins'}, indent=2, ensure_ascii=True))


if __name__ == '__main__':
    main()
