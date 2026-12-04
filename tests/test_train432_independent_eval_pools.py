from tokenizers import Tokenizer

from tools.data.build_train432_independent_eval_pools import model_visible_prefix


def test_visible_prefix_matches_pinned_384_token_model_input():
    tokenizer = Tokenizer.from_file("reports/train332-colab-v2/tokenizer/tokenizer.json")
    query = "Theo quy định, trường hợp này cần làm gì?"
    passage = ("Điều 5. Hồ sơ và thủ tục. Chủ phương tiện phải nộp giấy tờ theo quy định. " * 100)
    visible, count = model_visible_prefix(tokenizer, query, passage)
    assert visible
    assert passage.startswith(visible)
    assert count <= 384
    assert len(tokenizer.encode(query, visible).ids) <= 384


def test_short_passage_is_not_changed():
    tokenizer = Tokenizer.from_file("reports/train332-colab-v2/tokenizer/tokenizer.json")
    query = "Xe cần nộp hồ sơ gì?"
    passage = "Điều 4. Chủ xe nộp hồ sơ đăng ký xe theo quy định."
    visible, count = model_visible_prefix(tokenizer, query, passage)
    assert visible == passage
    assert count == len(tokenizer.encode(query, passage).ids)
