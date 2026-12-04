"""Create a hash-pinned corrected revision of the source-relative next-50 draft.
The prior draft and its review are immutable inputs; this derivative changes only
10 cases identified by the independent semantic review.
"""
from __future__ import annotations
import hashlib, json
from pathlib import Path

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
SOURCE = 'source-relative-question-next50-draft-v1'
REVIEW = 'source-relative-question-next50-review-v1'
OUTPUT = 'source-relative-question-next50-draft-v2'

# Preserve each exact source quote and revise only the unsupported wording/facts.
FIXES = {
    'next50-005': {
        'query': 'Theo đoạn này, người nước ngoài nhập cảnh theo diện đơn phương miễn thị thực phải đáp ứng yêu cầu gì về thời hạn hộ chiếu?',
        'topic': 'procedures_documents',
        'facts': ['Hộ chiếu phải còn thời hạn sử dụng ít nhất 06 tháng.'],
    },
    'next50-006': {
        'query': 'Theo khoản này, những khoản nào phải được hạch toán tách biệt liên quan đến bảo hiểm bắt buộc?',
        'facts': ['Các khoản được hạch toán tách biệt gồm doanh thu phí bảo hiểm, hoa hồng đại lý bảo hiểm, bồi thường bảo hiểm và chi phí liên quan đến bảo hiểm bắt buộc.'],
    },
    'next50-011': {
        'query': 'Phần sửa đổi liệt kê những công việc nào liên quan đến hệ thống thông tin quản lý, giám sát đào tạo lái xe?',
        'facts': ['Đoạn này liệt kê việc đầu tư, bảo trì, nâng cấp hệ thống tại cơ sở đào tạo; tiếp nhận và tổ chức thực hiện phần mềm ứng dụng do Cục Đường bộ Việt Nam chuyển giao; truyền đầy đủ dữ liệu tại các điểm a, b, g, h khoản 1 Điều 25 về Sở Xây dựng.'],
    },
    'next50-021': {
        'query': 'Điểm sửa đổi nêu những nội dung nào về vận tải hành khách công cộng bằng xe buýt để đề xuất, xây dựng và báo cáo Ủy ban nhân dân cấp tỉnh?',
        'facts': [
            'Nội dung thứ nhất là chính sách hỗ trợ của Nhà nước nhằm khuyến khích phát triển vận tải hành khách công cộng bằng xe buýt trên địa bàn.',
            'Nội dung thứ hai là việc đấu thầu hoặc đặt hàng dịch vụ công ích cho tuyến xe buýt được ngân sách nhà nước hỗ trợ trong danh mục mạng lưới tuyến đã công bố.',
            'Nội dung thứ ba là quy trình đặt hàng khai thác tuyến buýt nội tỉnh, liên tỉnh và tuyến dùng xe ô tô thoáng nóc chở khách du lịch không được ngân sách nhà nước hỗ trợ trong danh mục mạng lưới tuyến đã công bố.',
        ],
    },
    'next50-029': {
        'query': 'Đoạn này nêu những việc gì liên quan đến tập huấn lái xe, nhân viên phục vụ và thẻ nhận dạng?',
        'facts': [
            'Có nội dung phối hợp với Sở Xây dựng tổ chức tập huấn nghiệp vụ vận tải cho lái xe kinh doanh vận tải.',
            'Khi có nhân viên phục vụ trên xe, có nội dung tự xây dựng chương trình và tập huấn theo yêu cầu kinh doanh.',
            'Có nội dung cấp thẻ nhận dạng lái xe cho lái xe.',
        ],
    },
    'next50-032': {
        'query': 'Khi giải quyết bảo hiểm xe cơ giới, giấy tờ nào có thể dùng để chứng minh đăng ký hoặc nguồn gốc xe?',
        'facts': ['Có thể dùng giấy chứng nhận đăng ký xe hoặc bản sao kèm giấy biên nhận của tổ chức tín dụng đang giữ bản chính; nếu không có giấy đăng ký thì dùng chứng từ chuyển quyền sở hữu và chứng từ nguồn gốc xe.'],
    },
    'next50-033': {
        'query': 'Phần sửa đổi quy định việc tiếp nhận phần mềm nào và truyền dữ liệu gì về Sở Xây dựng trước thời điểm nào?',
        'facts': ['Đoạn quy định tiếp nhận, tổ chức thực hiện phần mềm ứng dụng phục vụ quản lý cấp chứng chỉ bồi dưỡng do Cục Đường bộ Việt Nam chuyển giao, đồng thời truyền dữ liệu tại điểm a khoản 4 Điều 25 về Sở Xây dựng trước ngày 01 tháng 07 năm 2026.'],
    },
    'next50-043': {
        'query': 'Những nhóm xe nào phải lắp thiết bị giám sát hành trình theo đoạn quy định này?',
        'facts': ['Xe ô tô kinh doanh vận tải, xe ô tô đầu kéo, xe cứu thương và xe cứu hộ giao thông đường bộ phải lắp thiết bị giám sát hành trình đáp ứng quy chuẩn kỹ thuật quốc gia.'],
    },
    'next50-045': {
        'query': 'Xe ô tô kinh doanh vận tải hành khách theo hợp đồng có niên hạn tối đa bao lâu theo cự ly hành trình; riêng xe dưới 8 chỗ dùng hợp đồng điện tử thì sao?',
        'facts': [
            'Xe hoạt động trên hành trình có cự ly trên 300 ki-lô-mét có niên hạn không quá 15 năm.',
            'Xe hoạt động trên hành trình có cự ly từ 300 ki-lô-mét trở xuống có niên hạn không quá 20 năm.',
            'Xe ô tô kinh doanh vận tải hành khách theo hợp đồng dưới 08 chỗ, không kể chỗ người lái, sử dụng hợp đồng điện tử có niên hạn không quá 12 năm.',
        ],
    },
    'next50-050': {
        'query': 'Với chuyến đi tính cước bằng đồng hồ, đoạn này yêu cầu gì về đồng hồ, thiết bị in hoặc phiếu thu và hóa đơn điện tử?',
        'facts': [
            'Đồng hồ tính tiền phải được cơ quan có thẩm quyền về đo lường kiểm định và kẹp chì; trên xe phải có thiết bị in hóa đơn hoặc phiếu thu tiền kết nối với đồng hồ.',
            'Đồng hồ và thiết bị in phải được gắn cố định ở vị trí hành khách dễ quan sát; lái xe phải lập hóa đơn điện tử gửi cho hành khách khi kết thúc hành trình.',
        ],
    },
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build(root: Path | None = None) -> dict:
    root = root or Path(__file__).resolve().parents[2]
    base = root / H
    source_dir, review_dir, out = base / SOURCE, base / REVIEW, base / OUTPUT
    if out.exists():
        raise FileExistsError(out)
    # The historical v1 authoring scripts have since been corrected; keep v1
    # bytes immutable and distinguish that code-pin drift from data changes.
    # Recheck all v1 outputs and every non-code input against the historical pin.
    parent_manifest = json.loads((source_dir / 'manifest.json').read_text(encoding='utf-8'))
    review_manifest = json.loads((review_dir / 'manifest.json').read_text(encoding='utf-8'))
    changed_historical_code = []
    for folder, manifest in ((source_dir, parent_manifest), (review_dir, review_manifest)):
        for group in ('outputs', 'inputs'):
            for name, expected in manifest.get(group, {}).items():
                path = Path(name) if Path(name).is_absolute() else folder / name
                actual = sha(path) if path.exists() else None
                if actual != expected:
                    if group == 'inputs' and Path(name).name in {'author_source_relative_next50.py', 'amendment_question_coverage_wave.py'}:
                        changed_historical_code.append({'path': str(path.resolve()), 'historical_sha256': expected, 'current_sha256': actual})
                    else:
                        raise ValueError({'historical_manifest_mismatch': str(path), 'expected': expected, 'actual': actual})
    source_path = source_dir / 'questions.jsonl'
    raw_lines = source_path.read_text(encoding='utf-8-sig').splitlines()
    rows = [json.loads(line) for line in raw_lines if line.strip()]
    if len(rows) != 50 or len({r['case']['id'] for r in rows}) != 50:
        raise ValueError('source_draft_must_have_50_unique_questions')
    seen = set()
    for row in rows:
        case = row['case']; ident = case['id']
        if ident not in FIXES:
            continue
        fix = FIXES[ident]
        if len(fix['facts']) != len(case['required_facts']):
            raise ValueError(f'fact_count_changed_without_quote_rebinding:{ident}')
        case['query'] = fix['query']
        if 'topic' in fix:
            case['topic'] = fix['topic']
            row['packet']['topic'] = fix['topic']
        for fact, old in zip(fix['facts'], case['required_facts']):
            old['fact'] = fact
        row['semantic_review'] = 'pending_independent_review_v2'
        row['train_admitted'] = False
        row['packet']['train_admitted'] = False
        row['packet']['eligibility']['train_admitted'] = False
        seen.add(ident)
    if seen != set(FIXES):
        raise ValueError({'missing_revision_targets': sorted(set(FIXES) - seen)})
    from tokenizers import Tokenizer
    from tools.data.amendment_question_worker import validate_case
    tokenizer_path = next(Path(name) for name in parent_manifest['inputs'] if name.endswith('tokenizer.json'))
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=384, strategy='longest_first')
    for row in rows:
        errors, visible = validate_case(row['packet'], row['case'], tokenizer)
        if errors or visible != row['source_visible']:
            raise ValueError({'local_gate_failed': row['case']['id'], 'issues': errors, 'visible_match': visible == row['source_visible']})
    out.mkdir(parents=True)
    qpath = out / 'questions.jsonl'
    qpath.write_text(''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows), encoding='utf-8', newline='\n')
    # Keep the original human-readable packet but point out it is superseded;
    # its content remains an immutable record of v1 and is not copied as current.
    (out / 'revision-notes.json').write_text(json.dumps({
        'revision': OUTPUT, 'parent_draft': SOURCE, 'parent_review': REVIEW,
        'corrected_questions': sorted(FIXES), 'corrections': {
            'next50-005': 'topic corrected to procedures_documents',
            'next50-006': 'removed unsupported actor attribution',
            'next50-011': 'removed unsupported actor attribution; neutralized facts',
            'next50-021': 'removed unsupported Sở Xây dựng actor attribution',
            'next50-029': 'removed unsupported transport-operator attribution',
            'next50-032': 'removed unsupported insurance-claim purpose',
            'next50-033': 'identified transferred item as application software; retained data/date facts',
            'next50-043': 'removed legal locator absent from runtime passage',
            'next50-045': 'clarified electronic contract instead of ambiguous “xe điện tử”',
            'next50-050': 'removed unsupported taxi scope',
        }, 'review_status': 'pending_independent_review', 'train_admitted': 0,
        'provider_calls': 0, 'historical_code_pin_drift': changed_historical_code,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    inp = {
        str(source_path.resolve()): sha(source_path),
        str((source_dir / 'manifest.json').resolve()): sha(source_dir / 'manifest.json'),
        str((review_dir / 'reviews.jsonl').resolve()): sha(review_dir / 'reviews.jsonl'),
        str((review_dir / 'manifest.json').resolve()): sha(review_dir / 'manifest.json'),
        str(Path(__file__).resolve()): sha(Path(__file__).resolve()),
    }
    # Carry only verified data/model pins. Historical authoring-code drift is
    # explicitly recorded above and is not falsely re-pinned as current code.
    for name, digest in parent_manifest.get('inputs', {}).items():
        if Path(name).name in {'author_source_relative_next50.py', 'amendment_question_coverage_wave.py'}:
            continue
        inp[name] = digest
    outputs = {p.name: sha(p) for p in out.iterdir() if p.is_file()}
    manifest = {'inputs': inp, 'outputs': outputs, 'parent_draft': SOURCE,
                'parent_review': REVIEW, 'train_admitted': False, 'provider_calls': 0}
    (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return {'revision': OUTPUT, 'questions': len(rows), 'corrected': len(seen), 'train_admitted': 0, 'provider_calls': 0}

if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False))
