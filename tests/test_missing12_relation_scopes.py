from tools.data.missing12_relation_scopes import root_headings,extract_root_bound_units


def test_nested_target_heading_cannot_rename_outer_amendment_article():
    text='<!-- tc_page: 1 -->\n## Điều 1. Sửa đổi một số điều\n1. Nội dung thay thế bắt đầu như sau.\nĐiều 10.\n2. Quy tắc của điều được sửa đổi.\n## Điều 2. Hiệu lực thi hành\n1. Thông tư có hiệu lực theo quy định.\n'
    source={'source_id':'A','instrument_id':'A','markdown_path':'A.md','markdown_sha256':'hash','pdf_bindings':[]}
    headings=root_headings(text,markdown_only=True)
    rows=extract_root_bound_units(source,text,headings)
    assert {r['article'] for r in rows if r['article']}=={'1','2'}
    assert all(text[r['char_start']:r['char_end']]==r['raw_quote'] for r in rows)
    assert any('Điều 10.' in r['quote'] and r['article']=='1' for r in rows)
    assert all('\ue000' not in r['quote'] for r in rows)
