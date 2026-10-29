import json
import hashlib
from pathlib import Path

from tools.data.build_nd184_article21_wave import BASE, canonical_articles


def test_canonical_anchor_ignores_quoted_article_headings(tmp_path):
    path=tmp_path/'body.html'
    path.write_text('<div><a name="dieu_20">Điều20</a><p>“Điều21. Nội dung được dẫn lại”</p><a name="dieu_21">Điều21. Điều nguồn</a><p>1. Sửa đổi...</p><a name="dieu_22">Điều22.</a></div>',encoding='utf-8')
    articles=canonical_articles(path)
    assert 'Nội dung được dẫn lại' not in articles['dieu_21']
    assert 'Điều nguồn' in articles['dieu_21']


def test_wave_keeps_exact_targets_and_truthful_source_edition():
    directory=BASE/'amendment-harness-v1/nd184-article21-wave-v1'
    rows=json.loads((directory/'edges.json').read_text(encoding='utf-8'))
    packet=json.loads((directory/'source-packet.json').read_text(encoding='utf-8'))
    assert len(rows)==26
    assert sum(row['scope_kind']=='phrase' for row in rows)==3
    assert all(len(row['target_provisions'])==1 for row in rows)
    assert all(row['target_edition']=='as_amended_by_ND-38-2024' for row in rows)
    assert all(row['operative_quote'] in packet['article21'] for row in rows)
    assert all(hashlib.sha256(row['operative_quote'].encode()).hexdigest()==row['operative_quote_sha256'] for row in rows)
    assert all(row['closure_complete'] is False and row['admitted'] is False for row in rows)
