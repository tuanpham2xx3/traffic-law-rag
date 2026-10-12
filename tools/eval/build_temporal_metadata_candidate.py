"""Create a pinned, source-bound temporal corpus candidate without editing the input.

PDF approvals certify extracted source dates only, not present legal validity.
Existing embedded validity metadata is preserved byte-for-value.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from pathlib import Path


PINNED_SHA256 = 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e'
SOURCES = {
    'ND-166-2024': ('ND-166-2024::dieu_28::khoan_1::0214', '2025-01-01'),
    'TT-11-2024-BGTVT': ('TT-11-2024-BGTVT::dieu_5::khoan_1::0017', '2024-06-15'),
    'TT-238-2016-TT-BTC': ('TT-238-2016-TT-BTC::dieu_4::khoan_1::0011', '2017-01-01'),
    'TT-55-2022-TT-BTC': ('TT-55-2022-TT-BTC::dieu_3::khoan_1::0006', '2022-10-08'),
    'TT-40-2025-BXD': ('TT-40-2025-BXD::dieu_5::0021', '2026-01-20'),
    'LAW-TTATGTDB-2024-P1': ('LAW-TTATGTDB-2024-P2::dieu_88::khoan_1::0618', '2025-01-01'),
    'TT-13-2025-BCA-P2': ('TT-13-2025-BCA-P1::dieu_14::khoan_1::0180', '2025-03-01'),
}
EXCEPTION_SOURCES = {
    'ND-166-2024::dieu_16::khoan_1::diem_dd::':
        ('ND-166-2024::dieu_28::khoan_1::0214', '2026-01-01'),
    'LAW-TTATGTDB-2024-P1::dieu_10::khoan_3::':
        ('LAW-TTATGTDB-2024-P2::dieu_88::khoan_2::0619', '2026-01-01'),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_pinned_rows(path: Path) -> list[dict]:
    raw = path.read_bytes()
    if digest(raw) != PINNED_SHA256:
        raise ValueError('corpus_sha256_mismatch')
    rows = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
    if len({row['chunk_id'] for row in rows}) != len(rows):
        raise ValueError('duplicate_chunk_id')
    return rows


def load_approvals(path: Path | None, review_report: Path | None) -> tuple[set[str], str | None]:
    if path is None:
        if review_report is not None:
            raise ValueError('review_report_without_approvals')
        return set(), None
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('corpus_sha256') != PINNED_SHA256:
        raise ValueError('approval_corpus_sha256_mismatch')
    values = data.get('approved_source_ids')
    if not isinstance(values, list) or any(not isinstance(v, str) or not v for v in values):
        raise ValueError('approved_source_ids_shape')
    if len(set(values)) != len(values):
        raise ValueError('duplicate_approved_source_id')
    expected = data.get('review_report_sha256')
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected):
        raise ValueError('review_report_sha256_shape')
    if review_report is None or digest(review_report.read_bytes()) != expected:
        raise ValueError('review_report_sha256_mismatch')
    report = json.loads(review_report.read_text(encoding='utf-8'))
    if report.get('corpus_sha256') != PINNED_SHA256 or report.get('gate') != 'PASS_SOURCE_DATES':
        raise ValueError('source_review_gate_or_pin_mismatch')
    reviewed = report.get('approved_source_ids')
    if not isinstance(reviewed, list) or not set(values).issubset(set(reviewed)):
        raise ValueError('source_not_approved_in_review')
    records = report.get('rows')
    if not isinstance(records, list):
        raise ValueError('source_review_rows_missing')
    by_source = {}
    for row in records:
        cid = row.get('source_chunk_id')
        if cid in by_source:
            raise ValueError('duplicate_source_review')
        by_source[cid] = row
    actual = {r['chunk_id']: r for r in load_pinned_rows(
        Path('reports/production-candidate-20261010/P4/source-corpus.jsonl'))}
    for cid in values:
        reviewed_row = by_source.get(cid)
        if not isinstance(reviewed_row, dict) or reviewed_row.get('approved') is not True or reviewed_row.get('issues') != []:
            raise ValueError('source_not_approved_in_review')
        source = actual.get(cid)
        if source is None or reviewed_row.get('source_text_sha256') != digest(source['text'].encode('utf-8')):
            raise ValueError('review_source_text_hash_mismatch')
    return set(values), expected


def _check_date_source(row: dict, date: str) -> None:
    text = re.sub(r'[*_]', '', row.get('text', ''))
    year, month, day = map(int, date.split('-'))
    pattern = rf'có hiệu lực thi hành (?:kể )?từ ngày 0?{day} tháng 0?{month} năm {year}(?!\d)'
    if not re.search(pattern, text, flags=re.I):
        raise ValueError(f'source_date_statement_missing:{row["chunk_id"]}:{date}')


def enrich_rows(rows: list[dict], *, approved_sources: set[str] | None = None,
                review_report_sha256: str | None = None) -> tuple[list[dict], dict]:
    approved_sources = approved_sources or set()
    allowed = {item[0] for item in SOURCES.values()} | {item[0] for item in EXCEPTION_SOURCES.values()}
    if approved_sources - allowed:
        raise ValueError('unknown_approved_source_id')
    if approved_sources and (not isinstance(review_report_sha256, str)
                             or not re.fullmatch(r'[0-9a-f]{64}', review_report_sha256)):
        raise ValueError('review_report_sha256_required')
    lookup = {r['chunk_id']: r for r in rows}
    for cid, date in set(SOURCES.values()) | set(EXCEPTION_SOURCES.values()):
        if cid not in lookup:
            raise ValueError(f'required_source_missing:{cid}')
        _check_date_source(lookup[cid], date)
    candidate, changes = [], []
    for row in rows:
        output = copy.deepcopy(row)
        # Preserve all embedded states, including conditional dates and relations.
        if row.get('validity'):
            candidate.append(output)
            continue
        doc, cid = row['doc_id'], row['chunk_id']
        if doc == '08-VBHN-BTC-2023':
            output.update(effective_date=None, effective_date_verified=False)
            output['validity'] = {'effective_date': None, 'effective_date_verified': False,
                                  'status_hint': 'unknown',
                                  'validity_note': 'Consolidated text has no independent commencement date; resolve original provision and amendment dates.'}
            output['temporal_overlay'] = {'source_role': 'consolidation',
                'operative_legal_content': False, 'current_validity_certified': False,
                'reason': 'no_independent_effective_date'}
        elif doc in SOURCES:
            source_id, date = SOURCES[doc]
            exception = False
            for prefix, value in EXCEPTION_SOURCES.items():
                if cid.startswith(prefix):
                    source_id, date = value
                    exception = True
                    break
            source = lookup[source_id]
            verified = source_id in approved_sources
            output.update(effective_date=date, effective_date_verified=verified)
            output['validity'] = {'effective_date': date, 'effective_date_verified': verified,
                'status_hint': 'unknown', 'source_chunk_ids': [source_id],
                'official_source_refs': copy.deepcopy((source.get('validity') or {}).get('official_source_refs', [])),
                'validity_note': 'Source commencement date only; present applicability and external amendment/repeal completeness are unresolved.'}
            output['temporal_overlay'] = {'source_role': 'specific_start' if exception else 'general_start',
                'source_chunk_id': source_id,
                'source_text_sha256': digest(source['text'].encode('utf-8')),
                'source_quote': source['text'], 'source_page_start': source.get('page_start'),
                'source_page_end': source.get('page_end'),
                'review_report_sha256': review_report_sha256 if verified else None,
                'pdf_source_date_reviewed': verified,
                'operative_legal_content': doc != 'TT-13-2025-BCA-P2',
                'current_validity_certified': False}
        else:
            candidate.append(output)
            continue
        changes.append({'chunk_id': cid, 'doc_id': doc,
                        'effective_date': output.get('effective_date'),
                        'effective_date_verified': output.get('effective_date_verified'),
                        'source_chunk_id': output['temporal_overlay'].get('source_chunk_id'),
                        'source_role': output['temporal_overlay']['source_role']})
        candidate.append(output)
    return candidate, {'version': 'temporal-metadata-candidate-v1',
        'source_corpus_sha256': PINNED_SHA256, 'input_chunk_count': len(rows),
        'changed_chunk_count': len(changes),
        'previously_verified_chunks': sum(r.get('effective_date_verified') is True for r in rows),
        'newly_verified_chunks': sum(c['effective_date_verified'] is True for c in changes),
        'approved_source_ids': sorted(approved_sources),
        'review_report_sha256': review_report_sha256,
        'current_validity_certified': False, 'changes': changes}


def write_candidate(rows: list[dict], report: dict, output_dir: Path) -> None:
    if output_dir.exists():
        raise ValueError('immutable_output_exists')
    output_dir.mkdir(parents=True)
    corpus = output_dir / 'candidate-corpus.jsonl'
    raw = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n' for r in rows).encode('utf-8')
    corpus.write_bytes(raw)
    final_report = dict(report, candidate_corpus_sha256=digest(raw))
    (output_dir / 'candidate-report.json').write_text(
        json.dumps(final_report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--corpus', type=Path,
                        default=Path('reports/production-candidate-20261010/P4/source-corpus.jsonl'))
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--approvals', type=Path)
    parser.add_argument('--review-report', type=Path)
    args = parser.parse_args()
    rows = load_pinned_rows(args.corpus)
    approvals, review_sha = load_approvals(args.approvals, args.review_report)
    candidate, report = enrich_rows(rows, approved_sources=approvals, review_report_sha256=review_sha)
    # Prevent writing through the input's directory or overwriting the pinned input.
    if args.output_dir.resolve() == args.corpus.parent.resolve():
        raise ValueError('output_must_be_separate_directory')
    write_candidate(candidate, report, args.output_dir)
    print(json.dumps({k: v for k, v in report.items() if k != 'changes'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
