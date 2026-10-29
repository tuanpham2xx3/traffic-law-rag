"""Create-only article-scoped authoring eligibility; never certifies current law."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')


def article(value: str) -> str | None:
    match = re.search(r'Điều\s*(\d+[a-z]?)', value, re.I)
    return 'dieu_' + match.group(1).lower() if match else None


def family(doc: str, provision: str) -> str | None:
    unit = article(provision)
    return re.sub(r'-PART\d+$', '', doc) + '::' + unit if unit else None


def audit(prior: list[dict], edges: list[dict], quarantine: list[dict], packets: list[dict],
          registry_edges: list[dict]) -> dict:
    """Source promotion/temporal closure is not a literal-source authoring gate."""
    blockers: dict[str, list[str]] = {}
    mapping = []
    unresolved = []
    by_id = {p['id']: p for p in packets}
    by_edge = {e['edge_id']: e for e in registry_edges}
    def block(doc, provision, reason):
        key = family(doc, provision)
        if key:
            blockers.setdefault(key, []).append(reason)
        elif 'phụ lục' not in provision.lower() and 'mẫu' not in provision.lower():
            unresolved.append({'document': doc, 'provision': provision, 'reason': reason})
        return key
    for e in edges:
        if e.get('source_scope_verdict') != 'verified_scope':
            block(e['source_doc'], e.get('source_provision', ''), 'source_scope_unverified:' + e['edge_id'])
    for q in quarantine:
        identifier = q['packet_id']
        packet = by_id.get(identifier)
        if packet:
            doc, provision = packet.get('document', ''), packet.get('provision', '')
            kind = packet.get('kind')
            key = None if kind == 'appendix_payload' else block(doc, provision, 'quarantined_payload:' + identifier)
            mapping.append({'packet_id': identifier, 'document': doc, 'provision': provision,
                            'canonical_family': key, 'mapping': 'appendix_outside_article_authoring' if kind == 'appendix_payload' else 'exact_packet_article'})
        elif identifier in by_edge:
            e = by_edge[identifier]
            # A quarantined replacement payload is located at the target scope;
            # source operative clause is separately guarded by edge source verdict.
            targets = e.get('target_provisions') or []
            block(e['source_doc'], e.get('source_provision', ''), 'quarantined_replacement_source:' + identifier)
            if not targets:
                unresolved.append({'packet_id': identifier, 'reason': 'missing_target_scope'})
            for provision in targets:
                key = block(e['target_doc'], provision, 'quarantined_payload:' + identifier)
                mapping.append({'packet_id': identifier, 'document': e['target_doc'], 'provision': provision,
                                'canonical_family': key, 'mapping': 'registry_target_article' if key else 'appendix_outside_article_authoring'})
        else:
            unresolved.append({'packet_id': identifier, 'reason': 'unmapped_quarantine'})
    eligible, blocked = [], []
    for row in prior:
        key = row['canonical_family']
        protected = row.get('disposition') in {'blocked_gold_or_heldout', 'blocked_relation_to_protected_component'}
        reasons = list(blockers.get(key, []))
        if protected:
            reasons.append(row['reason'])
        if unresolved:
            reasons.append('unmapped_quarantine_or_source_scope')
        result = {**row, 'source_relative_only': True, 'current_law_certified': False,
                  'train_admitted': False, 'prior_disposition': row.get('disposition'),
                  'issues': sorted(set(reasons))}
        if reasons:
            result['disposition'] = 'blocked_source_relative_authoring'
            blocked.append(result)
        else:
            result.update(disposition='eligible_source_relative_authoring',
                          reason='accepted_source_article_without_scoped_block_or_protected_component')
            eligible.append(result)
    return {'gate': 'PASS_SOURCE_RELATIVE_AUTHORING_SCOPE' if not unresolved else 'STOP_NOT_MET_SOURCE_RELATIVE_SCOPE',
            'passed': not unresolved, 'source_relative_only': True, 'current_law_certified': False,
            'train_admitted': False, 'eligible_count': len(eligible), 'blocked_count': len(blocked),
            'protected_component_or_direct_count': sum(r.get('disposition') in {'blocked_gold_or_heldout', 'blocked_relation_to_protected_component'} for r in prior),
            'blocked_article_count': len(blockers), 'unresolved_mappings': unresolved,
            'quarantine_records': len(quarantine), 'quarantine_mapping': mapping,
            'source_verdict_counts': dict(Counter(e.get('source_scope_verdict') for e in edges)),
            'eligible': eligible, 'blocked': blocked}


def run(root: Path, output: Path) -> dict:
    if output.exists():
        raise FileExistsError(output)
    paths = {
        'eligible': root/H/'authoring-eligibility-v1/eligible-authoring-families.jsonl',
        'blocked': root/H/'authoring-eligibility-v1/blocked-families.jsonl',
        'edges': root/H/'final-acceptance-v13/all-edge-dispositions.json',
        'quarantine': root/H/'train-source-edition-v3/source-quarantine.jsonl',
        'packets': root/H/'final-review-v1/packets.json',
        'registry': root/H/'integrated-v10/audit/normalized-registry.json',
        'source_manifest': root/H/'train-source-edition-v3/source-edition-manifest.json',
    }
    def load(name): return json.loads(paths[name].read_text(encoding='utf-8'))
    def rows(name): return [json.loads(s) for s in paths[name].read_text(encoding='utf-8').splitlines() if s.strip()]
    manifest = load('source_manifest')
    for name, digest in manifest['outputs'].items():
        if hashlib.sha256((paths['source_manifest'].parent/name).read_bytes()).hexdigest() != digest:
            raise ValueError('source_manifest_hash_mismatch:' + name)
    result = audit(rows('eligible') + rows('blocked'), load('edges'), rows('quarantine'), load('packets'), load('registry')['edges'])
    # Bind authoring to exact accepted source bytes; multipart documents retain
    # all constituent files rather than inventing a merged-source hash.
    documents = {}
    for name, digest in manifest['outputs'].items():
        if name.startswith('documents/') and name.endswith('.md'):
            doc = re.sub(r'-PART\d+$', '', Path(name).stem)
            path = paths['source_manifest'].parent/name
            documents.setdefault(doc, []).append({'path':str(path.relative_to(root)), 'sha256':digest})
    for row in result['eligible'] + result['blocked']:
        row['accepted_source_files'] = documents.get(row['doc_id'], [])
    missing = [r['canonical_family'] for r in result['eligible'] if not r['accepted_source_files']]
    if missing:
        raise ValueError('eligible_source_file_unbound:' + repr(missing))
    output.mkdir(parents=True)
    for name, data in [('eligible-authoring-families.jsonl', result['eligible']), ('blocked-families.jsonl', result['blocked'])]:
        (output/name).write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in data), encoding='utf-8')
    (output/'quarantine-scope-mapping.json').write_text(json.dumps(result['quarantine_mapping'], ensure_ascii=False, indent=2), encoding='utf-8')
    summary = {k:v for k,v in result.items() if k not in {'eligible','blocked','quarantine_mapping'}}
    (output/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    out_manifest = {'schema':'source-relative-authoring-eligibility-v1', 'inputs':{str(p):sha(p) for p in paths.values()},
                    'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()}, 'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(out_manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]); p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); print(json.dumps(run(a.root.resolve(),a.output.resolve()),ensure_ascii=True,indent=2))
