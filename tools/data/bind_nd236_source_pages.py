"""Render immutable ND236 source pages for an independent binding review."""
import hashlib
import json
import re
import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'


def main():
    out = BASE / 'bca-source-binding-v1'
    out.mkdir(exist_ok=False)
    wave = json.loads((BASE / 'bca-wave-v3/edges.json').read_text(encoding='utf-8'))
    source = Path(wave['sources']['ND-236-2026']['snapshot_path'])
    pdf = fitz.open(source)
    for page in range(1, 15):
        pdf[page - 1].get_pixmap(matrix=fitz.Matrix(1.5, 1.5)).save(out / f'ND-236-2026-p{page:03d}.png')
    print(out)


def bind():
    out = BASE / 'bca-source-binding-v1'
    wave_path = BASE / 'bca-wave-v3/edges.json'
    wave = json.loads(wave_path.read_text(encoding='utf-8'))
    source = wave['sources']['ND-236-2026']
    page_map = {
        'Điều1': [1], 'Điều2/khoản1': [1], 'Điều2/khoản2': [2],
        'Điều3/khoản1': [2, 3], 'Điều3/khoản2': [3],
        'Điều3/khoản3': [3], 'Điều3/khoản4': [3], 'Điều3/khoản5': [4],
        'Điều4/khoản1': [4], 'Điều4/khoản2': [5], 'Điều4/khoản3': [5],
        'Điều4/khoản4': [5], 'Điều5': [5], 'Điều6': [5, 6],
        'Điều7/khoản1': [6], 'Điều7/khoản2': [6], 'Điều8': [7, 8],
        'Điều9/khoản1': [8], 'Điều9/khoản2': [8], 'Điều10': [8],
        'Điều11/khoản1': [8, 9], 'Điều11/khoản2': [9], 'Điều11/khoản3': [9],
        'Điều12': [9, 10], 'Điều13': [10, 11, 12], 'Điều14': [12, 13],
        'Điều15/khoản1': [13], 'Điều15/khoản2': [13],
    }
    def sha(data):
        return hashlib.sha256(data).hexdigest()

    def image_binding(page):
        path = out / f'ND-236-2026-p{page:03d}.png'
        return {'physical_page': page, 'path': str(path), 'sha256': sha(path.read_bytes())}

    rows = []
    for edge in wave['edges']:
        if edge['source_doc'] != 'ND-236-2026' or edge['physical_pages']:
            continue
        pages = page_map[edge['source_provision']]
        quote = edge['operative_quote']
        assert sha(quote.encode()) == edge['operative_quote_sha256']
        notes = []
        if edge['source_provision'] == 'Điều2/khoản2':
            notes.append('Điều18(2) delays only two database descriptions, not the entire point a/b/c/d replacement. Keep base date 2026-07-01 and phrase-specific delayed date 2027-07-01. Exact phrase payload split still required.')
        if edge['source_provision'] in {'Điều12', 'Điều13', 'Điều14'}:
            notes.append('Điều18(3) literally names Điều12 but describes the foreign-vehicle/travel-operator online dossier procedure. Source Điều12 adds smart-vehicle Điều25a; foreign-vehicle travel procedures appear in Điều13/14. Preserve the printed Điều12 and block automatic delayed-date applicability pending clarification.')
        rows.append({
            'edge_id': edge['edge_id'], 'source_doc': edge['source_doc'],
            'source_provision': edge['source_provision'],
            'physical_pages': pages,
            'operative_quote': quote,
            'operative_quote_sha256': edge['operative_quote_sha256'],
            'evidence': {'mode': 'source_image',
                'snapshot_path': source['snapshot_path'],
                'snapshot_sha256': source['snapshot_sha256'],
                'page_count': source['page_count'],
                'reviewed_images': [image_binding(page) for page in pages],
                'quote_origin': 'TVPL body fragment retained from immutable parent edge; content/target scope checked visually against official PDF images.'},
            'reviewer': 'Codex',
            'review_provenance': 'independent_visual_source_page_and_scope_review',
            'source_binding_status': 'verified',
            'temporal_binding_status': 'blocked_source_internal_reference_conflict' if edge['source_provision'] in {'Điều12', 'Điều13', 'Điều14'} else 'requires_phrase_schedule_split' if edge['source_provision'] == 'Điều2/khoản2' else 'general_commencement_source_bound',
            'notes': notes, 'closure_complete': False, 'admitted': False,
        })
    assert len(rows) == 41
    conflict_quote = '3. Quy định nộp hồ sơ chấp thuận doanh nghiệp kinh doanh dịch vụ lữ hành quốc tế của Việt Nam được tổ chức cho người nước ngoài đưa xe cơ giới từ nước ngoài vào Việt Nam du lịch hoặc tổ chức, cá nhân đưa xe ô tô có tay lái ở bên phải vào tham gia giao thông tại Việt Nam không phải mục đích du lịch trên Cổng Dịch vụ công quốc gia hoặc Ứng dụng định danh quốc gia tại Điều 12 Nghị định này có hiệu lực thi hành từ ngày 01 tháng 7 năm 2027.'
    payload = {
        'schema': 'bca-source-binding-proposals-v1',
        'parent_path': str(wave_path), 'parent_sha256': sha(wave_path.read_bytes()),
        'reviewer': 'Codex', 'rows': rows,
        'source_internal_reference_conflicts': [{
            'conflict_id': 'ND236-Article18-3-literal-Article12-subject-mismatch',
            'source_doc': 'ND-236-2026', 'source_provision': 'Điều18/khoản3',
            'physical_pages': [14], 'reviewed_images': [image_binding(14)],
            'snapshot_path': source['snapshot_path'], 'snapshot_sha256': source['snapshot_sha256'],
            'quote': conflict_quote, 'quote_sha256': sha(conflict_quote.encode()),
            'quote_transcription': 'Codex visual transcription of source image with whitespace normalized; no searchable PDF text assertion.',
            'literal_target_reference': 'Điều12',
            'literal_effective_from': '2027-07-01',
            'described_subject': 'Online foreign-vehicle travel-operator approval dossier submission',
            'article12_source_subject': 'Addition of Điều25a: smart-vehicle operating permits (physical pages9-10).',
            'described_subject_articles': ['Điều13 (physical pages10-12)', 'Điều14 (physical pages12-13)'],
            'status': 'STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT',
            'action': 'Preserve literal source text; do not rewrite Điều12 to Điều13/14 or automatically apply the delayed date to an inferred target. Obtain official correction/clarification or retain explicit ambiguity.'
        }],
        'summary': {'edges_source_bound': 41, 'source_binding_blocked': 0,
            'temporal_ambiguous_edges': 3, 'phrase_schedule_split_edges': 4,
            'pdf_searchable_legal_text': False, 'full_closure': False, 'admitted': False}
    }
    target = BASE / 'bca-source-binding-v1.json'
    assert not target.exists()
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(payload['summary']))


if __name__ == '__main__':
    bind() if '--bind' in sys.argv else main()
