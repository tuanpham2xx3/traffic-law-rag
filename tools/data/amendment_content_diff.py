"""Display-only cosmetic-normalized content differences; never alters source."""
import difflib
import html
import re
import unicodedata

from tools.data.triage_amendment_targets import cosmetic_key


def strip_markdown_table_markup(text):
    # Legacy article packets have already collapsed line breaks. A Markdown
    # alignment row is explicit evidence that their pipes are table syntax.
    if re.search(r'\|(?:\s*:?-{3,}:?\s*\|){2,}', text):
        text = re.sub(r'\|(?:\s*:?-{3,}:?\s*\|){2,}', ' ', text)
        text = text.replace('|', ' ')
    lines = []
    for line in text.splitlines(keepends=True):
        if re.match(r'^\s*\|.*\|\s*$', line):
            if re.fullmatch(r'\s*\|(?:\s*:?-+:?\s*\|){2,}\s*', line):
                continue
            # Keep column boundaries as spaces: 1 | 2 must not become 12.
            line = line.replace('|', ' ')
        lines.append(line)
    return ''.join(lines)


def display_excerpt(raw, key_start, key_end, context=45):
    """Map cosmetic-key character spans to readable source text for UI only."""
    raw = unicodedata.normalize('NFC', raw)
    offsets = []
    for match in re.finditer(r'\S+|\s+', raw):
        part = match.group()
        if part.isspace():
            if match.start() and match.end() < len(raw) and raw[match.start()-1].isdigit() and raw[match.end()].isdigit():
                offsets.append(match.start())
        else:
            offsets.extend(match.start()+i for i, char in enumerate(part) if char not in '“”‘’"\'')
    if not offsets:
        return '', '', ''
    start = offsets[min(key_start, len(offsets)-1)] if key_start < len(offsets) else len(raw)
    end = offsets[min(key_end-1, len(offsets)-1)]+1 if key_end > key_start else start
    clean = lambda text: re.sub(r'\s+', ' ', text)
    return clean(raw[max(0,start-context):start]), clean(raw[start:end]), clean(raw[end:end+context])


def content_diff(ocr, web, *, aligned=False, allow_context=False):
    if not aligned or not ocr or not web:
        return {'status': 'unaligned', 'hunks': [], 'normalization': 'cosmetic_key-v1'}
    ocr, web = strip_markdown_table_markup(ocr), strip_markdown_table_markup(web)
    left, right = cosmetic_key(ocr), cosmetic_key(web)
    if left == right or (allow_context and right in left):
        return {'status': 'equivalent_in_compared_scope', 'hunks': [], 'normalization': 'cosmetic_key-v1'}
    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    if allow_context:
        blocks = [block for block in matcher.get_matching_blocks() if block.size >= 12]
        if blocks and blocks[0].b <= 20 and blocks[-1].b + blocks[-1].size >= len(right) - 20:
            first, last = blocks[0], blocks[-1]
            start = max(0, first.a - first.b)
            end = min(len(left), last.a + last.size + len(right) - last.b - last.size)
            # Keep the raw full source for provenance; align only the display
            # span when both ends of the target have independent text anchors.
            offsets = []
            for match in re.finditer(r'\S+|\s+', unicodedata.normalize('NFC', ocr)):
                if match.group().isspace():
                    if match.start() and match.end() < len(ocr) and ocr[match.start()-1].isdigit() and ocr[match.end()].isdigit():
                        offsets.append(match.start())
                else:
                    offsets.extend(match.start()+i for i,ch in enumerate(match.group()) if ch not in '“”‘’"\'')
            normalized_ocr = unicodedata.normalize('NFC', ocr)
            if offsets and end > start and end <= len(offsets):
                ocr = normalized_ocr[offsets[start]:offsets[end-1]+1]
                left = cosmetic_key(ocr)
                matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
    if matcher.ratio() < .45:
        return {'status': 'unaligned', 'hunks': [], 'normalization': 'cosmetic_key-v1'}
    hunks = []
    for operation, a, b, c, d in matcher.get_opcodes():
        if operation == 'equal':
            continue
        # Outside a target segment is surrounding context, not an OCR omission.
        if allow_context and operation == 'delete' and (c == 0 or c == len(right)):
            continue
        hunks.append({'ocr': left[a:b], 'tvpl': right[c:d],
            'before': right[max(0, c - 45):c], 'after': right[d:d + 45],
            'ocr_display': display_excerpt(ocr, a, b), 'tvpl_display': display_excerpt(web, c, d)})
    return {'status': 'content_difference_candidates' if hunks else 'equivalent_in_compared_scope',
            'hunks': hunks, 'normalization': 'cosmetic_key-v1'}


def render_diff(result, side):
    if result['status'] == 'equivalent_in_compared_scope':
        return '<p class="diff-same">Không phát hiện khác nội dung trong phạm vi so sánh; đã bỏ khác biệt hình thức.</p>'
    if result['status'] == 'unaligned':
        return '<p class="diff-unknown">Chưa căn chỉnh đủ cùng phạm vi/nguồn; chưa thể kết luận khác nội dung. Không đưa toàn văn chưa ghép thành danh sách lỗi.</p>'
    output = []
    automatic = [h for h in result['hunks'] if basic_resolution(h)]
    manual = [h for h in result['hunks'] if not basic_resolution(h)]
    if automatic:
        output.append('<p class="diff-same">Agent đã xử lý phân loại ' + str(len(automatic)) + ' lỗi chữ cơ bản; không yêu cầu duyệt lại. Nguồn gốc giữ nguyên để truy vết.</p>')
    for i, h in enumerate(manual, 1):
        before, changed, after = h[side + '_display']
        output.append('<div class="diff-hunk"><small>Khác biệt ' + str(i) + '</small><p>' +
            html.escape(before) + '<mark>' + html.escape(changed or '[không có]') + '</mark>' +
            html.escape(after) + '</p></div>')
    return ''.join(output)


def basic_resolution(hunk):
    """Narrow reviewer decisions, never source rewrites or locator changes."""
    before, changed, after = hunk['ocr_display']
    _, replacement, _ = hunk['tvpl_display']
    if {changed, replacement} == {'d', 'đ'}:
        return None
    # Explicit lexical contexts only: no broad accent stripping, no numbers,
    # operators or structural point-letter repair.
    pairs = [
        ('chỉ phí', 'chi phí'), ('số gốc', 'sổ gốc'), ('số TAD', 'sổ TAD'),
        ('bao gôm', 'bao gồm'), ('phân công việc', 'phần công việc'),
        ('kế từ', 'kể từ'), ('thầm quyền', 'thẩm quyền'),
        ('để nghị', 'đề nghị'), ('xây ra', 'xảy ra'), ('băng văn bản', 'bằng văn bản'),
        ('kinh doanh địch vụ', 'kinh doanh dịch vụ'), ('trụ sở chỉ nhánh', 'trụ sở chi nhánh'),
    ]
    left = before + changed + after
    right_before, right_changed, right_after = hunk['tvpl_display']
    right = right_before + right_changed + right_after
    for wrong, corrected in pairs:
        if wrong in left and corrected in right and left.count(wrong) == 1:
            if changed and replacement and not any(c.isdigit() for c in changed + replacement):
                return {'reviewer': 'Codex', 'kind': 'unambiguous_lexical_correction',
                    'wrong_phrase': wrong, 'corrected_phrase': corrected,
                    'direction': 'OCR_to_saved_TVPL', 'source_modified': False}
    return None
