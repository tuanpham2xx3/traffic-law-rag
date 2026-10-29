from tools.data.tvpl_html_to_text import legal_html_to_text


def test_inline_nodes_do_not_split_vietnamese_words():
    source = "<div><p><span>t</span><span>ăng</span> và <i>Nế</i><b>u</b></p></div>"
    assert legal_html_to_text(source) == "tăng và Nếu"


def test_block_elements_create_lines_without_losing_inline_spacing():
    source = "<div><p>Điều <b>7.</b> Trách nhiệm</p><p>1. Nội dung</p></div>"
    assert legal_html_to_text(source) == "Điều 7. Trách nhiệm\n\n1. Nội dung"


def test_table_rows_and_columns_remain_explicit():
    source = "<table><tr><th>Địa phương</th><th>Mã</th></tr><tr><td>Hà Nội</td><td>29, 30</td></tr></table>"
    assert legal_html_to_text(source) == "Địa phương | Mã\nHà Nội | 29, 30"


def test_scripts_and_styles_are_not_legal_text():
    source = "<div><style>.x{}</style><p>Nội dung</p><!--hidden--><script>alert(1)</script></div>"
    assert legal_html_to_text(source) == "Nội dung"
