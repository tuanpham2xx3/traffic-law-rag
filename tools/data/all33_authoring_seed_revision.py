"""Remove relation-protected TT73; replace with reviewed non-protected facts."""
import json
from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_authoring_fact_seeds import FACTS, main as seeds
from tools.data.all33_authoring_novelty import main as novelty


def main():
    old = ROOT / 'reports/all33-source-scope-review-v1/source-scope-approved-units.jsonl'
    packet = ROOT / 'reports/all33-slot-source-review-v3/source-review-packet.jsonl'
    rows = [r for r in load_jsonl(old) if r['unit']['instrument_id'] != 'TT-73-2024-BCA']
    reasons = {
        'SR-065': 'Phù hiệu XE TẢI và vị trí dán cho đúng nhóm xe tại khoản 6; không suy thành phù hiệu xe bốn bánh.',
        'SR-069': 'Nghĩa vụ báo tin khi phát hiện hư hỏng/xâm hại công trình hoặc lấn chiếm hành lang; khác trình báo sau tai nạn.',
    }
    for r in load_jsonl(packet):
        if r['review_id'] in reasons:
            r = dict(r, approved_fact_scope=reasons[r['review_id']], semantic_verdict='SOURCE_SCOPE_APPROVED', reviewer='Codex /root')
            rows.append(r)
    assert len(rows) == 50
    out = ROOT / 'reports/all33-source-scope-review-v2'
    write_stage(out, {'source-scope-approved-units.jsonl': rows,
                     'summary.json': {'approved_scopes': 50, 'removed_protected': ['SR-030', 'SR-044'],
                                      'replacement_scopes': reasons, 'authoring_authorized': False,
                                      'review_is_independent': False}},
                schema='reviewed50-protected-revision-v2', inputs=[old, packet], passed=True)
    facts = {k: v for k, v in FACTS.items() if k not in {30, 44}}
    facts[65] = 'Xe đầu kéo kéo rơ moóc hoặc sơ mi rơ moóc kinh doanh hàng hóa, xe tải kinh doanh hàng hóa thông thường và taxi tải phải có phù hiệu XE TẢI, dán cố định tại góc trên bên phải ngay sát dưới Tem kiểm định, mặt trong kính chắn gió phía trước.'
    facts[69] = 'Khi phát hiện công trình đường bộ hư hỏng hoặc bị xâm hại, hành lang an toàn bị lấn chiếm, tổ chức, cá nhân phải kịp thời thông báo cho Ủy ban nhân dân cấp xã, cơ quan quản lý đường bộ hoặc cơ quan công an gần nhất.'
    dest = ROOT / 'reports/all33-authoring-fact-seeds-v2'
    seeds(reviewed_path=out / 'source-scope-approved-units.jsonl', facts=facts, out=dest)
    novelty(seed_path=dest / 'fact-seeds.jsonl', out=ROOT / 'reports/all33-authoring-novelty-v2')


if __name__ == '__main__':
    main()
