"""Independent original-PDF relation review from pinned corpus; no Gold inputs."""
import argparse
import copy
import json
from pathlib import Path

from tools.eval.build_temporal_metadata_candidate import PINNED_SHA256, load_pinned_rows
from tools.eval.prepare_temporal_source_review import sha, save_new


SOURCE_IDS = (
    'ND-166-2024::dieu_27::khoan_1::0207',
    'LAW-TTATGTDB-2024-P2::dieu_88::khoan_4::0621',
    'TT-79-2024-BCA::dieu_38::khoan_2::diem_a::0335',
    'TT-51-2025-BCA::dieu_1::khoan_2::diem_b::0006',
)


def source(row):
    return {key: row.get(key) for key in ('chunk_id', 'doc_id', 'text', 'page_start', 'page_end',
             'heading_chain', 'title', 'official_symbol', 'source_md', 'source_pdf')} | {
             'text_sha256': sha(row['text'].encode('utf-8'))}


def prepare(root):
    if root.exists():
        raise ValueError('immutable_output_exists')
    rows = load_pinned_rows(Path('reports/production-candidate-20261010/P4/source-corpus.jsonl'))
    lookup = {r['chunk_id']: r for r in rows}
    relations = [
        {'kind': 'transition', 'source_doc': 'ND-166-2024', 'target_doc': 'ND-166-2024',
         'target_provision': 'ND-166-2024::dieu_5::khoan_1',
         'conditions': ['Cơ sở đăng kiểm xe cơ giới được cấp giấy chứng nhận đủ điều kiện hoạt động kiểm định xe cơ giới trước ngày Nghị định này có hiệu lực',
                        'chưa đáp ứng được điều kiện quy định tại khoản 1 Điều 5 của Nghị định này'],
         'transition_until': '2028-12-31'},
        {'kind': 'repeal', 'source_doc': 'LAW-TTATGTDB-2024', 'target_doc': 'NQ-73-2022-QH15',
         'target_provision': None, 'conditions': ['trừ trường hợp quy định tại khoản 7 Điều 89 của Luật này'],
         'transition_until': None},
        {'kind': 'repeal', 'source_doc': 'TT-79-2024-BCA', 'target_doc': 'TT-24-2023-BCA',
         'target_provision': None, 'conditions': ['trừ trường hợp quy định tại khoản 7 Điều 39 Thông tư này'],
         'transition_until': None},
        {'kind': 'amend', 'source_doc': 'TT-51-2025-BCA', 'target_doc': 'TT-79-2024-BCA',
         'target_provision': 'TT-79-2024-BCA::dieu_4::khoan_4',
         'conditions': ['trừ xe có nguồn gốc tịch thu và các loại xe quy định tại khoản 1 Điều này'],
         'transition_until': None},
    ]
    records = []
    for index, (cid, relation) in enumerate(zip(SOURCE_IDS, relations), 1):
        actual = source(lookup[cid])
        for condition in relation['conditions']:
            if condition not in actual['text']:
                raise ValueError('condition_not_in_source')
        relation.update(effective_date_from_source=None, quote=actual['text'])
        supporting = [source(lookup['TT-51-2025-BCA::dieu_1::0002'])] if relation['kind'] == 'amend' else []
        records.append({'id': f'relation_source{index:02}', 'source': actual,
            'expected_relation': relation, 'supporting_sources': supporting,
            'review_status': 'pending_original_pdf_relation_review'})
    root.mkdir(parents=True)
    save_new(root / 'source-selection.json', records)
    save_new(root / 'source-review-manifest.json', {'corpus_sha256': PINNED_SHA256,
        'source_selection_sha256': sha((root / 'source-selection.json').read_bytes()),
        'source_count': 4, 'current_validity_certified': False})
    return records


def _records(root):
    manifest = json.loads((root / 'source-review-manifest.json').read_text(encoding='utf-8'))
    raw = (root / 'source-selection.json').read_bytes()
    if manifest['corpus_sha256'] != PINNED_SHA256 or sha(raw) != manifest['source_selection_sha256']:
        raise ValueError('source_manifest_hash_mismatch')
    return json.loads(raw)


def assemble(root):
    import fitz
    if (root / 'review-jobs.json').exists():
        raise ValueError('immutable_output_exists')
    records = _records(root)
    audit = json.loads((root / 'pdf-source-audit.json').read_text(encoding='utf-8'))
    if audit.get('bounds_metadata_failures') or len(audit['rows']) != 4:
        raise ValueError('pdf_audit_failed')
    pdfs = {r['id']: r for r in audit['rows']}
    images_root = root / 'images'
    images_root.mkdir(exist_ok=True)
    jobs, assembled = [], []
    for record in records:
        pdf = pdfs[record['id']]
        src = record['source']
        if pdf.get('errors') or pdf['citation_id'] != src['chunk_id'] or pdf['source_text_sha256'] != src['text_sha256']:
            raise ValueError('pdf_source_mismatch')
        if (pdf['page_start'], pdf['page_end']) != (src['page_start'], src['page_end']):
            raise ValueError('pdf_page_mismatch')
        path = Path(pdf['pdf_file'])
        if sha(path.read_bytes()) != pdf['pdf_sha256']:
            raise ValueError('pdf_hash_mismatch')
        images = []
        with fitz.open(path) as doc:
            if not 1 <= pdf['page_start'] <= pdf['page_end'] <= len(doc):
                raise ValueError('pdf_page_bounds')
            for page in range(pdf['page_start'], pdf['page_end'] + 1):
                target = images_root / f'{record["id"]}-p{page}.png'
                doc[page - 1].get_pixmap(matrix=fitz.Matrix(1.65, 1.65)).save(target)
                images.append({'case_id': record['id'], 'path': str(target)})
        value = dict(record, pdf_evidence=pdf)
        assembled.append(value)
        prompt = ('Review one legal relation using attached ORIGINAL PDF pages and exact corpus source. '
            'Confirm operative kind, source document, target document/provision, ALL exception/transition '
            'conditions and complete quotation. Supporting source identifies the target of amendment; '
            'validate it on the same original PDF page. Do not infer an absolute effective date from '
            'another clause: effective_date_from_source stays null where this source only refers to '
            'the parent law commencement or states an amendment without a date. Transition deadline '
            'is not whole-document expiry. Return JSON {"reviews":[{"id":...,"verdict":"pass|reject|pending",'
            '"reasons":[specific nonempty reasons],"missing_conditions":[],"source_text_sha256":...,'
            '"relations":[{kind,source_doc,target_doc,target_provision,conditions,transition_until,'
            'effective_date_from_source,quote}]}]}. For pass, relations must equal expected_relation '
            'and match the original PDF; preserve every field and condition exactly. Do not certify '
            'current legal applicability.\n' + json.dumps(value, ensure_ascii=False))
        jobs.append({'id': f'relation_review_{len(jobs)+1:02}', 'case_ids': [record['id']],
            'prompt': prompt, 'images': images})
    save_new(root / 'review-jobs.json', jobs)
    save_new(root / 'assembled-source-pages.json', assembled)
    return jobs


def collect(root, payload):
    records = _records(root)
    jobs = {j['id']: j for j in json.loads((root / 'review-jobs.json').read_text(encoding='utf-8'))}
    reviews, seen, failures = {}, set(), []
    for result in payload.get('results', []):
        jid = result.get('id')
        if jid not in jobs or jid in seen:
            raise ValueError('unknown_or_duplicate_job')
        seen.add(jid)
        if result.get('prompt_sha256') != sha(jobs[jid]['prompt'].encode()):
            raise ValueError('prompt_hash_mismatch')
        if result.get('ok') is not True:
            failures.append(jid)
            continue
        values = (result.get('response') or {}).get('reviews')
        if not isinstance(values, list):
            failures.append(jid)
            continue
        for review in values:
            rid = review.get('id')
            if rid not in jobs[jid]['case_ids'] or rid in reviews:
                raise ValueError('wrong_case_or_duplicate_review')
            reviews[rid] = review
    approved, decisions = [], []
    for record in records:
        review = reviews.get(record['id'], {})
        reasons = review.get('reasons')
        issues = []
        if review.get('verdict') != 'pass':
            issues.append('review_not_pass')
        if not isinstance(reasons, list) or not reasons or any(not isinstance(r, str) or not r.strip() for r in reasons):
            issues.append('review_reasons_incomplete')
        if review.get('missing_conditions') != []:
            issues.append('conditions_incomplete')
        if review.get('source_text_sha256') != record['source']['text_sha256']:
            issues.append('source_hash_mismatch')
        if review.get('relations') != [record['expected_relation']]:
            issues.append('relation_target_or_conditions_mismatch')
        if not issues:
            approved.append(record['source']['chunk_id'])
        decisions.append({'id': record['id'], 'source_chunk_id': record['source']['chunk_id'],
            'source_text_sha256': record['source']['text_sha256'], 'approved': not issues,
            'issues': issues, 'review': copy.deepcopy(review),
            'relations': [record['expected_relation']] if not issues else [],
            'supporting_sources': record['supporting_sources']})
    missing = sorted(set(jobs) - seen)
    return {'version': 'temporal-source-relation-review-v1', 'corpus_sha256': PINNED_SHA256,
        'gate': 'PASS_SOURCE_RELATIONS' if len(approved) == 4 and not failures and not missing else 'STOP_NOT_MET',
        'approved_source_ids': approved, 'current_validity_certified': False,
        'human_certified': False, 'provider_model': payload.get('model'),
        'missing_jobs': missing, 'failed_jobs': failures, 'rows': decisions}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--stage', choices=['prepare', 'assemble', 'collect'], required=True)
    parser.add_argument('--results', type=Path)
    args = parser.parse_args()
    if args.stage == 'prepare':
        print(json.dumps({'sources': len(prepare(args.root))}))
    elif args.stage == 'assemble':
        print(json.dumps({'jobs': len(assemble(args.root))}))
    else:
        path = args.results or args.root / 'review-local-pro-low-results.json'
        report = collect(args.root, json.loads(path.read_text(encoding='utf-8')))
        report['provider_results_file_sha256'] = sha(path.read_bytes())
        save_new(args.root / 'relation-source-review-report.json', report)
        print(json.dumps({k: v for k, v in report.items() if k != 'rows'}))


if __name__ == '__main__':
    main()
