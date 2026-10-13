from tools.eval import audit_current_law_quote_integrity as module


class FakePage:
    def __init__(self, text):
        self.text = text

    def get_text(self):
        return self.text


class FakePDF:
    def __init__(self, text):
        self.text = text

    def __len__(self):
        return 1

    def __getitem__(self, index):
        return FakePage(self.text)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def check(monkeypatch, text, quote):
    monkeypatch.setattr(module.fitz, 'open', lambda path: FakePDF(text))
    graph = {'events': [{'event_id': 'x', 'source_page': 1, 'source_quote': quote,
                         'source_snapshot_sha256': 'hash'}]}
    return module.audit(graph, {'hash': module.ROOT / 'fake.pdf'})['events'][0]


def test_missing_vehicle_word_is_not_an_exact_quote(monkeypatch):
    quote = 'người có giấy phép lái xe ô tô bị trừ hết điểm'
    source = 'x' * 101 + quote
    assert check(monkeypatch, source, quote)['status'] == 'EXACT_TEXT_MATCH'
    assert check(monkeypatch, source, quote.replace(' ô tô', ''))['status'] == 'QUOTE_NOT_EXACT_MATCH'


def test_scan_only_page_cannot_pass_text_audit(monkeypatch):
    row = check(monkeypatch, '', 'any quote')
    assert row['status'] == 'TEXT_LAYER_UNAVAILABLE'
    assert row['admitted'] is False


def test_signature_only_text_layer_is_not_legal_body(monkeypatch):
    text = 'Người ký: CỔNG THÔNG TIN ĐIỆN TỬ CHÍNH PHỦ Email: thongtinchinhphu@chinhphu.vn Cơ quan: VĂN PHÒNG CHÍNH PHỦ Thời gian ký: 09.07.2025 08:44:47+07:00'
    assert check(monkeypatch, text, 'Tổ chức cá nhân đăng ký xe')['status'] == 'TEXT_LAYER_UNAVAILABLE'


def test_text_match_never_admits_legal_event(monkeypatch):
    row = check(monkeypatch, 'x' * 101 + 'matching quote', 'matching quote')
    assert row['status'] == 'EXACT_TEXT_MATCH'
    assert row['admitted'] is False


def test_empty_quote_never_matches(monkeypatch):
    assert check(monkeypatch, 'x' * 120, '   ')['status'] == 'INVALID_QUOTE'


def test_noncontiguous_pages_cannot_hide_quote_gap(monkeypatch):
    monkeypatch.setattr(module.fitz, 'open', lambda path: FakePDF('x' * 120))
    event = {'event_id': 'x', 'source_page': 1, 'source_pages': [1, 3],
             'source_quote': 'x', 'source_snapshot_sha256': 'hash'}
    result = module.audit({'events': [event]}, {'hash': module.ROOT / 'fake.pdf'})
    assert result['events'][0]['status'] == 'PAGE_OUT_OF_RANGE'
