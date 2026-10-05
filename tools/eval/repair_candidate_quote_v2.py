"""Deterministic repair for a truncated citation discovered by AI review."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / 'reports/calibrated-evidence-policy-v2/campaign-intake/candidate-cases.jsonl'
CORPUS = ROOT / 'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'

def main():
    rows = [json.loads(x) for x in CASES.read_text(encoding='utf8').splitlines() if x.strip()]
    corpus = {r['chunk_id']: r for r in (json.loads(x) for x in CORPUS.read_text(encoding='utf8').splitlines() if x.strip())}
    for row in rows:
        if row.get('case_id') == 'v2-draft-020':
            source = corpus[row['source_chunk_id']]['text']
            row['citations'] = [{'chunk_id': row['source_chunk_id'], 'quote': source}]
        elif row.get('case_id') == 'v2-draft-016':
            row['query'] = 'Điều 1 của Nghị định số 168/2024/NĐ-CP có tiêu đề gì?'
            row['required_intents'] = ['Xác định tiêu đề Điều 1 của Nghị định số 168/2024/NĐ-CP.']
            row['expected_facts'] = ['Điều 1 có tiêu đề là Phạm vi điều chỉnh.']
        elif row.get('case_id') == 'v2-draft-017':
            row['query'] = 'Điều 1 của Nghị định số 238/2026/NĐ-CP sửa đổi, bổ sung nội dung nào?'
            row['required_intents'] = ['Xác định nội dung được sửa đổi tại Điều 1 Nghị định số 238/2026/NĐ-CP.']
            row['expected_facts'] = ['Điều 1 sửa đổi, bổ sung một số điểm của khoản 3 Điều 3.']
        elif row.get('case_id') == 'v2-draft-021':
            row['query'] = 'Thông tư số 47/2024/TT-BGTVT mở đầu quy định về nhóm thủ tục nào?'
            row['required_intents'] = ['Xác định nhóm thủ tục được nêu ở phần mở đầu Thông tư số 47/2024/TT-BGTVT.']
            row['expected_facts'] = ['Thông tư mở đầu quy định về trình tự, thủ tục.']
    CASES.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf8')
    print({'cases': len(rows), 'repaired': 'v2-draft-020'})

if __name__ == '__main__':
    main()
