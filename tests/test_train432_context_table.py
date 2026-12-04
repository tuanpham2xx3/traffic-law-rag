from tools.data.build_train432_context_corpus_v3 import render_table
from tools.data.all33_answer_units import ROOT, load_jsonl


def test_fee_rows_retain_value_column_and_unit_without_previous_article():
    rows = load_jsonl(ROOT / 'reports/train432-ready-to-train-v1/08-context-corpus-v3/chunks.jsonl')
    fee = [r for r in rows if r['doc_id'] == 'TT-155-2025-BTC' and r.get('source_row_cells', [''])[0] == 'I.4.b']
    assert len(fee) == 1
    text = fee[0]['text']
    assert 'Khu vực I' in text and 'Khu vực II' in text
    assert '1.400.000' in text and '105.000' in text
    assert 'đồng/lần/xe' in text
    assert fee[0]['article_path']['article'] is None
    assert fee[0]['article_path']['appendix'].startswith('Phụ lục')


def test_table_renderer_keeps_exact_cells_in_order():
    result = render_table('| Loại | I | II |', '|---|---|---|', '| Xe | 100 | 50 |', 'Phụ lục. Biểu phí', 'Đơn vị tính: đồng/lần/xe.')
    assert result.splitlines()[-1] == '| Xe | 100 | 50 |'
    assert result.index('Đơn vị tính') < result.index('| Loại') < result.index('| Xe')
