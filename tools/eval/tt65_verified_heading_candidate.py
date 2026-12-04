"""Build an offline derivative from one PDF-verified OCR heading correction."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from traffic_corpus.chunking.schema import ArticlePath
from traffic_corpus.chunking.splitter import _enrich, _hash
from traffic_corpus.validity import append_validity_text, content_hash_with_validity

PINNED_CORPUS_SHA256 = 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e'
PARENT_ID = 'TT-65-2024-BCA::dieu_6::khoan_3::diem_e::0027'
PARENT_SHA256 = 'c14bb9b39a8a2b8ef1b608c8129b56d708c50d38a95d65af6fec4a4b842567e8'
PDF_SHA256 = '99cb46231e3f555ae7c8949ff89445412cbfebc91452aa64b4c783b4252990e0'
BODY_START, BODY_END = 519, 1045
HEADING = '4. Thời gian, kết cấu bài kiểm tra và kết quả kiểm tra kiến thức pháp luật theo mô phỏng đạt yêu cầu:'
CORRECTION_ID = 'tt65-article6-clause4-pdf-heading-v1'


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def refresh_hash_and_enrichment(row: dict) -> None:
    path = ArticlePath(**row['article_path'])
    validity = row.get('validity', {})
    row['content_hash'] = content_hash_with_validity(_hash(row['doc_id'], path, row['text']), validity)
    row['enriched_text'] = append_validity_text(_enrich(row, path, row['text']), validity)


def build_candidate(corpus: Path, audit_path: Path, output_dir: Path, *, source_pdf: Path | None = None) -> dict:
    corpus, audit_path, output_dir = map(lambda p: Path(p).resolve(), (corpus, audit_path, output_dir))
    if output_dir.exists():
        raise ValueError('output_directory_already_exists')
    if output_dir == corpus or output_dir in corpus.parents or output_dir == audit_path or output_dir in audit_path.parents:
        raise ValueError('source_output_overlap')
    raw = corpus.read_bytes()
    if sha256(raw) != PINNED_CORPUS_SHA256:
        raise ValueError('wrong_pinned_corpus_hash')
    audit_raw = audit_path.read_bytes()
    audit = json.loads(audit_raw)
    if audit['corpus']['sha256'] != PINNED_CORPUS_SHA256 or audit['corpus']['row_count'] != 5612:
        raise ValueError('wrong_audit_corpus_attestation')
    pdf_attest = audit['pdf']
    if (pdf_attest['sha256'] != PDF_SHA256 or pdf_attest['clause4_heading_visual_transcription'] != HEADING
            or 4 not in pdf_attest['visually_reviewed_pdf_pages_1_based']):
        raise ValueError('missing_heading_pdf_attestation')
    pdf = Path(source_pdf or pdf_attest['path']).resolve()
    if not pdf.is_file() or sha256(pdf.read_bytes()) != PDF_SHA256:
        raise ValueError('missing_or_wrong_original_pdf')
    if output_dir == pdf or output_dir in pdf.parents:
        raise ValueError('source_output_overlap')
    rows = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
    ids = [r['chunk_id'] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate_chunk_ids')
    if len(rows) != 5612 or ids.count(PARENT_ID) != 1:
        raise ValueError('wrong_corpus_size_or_parent')
    index = ids.index(PARENT_ID)
    original = rows[index]
    parent_attest = audit['pinned_chunk']
    span = parent_attest['simulation_body_span']
    if (sha256(original['text'].encode('utf-8')) != PARENT_SHA256
            or parent_attest['text_sha256'] != PARENT_SHA256 or parent_attest['chunk_id'] != PARENT_ID
            or span['unicode_codepoint_start'] != BODY_START or span['unicode_codepoint_end_exclusive'] != BODY_END
            or len(original['text']) != BODY_END
            or original['text'][BODY_START:BODY_END] != parent_attest['simulation_body']):
        raise ValueError('wrong_parent_hash_or_verified_span')
    if original['official_symbol'] != '65/2024/TT-BCA' or original['article_path']['clause'] != '3' or original['article_path']['point'] != 'e':
        raise ValueError('wrong_parent_identity')
    body = original['text'][BODY_START:BODY_END]
    serial = max(int(r['chunk_id'].split('::')[-1]) for r in rows
                 if r['doc_id'] == 'TT-65-2024-BCA' and r['chunk_id'].split('::')[-1].isdigit()) + 1
    new_id = f'TT-65-2024-BCA::dieu_6::khoan_4::{serial:04d}'
    if new_id in ids or any(r.get('article_path', {}).get('article') == 'Điều 6'
                           and r.get('article_path', {}).get('clause') == '4'
                           for r in rows if r['doc_id'] == 'TT-65-2024-BCA'):
        raise ValueError('existing_clause4_or_duplicate_new_id')
    common_provenance = {'correction_id': CORRECTION_ID, 'verification': 'manual_pdf_verified',
                         'parent_chunk_id': PARENT_ID, 'parent_text_sha256': PARENT_SHA256,
                         'source_pdf': str(pdf), 'source_pdf_sha256': PDF_SHA256,
                         'source_pdf_page_1_based': 4, 'audit_manifest_sha256': sha256(audit_raw),
                         'source_body_span_codepoints': [BODY_START, BODY_END],
                         'candidate_only': True, 'does_not_establish_current_legal_validity': True}
    retained, corrected = copy.deepcopy(original), copy.deepcopy(original)
    retained['text'] = original['text'][:BODY_START]
    retained['page_end'] = 3
    retained['correction_provenance'] = {**common_provenance, 'operation': 'remove_clause4_body_from_point_e'}
    corrected.update(chunk_id=new_id, text=HEADING+'\n\n'+body, level='clause', page_start=4, page_end=4)
    corrected['article_path'].update(clause='4', point=None)
    corrected['correction_provenance'] = {**common_provenance, 'operation': 'restore_verified_heading_and_split_clause4'}
    refresh_hash_and_enrichment(retained)
    refresh_hash_and_enrichment(corrected)
    rows[index] = retained
    rows.insert(index+1, corrected)
    candidate_raw = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True)+'\n' for r in rows).encode('utf-8')
    manifest = {'correction_id': CORRECTION_ID, 'verification': 'manual_pdf_verified',
                'input_corpus_sha256': sha256(raw), 'candidate_corpus_sha256': sha256(candidate_raw),
                'input_row_count': 5612, 'candidate_row_count': 5613,
                'original_chunk_id': PARENT_ID, 'new_chunk_id': new_id,
                'old_content_hash': original['content_hash'], 'retained_content_hash': retained['content_hash'],
                'new_content_hash': corrected['content_hash'], 'exact_restored_heading': HEADING,
                'provenance': common_provenance, 'simulation_body_sha256': sha256(body.encode('utf-8')),
                'unmodified_rows_preserved': all(r == rows[i if i <= index else i+1]
                                               for i, r in enumerate([json.loads(l) for l in raw.decode('utf-8').splitlines()]) if i != index),
                'serving_gold_embeddings_modified': False}
    # Fail before publishing if the input changes during validation.
    if corpus.read_bytes() != raw:
        raise ValueError('input_changed_during_build')
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir/'corpus_v1_chunks.candidate.jsonl').write_bytes(candidate_raw)
    (output_dir/'correction_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus', type=Path, required=True)
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--source-pdf', type=Path)
    args = parser.parse_args()
    result = build_candidate(args.corpus, args.audit, args.output_dir, source_pdf=args.source_pdf)
    print(json.dumps(result, ensure_ascii=True))


if __name__ == '__main__':
    main()
