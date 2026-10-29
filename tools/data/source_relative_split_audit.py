"""Read-only protected-scope audit and proposed amendment component split.

Authoring eligibility is not TRAIN admission. This revision keeps every new
family in quarantine while recording exact groups for a later label-bound
admission revision.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from typing import Any

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
PROTECTED = {'gold_blocked', 'validation', 'test', 'heldout'}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def base_doc(doc: str) -> str:
    return re.sub(r'-PART\d+$', '', doc, flags=re.I)


def body(text: str) -> str:
    return ' '.join(text.casefold().split())


def graph_components(edges: list[dict]) -> tuple[dict[str, str], dict[str, set[str]]]:
    adjacency: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        a, b = base_doc(edge.get('source_doc', '')), base_doc(edge.get('target_doc', ''))
        if a and b:
            adjacency[a].add(b); adjacency[b].add(a)
    owners, members = {}, {}
    for start in sorted(adjacency):
        if start in owners:
            continue
        stack, seen = [start], set()
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current); stack.extend(adjacency[current] - seen)
        component = 'amendment-doc-group::' + min(seen)
        members[component] = seen
        owners.update({doc: component for doc in seen})
    return owners, members


def audit_scope(*, questions: list[dict], old_split: list[dict], old_components: list[dict],
                expansion_split: list[dict], eligible: list[dict], blocked: list[dict],
                edges: list[dict], evaluation: list[dict], core: list[dict]) -> dict:
    protected_families = {r['canonical_family'] for r in old_split
                          if r.get('canonical_family') and r.get('split') in PROTECTED}
    explicit_gold = {f for c in old_components for f in c.get('gold_members', [])}
    protected_families |= explicit_gold
    for component in old_components:
        if component.get('split') in PROTECTED:
            protected_families.update(component.get('families', []))
    eval_families = {c['canonical_family'] for q in evaluation for c in q.get('candidates', [])
                     if c.get('canonical_family')}
    protected_families |= eval_families
    protected_docs = {base_doc(f.split('::', 1)[0]) for f in protected_families}
    owners, groups = graph_components(edges)
    eligible_set = {r['canonical_family'] for r in eligible}
    blocked_set = {r['canonical_family'] for r in blocked}
    decisions: dict[str, list[dict]] = defaultdict(list)
    for row in expansion_split:
        if row.get('canonical_family'):
            decisions[row['canonical_family']].append(row)
    split_by_core_chunk = {r['chunk_id']: r for r in old_split}
    core_by_body: dict[str, list[dict]] = defaultdict(list)
    for chunk in core:
        key = body(chunk.get('text', ''))
        if key:
            core_by_body[key].append(chunk)
    results, issues = [], []
    for row in questions:
        p, case = row['packet'], row['case']; family = p['canonical_family']
        doc = base_doc(family.split('::', 1)[0])
        component = owners.get(doc, 'source-doc-group::' + doc)
        component_docs = groups.get(component, {doc})
        witnesses = sorted(component_docs & protected_docs)
        matches = core_by_body.get(body(p['source']['passage']), [])
        protected_matches = [m['chunk_id'] for m in matches
                             if (split_by_core_chunk.get(m['chunk_id']) or {}).get('split') in PROTECTED]
        reasons = []
        if family in protected_families: reasons.append('direct_protected_family_overlap')
        if witnesses: reasons.append('protected_document_in_amendment_component')
        if protected_matches: reasons.append('exact_body_matches_protected_core_chunk')
        if family not in eligible_set or family in blocked_set: reasons.append('source_relative_family_not_eligible')
        actual = decisions.get(family, [])
        if not actual: reasons.append('family_absent_from_authoritative_expansion_split')
        current_splits = sorted({r.get('split') for r in actual})
        if any(s in PROTECTED for s in current_splits): reasons.append('current_split_is_protected')
        protected_clear = not reasons
        results.append({'id': case['id'], 'canonical_family': family,
                        'component_id': component, 'component_documents': sorted(component_docs),
                        'protected_document_witnesses': witnesses,
                        'direct_protected_family_overlap': family in protected_families,
                        'exact_core_body_matches': [m['chunk_id'] for m in matches],
                        'protected_exact_core_body_matches': protected_matches,
                        'current_split_values': current_splits,
                        'protected_scope_clear': protected_clear, 'issues': reasons,
                        'required_split_action': 'create_label_bound_train_split_revision' if protected_clear else 'retain_quarantine',
                        'train_admitted': False})
        issues.extend(f"{case['id']}:{reason}" for reason in reasons)
    component_records = []
    for component, docs in sorted(groups.items()):
        families = sorted(f for f in decisions if base_doc(f.split('::', 1)[0]) in docs)
        component_records.append({'component_id': component, 'documents': sorted(docs), 'families': families,
                                  'external_documents': sorted(docs - {base_doc(f.split('::', 1)[0]) for f in families}),
                                  'protected_document_witnesses': sorted(docs & protected_docs),
                                  'split': 'quarantine', 'train_admitted': False})
    return {'gate': 'PASS_SOURCE_RELATIVE_PROTECTED_SCOPE_AUDIT' if not issues else 'STOP_NOT_MET_SOURCE_RELATIVE_SPLIT',
            'passed': not issues, 'rows': len(results), 'protected_scope_clear_rows': sum(r['protected_scope_clear'] for r in results),
            'direct_protected_overlap': sum(r['direct_protected_family_overlap'] for r in results),
            'relation_protected_overlap': sum(bool(r['protected_document_witnesses']) for r in results),
            'protected_body_matches': sum(bool(r['protected_exact_core_body_matches']) for r in results),
            'authoritative_train_rows_now': sum(r['current_split_values'] == ['train'] for r in results),
            'rows_requiring_new_split_revision': sum(r['current_split_values'] != ['train'] for r in results),
            'gold_registry_explicit_families': len(explicit_gold),
            'issues': issues, 'train_admitted': False, 'ready_for_training': False,
            'limitations': ['Current expansion split remains authoritative and quarantined.',
                           'This audit does not admit positive or negative examples.',
                           'Document-connected relation protection is conservative; no old protected component was weakened.'],
            'per_question': results, 'proposed_components': component_records}


def run(root: Path, output: Path) -> dict:
    if output.exists(): raise FileExistsError(output)
    paths = {'questions': root/H/'source-relative-question-codex-v1/questions.jsonl',
             'old_split': root/'reports/reranker-balanced-v1/P1-split-v3/split-decisions.json',
             'old_components': root/'reports/reranker-balanced-v1/P1-split-v3/component-registry.json',
             'expansion_split': root/H/'train-split-v2/split-decisions.json',
             'eligible': root/H/'source-relative-authoring-eligibility-v2/eligible-authoring-families.jsonl',
             'blocked': root/H/'source-relative-authoring-eligibility-v2/blocked-families.jsonl',
             'edges': root/H/'final-acceptance-v13/all-edge-dispositions.json',
             'evaluation': root/H/'eval-rebind-v8/candidate-pairs.jsonl',
             'core': root/'reports/reranker-source-correction-20261027/candidate-v5/source-corpus.candidate.jsonl'}
    load = lambda p: json.loads(p.read_text(encoding='utf-8'))
    jsonl = lambda p: [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
    # Verify the exact source-group/Gold outputs and the source-relative/eval
    # bindings before reasoning about new admission; never export old stages.
    from tools.data.amendment_train_promotion import _verify_manifest
    verify_dirs = [root/'reports/reranker-balanced-v1/P1-split-v3', root/H/'train-split-v2',
                   root/H/'source-relative-authoring-eligibility-v2', root/H/'eval-rebind-v8',
                   root/H/'source-relative-question-codex-v1']
    manifest_errors = [error for folder in verify_dirs for error in _verify_manifest(root, folder)]
    if manifest_errors: raise ValueError('pinned_manifest_mismatch:' + repr(manifest_errors))
    result = audit_scope(**{k: (load(p) if k in {'old_split','old_components','expansion_split','edges'} else jsonl(p))
                            for k,p in paths.items()})
    output.mkdir(parents=True)
    for filename, value in [('per-question.json', result.pop('per_question')),
                            ('proposed-component-registry.json', result.pop('proposed_components')),
                            ('summary.json', result)]:
        (output/filename).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest = {'schema':'source-relative-split-audit-v1','inputs':{str(p.resolve()):sha(p) for p in paths.values()},
                'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return result


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    print(json.dumps(run(Path(__file__).resolve().parents[2],a.output.resolve()),indent=2))
