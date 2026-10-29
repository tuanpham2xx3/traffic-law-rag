"""Apply explicit human acceptance without rewriting pinned source editions."""
import hashlib
import json
from pathlib import Path

from tools.data.run_amendment_final_review import BASE, load


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = BASE / 'human-acceptance-v1'
    output.mkdir(exist_ok=False)
    source_manifest = Path('reports/reranker-balanced-v1/full-source-review-input-v2/full-source-review-manifest.json')
    sources = load(source_manifest)['sources']
    for source in sources:
        if sha(Path(source['draft_path'])) != source['draft_sha256'] or sha(Path(source['source_pdf'])) != source['source_sha256']:
            raise ValueError('pinned_source_drift:' + source['doc_id'])
    registry_path = BASE / 'integrated-v10/audit/normalized-registry.json'
    registry = load(registry_path)
    appendix_edges = [e for e in registry['edges'] if e['scope_kind'] == 'appendix']
    decisions = [{'edge_id': e['edge_id'], 'source_doc': e['source_doc'],
        'source_provision': e['source_provision'], 'target_doc': e['target_doc'],
        'target_provisions': e['target_provisions'], 'operative_quote_sha256': e['operative_quote_sha256'],
        'source_snapshot_sha256': e['evidence']['snapshot_sha256'],
        'verdict': 'PASS_HUMAN_ACCEPTANCE', 'reviewer': 'user',
        'provenance': 'Explicit chat instruction: all appendices pass; remaining items delegated to agent.',
        'independent_table_fidelity_certified': False, 'legal_closure_complete': False,
        'admitted_to_train': False} for e in appendix_edges]
    source = next(s for s in sources if s['doc_id'] == 'ND-151-2024-PART1')
    original = Path(source['draft_path'])
    raw = original.read_bytes()
    before = 'điểm b khoản 4; điểm b, điểm đ khoản 5 Điều này.'
    after = 'điểm b khoản 4; điểm b, điểm d khoản 5 Điều này.'
    if raw.count(before.encode('utf8')) != 1:
        raise ValueError('locator_patch_not_unique')
    revised = raw.replace(before.encode('utf8'), after.encode('utf8'), 1)
    path = output / 'ND-151-2024-PART1.review-revision.md'
    path.write_bytes(revised)
    patch = {'source_path': str(original), 'source_sha256': source['draft_sha256'],
        'revision_path': str(path), 'revision_sha256': sha(path), 'before': before, 'after': after,
        'exact_replacements': 1, 'reviewer': 'user', 'confirmed_choice': 'd',
        'document': 'ND-151-2024', 'provision': 'Điều12/khoản8', 'physical_pdf_page': 14,
        'source_pdf_sha256': source['source_sha256'],
        'provenance': 'User selected điểm d; original PDF page14 was visually checked.',
        'original_bytes_unchanged': sha(original) == source['draft_sha256'],
        'downstream_rebinding_required': True}
    remaining = load(BASE / 'dd-only-review-v1/agent-decisions.json')
    summary = {'manual_review_gate': 'PASS_USER_REVIEW_COMPLETE',
        'appendix_scope_records_accepted_by_user': len(decisions),
        'dd_cases_resolved': 1, 'ocr_revision_replacements': 1,
        'remaining_manual_requests': 0, 'remaining_dispositions_owned_by_agent': len(remaining),
        'source_pairs_rehashed_unchanged': len(sources),
        'legal_closure_gate': 'STOP_NOT_MET_SOURCE_INTERNAL_REFERENCE_CONFLICT',
        'train_admitted': False, 'production_changed': False,
        'next_action': 'Rebind revised ND151 provenance, rejudge affected labels, and process remaining source closure as agent-owned work; do not ask user to review non-dd items.'}
    for name, data in [('appendix-decisions', decisions), ('dd-revision', patch),
                       ('agent-owned-decisions', remaining), ('summary', summary)]:
        (output / (name + '.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    (output / 'manifest.json').write_text(json.dumps({'inputs': {str(p): sha(p) for p in [source_manifest, registry_path, BASE / 'dd-only-review-v1/agent-decisions.json']},
        'outputs': {p.name: sha(p) for p in output.iterdir() if p.is_file()}}, indent=2), encoding='utf8')
    assert revised.replace(after.encode('utf8'), before.encode('utf8'), 1) == raw
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
