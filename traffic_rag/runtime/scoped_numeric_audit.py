"""Shadow lexical quantity audit within bound quotes, NOT a legal truth gate.

Unlike global numeric membership, units, score fractions and boundary operators
are retained. Semantic role/actor/scope equivalence is still reviewer work.
Unparsed digits and ambiguous formats remain explicit; never imply support.
"""
import re
from decimal import Decimal, InvalidOperation

VERSION = 'scoped-lexical-quantity-shadow-v2'
UNITS = {
    'đồng': 'VND', 'vnd': 'VND', 'triệu đồng': 'million_VND',
    'km/h': 'km/h', 'mg/l': 'mg/l', 'miligam/lít': 'mg/l',
    'phút': 'minute', 'giây': 'second', 'giờ': 'hour',
    # Bare ngày is deliberately NOT assumed to mean calendar days.
    'ngày làm việc': 'working_day', 'ngày theo lịch': 'calendar_day',
    'ngày dương lịch': 'calendar_day', 'ngày lịch': 'calendar_day',
    'ngày': 'day', 'tháng': 'month', 'năm': 'year',
    'tuổi': 'age_year', 'điểm': 'point', 'câu': 'question',
    '%': 'percent', 'người': 'person', 'ảnh': 'photo',
    'm': 'metre', 'mét': 'metre',
    'm²': 'square_metre', 'm2': 'square_metre', 'mét vuông': 'square_metre',
    'cm²': 'square_centimetre', 'cm2': 'square_centimetre',
    'centimét vuông': 'square_centimetre',
}
UNIT_PATTERN = '|'.join(re.escape(k).replace(r'\ ', r'\s+') for k in sorted(UNITS, key=len, reverse=True))
MENTION = re.compile(r'(?<![\w.,/+-])(?P<value>[+-]?\d+(?:[.,]\d+)*(?:/\d+)?)\s*(?P<unit>'+UNIT_PATTERN+r')(?!\w)', re.I)
DIGITS = re.compile(r'\d+(?:[.,/]\d+)*')
REFERENCE = re.compile(
    r'(?<!\w)(?P<kind>điều|khoản|phụ\s+lục|mẫu\s+số|trang)\s+'
    r'(?P<digits>\d+(?:[.,/]\d+)*)(?!\w)', re.I)
LEGAL_SYMBOL = re.compile(r'(?<!\w)\d+/\d{4}/(?:QH\d+|NĐ-CP|TT-[A-ZĐ]+)(?!\w)', re.I)
PRESENTATION = re.compile(r'^\s*(?:#{1,6}\s+)?(?P<digits>\d+)[.)]\s+', re.M)


def digit_classifications(text):
    """Lexical hints only: references/list ordinals remain review-visible.

    The marker and symbol must be explicit. No guessing that an unexplained
    isolated integer is a page number, clause, citation, date, or OCR artifact.
    """
    classified = {}
    for match in PRESENTATION.finditer(text):
        classified[match.span('digits')] = {
            'kind': 'presentation_ordinal_candidate', 'context_quote': match[0]}
    for match in REFERENCE.finditer(text):
        classified[match.span('digits')] = {
            'kind': 'reference_candidate', 'marker': match['kind'],
            'context_quote': match[0]}
    for match in LEGAL_SYMBOL.finditer(text):
        for digit in DIGITS.finditer(text, match.start(), match.end()):
            classified[digit.span()] = {
                'kind': 'legal_symbol_candidate', 'context_quote': match[0]}
    return classified


def normalized_value(raw, unit):
    if '/' in raw:
        if raw.count('/') != 1:
            return None
        numerator, denominator = raw.split('/')
        # Fractions remain ordered pairs, not rounded floating point values.
        if unit != 'point' or not numerator.isdigit() or not denominator.isdigit() or int(denominator) == 0:
            return None
        return ('score_fraction', str(int(numerator)), str(int(denominator)))
    if unit == 'VND' and re.fullmatch(r'\d{1,3}(?:\.\d{3})+', raw):
        raw = raw.replace('.', '')
    elif ',' in raw and '.' in raw:
        return None
    elif re.fullmatch(r'\d{1,3}(?:\.\d{3})+', raw):
        # Non-money 1.000 is ambiguous (decimal vs thousands).
        return None
    try:
        value = Decimal(raw.replace(',', '.'))
    except InvalidOperation:
        return None
    if unit == 'million_VND':
        value *= 1000000
    return ('scalar', format(value.normalize(), 'f'))


def comparator(text, start, end):
    before, after = text[max(0, start-45):start].lower(), text[end:end+30].lower()
    prefix = re.search(r'(?<!\w)(không quá|không vượt quá|tối đa|không dưới|ít nhất|tối thiểu|trên|dưới|đủ|từ)\s*$', before)
    suffix = re.match(r'\s*(trở lên|trở xuống)', after)
    ops = {'không quá': 'le', 'không vượt quá': 'le', 'tối đa': 'le',
           'không dưới': 'ge', 'ít nhất': 'ge', 'tối thiểu': 'ge',
           'trên': 'gt', 'dưới': 'lt', 'đủ': 'ge', 'từ': 'ge'}
    if prefix and re.search(r'\b(không|chưa|chẳng)\s*$', before[:prefix.start()]):
        return 'ambiguous'
    if prefix and suffix:
        left, right = ops[prefix[1]], {'trở lên': 'ge', 'trở xuống': 'le'}[suffix[1]]
        return left if left == right else 'ambiguous'
    if prefix:
        return ops[prefix[1]]
    if suffix:
        return {'trở lên': 'ge', 'trở xuống': 'le'}[suffix[1]]
    # A range endpoint without an independently parsed lower bound is uncertain.
    if re.search(r'đến\s*$', before):
        return 'range_endpoint'
    return 'exact_or_unspecified'


def quantities(text):
    if not isinstance(text, str) or len(text) > 20000:
        raise ValueError('numeric_text_budget')
    mentions, covered = [], []
    for m in MENTION.finditer(text):
        unit = UNITS[re.sub(r'\s+', ' ', m['unit'].lower())]
        val = normalized_value(m['value'], unit)
        canonical_unit = 'VND' if unit == 'million_VND' else unit
        op = comparator(text, m.start(), m.end())
        mentions.append({'start': m.start(), 'end': m.end(), 'quote': m[0],
                         'value': val, 'unit': canonical_unit, 'comparator': op,
                         'certain': val is not None and op not in ('ambiguous', 'range_endpoint')})
        covered.append((m.start(), m.end()))
    classified = digit_classifications(text)
    unmapped = [{'start': m.start(), 'end': m.end(), 'quote': m[0],
                 'classification': classified.get(m.span(), {'kind': 'unexplained_digit'})} for m in DIGITS.finditer(text)
                if not any(a <= m.start() and m.end() <= b for a, b in covered)]
    return {'mentions': mentions, 'unmapped_digits': unmapped}


def audit_numeric_bindings(draft_quote, source_quotes):
    if not isinstance(source_quotes, list) or len(source_quotes) > 8:
        raise ValueError('numeric_binding_budget')
    draft = quantities(draft_quote)
    sources = [quantities(s) for s in source_quotes]
    diagnostics = []
    for d in draft['mentions']:
        same = [s for pool in sources for s in pool['mentions']
                if d['value'] is not None and s['value'] == d['value'] and s['unit'] == d['unit']]
        if not d['certain']:
            status = 'unresolved_format_or_operator'
        elif any(s['certain'] and s['comparator'] == d['comparator'] for s in same):
            status = 'lexical_match_not_entailment'
        elif same:
            status = 'operator_or_scope_review_required'
        else:
            status = 'no_same_value_unit_in_bound_quotes'
        diagnostics.append({**d, 'status': status})
    return {'version': VERSION, 'shadow_only': True, 'semantic_role_unverified': True,
            'diagnostics': diagnostics, 'unmapped_draft_digits': draft['unmapped_digits'],
            'requires_review': bool(draft['unmapped_digits']) or any(d['status'] != 'lexical_match_not_entailment' for d in diagnostics),
            'may_override_guard': False}
