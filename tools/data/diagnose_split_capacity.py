"""Read-only counterfactual diagnostics; never exports source eligibility."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.data.build_balanced_source_split import assign_component_splits


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def diagnostic(root=ROOT):
    root = Path(root)
    folder = root / 'reports/reranker-balanced-v1/P1-split-v3'
    manifest_path = folder / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf8'))
    for name, expected in manifest['outputs'].items():
        if sha(folder/name) != expected:
            raise ValueError('output_hash_mismatch:' + name)
    for name, expected in manifest['inputs'].items():
        if sha(root/name) != expected:
            raise ValueError('input_hash_mismatch:' + name)
    load = lambda path: json.loads(Path(path).read_text(encoding='utf8'))
    split = load(root/'reports/synthetic-500-20261025/split-manifest.json')
    decisions = load(folder/'split-decisions.json')
    components = load(folder/'component-registry.json')
    unresolved = load(folder/'unresolved.json')
    edges = [json.loads(line) for line in (folder/'relation-evidence.jsonl').read_text(encoding='utf8').splitlines()]
    families = sorted({r['canonical_family'] for r in decisions if r['canonical_family']})
    tables = sorted({r['source_node_id'] for r in decisions if r['node_kind']=='table_group'})
    gold = {f for row in components for f in row['gold_members']}
    corrected = {r['new_family'] for r in unresolved['corrected_origin_witnesses']}
    quarantine_nodes = {r['source_node_id'] for r in unresolved['reference_witnesses']}
    graph = {'families': families, 'source_nodes': sorted(set(families)|set(tables)),
             'table_nodes': tables, 'quarantine_nodes': sorted(quarantine_nodes), 'edges': edges}
    scenarios = []
    def measure(label, removed=(), *, keep_prior=True, clear_quarantine=False):
        g = {**graph, 'edges':[e for e in edges if e['kind'] not in removed]}
        if clear_quarantine:
            g['quarantine_nodes'] = []
        groups = split['groups'] if keep_prior else []
        r = assign_component_splits(g, groups, gold, corrected)
        counts = Counter(row['split'] for row in r['families'].values())
        tcounts = Counter(row['split'] for row in r['table_groups'].values())
        scenarios.append({'label':label, 'removed_kinds':list(removed),
                          'prior_groups_retained':keep_prior,
                          'unresolved_quarantine_retained':not clear_quarantine,
                          'canonical_family_splits':dict(counts), 'table_group_splits':dict(tcounts),
                          'components':len(r['components']),
                          'default_cap_train_query_bound':6*counts.get('train',0),
                          'not_an_approved_split':label!='baseline_v3'})
    measure('baseline_v3')
    kinds = sorted({e['kind'] for e in edges})
    for kind in kinds:
        measure('remove_' + kind, (kind,))
    generic = ('cross_document_symbol_reference_conservative','table_document_scope_conservative')
    measure('remove_generic_document_and_table', generic)
    measure('remove_generic_and_metadata_document_closure', (*generic,'pinned_metadata_document_relation'))
    measure('only_prior_and_exact_constraints', tuple(k for k in kinds if k not in {'locked_prior_group','exact_normalized_body'}))
    measure('all_graph_edges_removed_prior_still_locked', tuple(kinds))
    measure('all_graph_edges_and_reference_quarantine_removed_prior_locked', tuple(kinds), clear_quarantine=True)
    prior_sets = {s:{f for g in split['groups'] if g['split']==s for f in g['families']} for s in ('train','validation','test')}
    active = set(families)
    return {'gate':'DIAGNOSTIC_ONLY_NO_ADMISSION', 'source_manifest_sha256':sha(manifest_path),
            'scenarios':scenarios, 'old_group_counts':dict(Counter(g['split'] for g in split['groups'])),
            'old_active_family_assignments':{s:len(fs&active) for s,fs in prior_sets.items()},
            'canonical_families':len(active), 'explicit_gold_families':len(gold),
            'active_explicit_gold_families':len(active&gold),
            'unassigned_active_families':len(active-set().union(*prior_sets.values())),
            'quarantined_reference_nodes':len(quarantine_nodes),
            'largest_component':{k: v for k,v in max(components,key=lambda r:len(r['families'])).items() if k!='families'},
            'largest_component_nodes':max(len(r['families']) for r in components),
            'source_or_eligibility_modified':False,
            'limitations':['Ablations are counterfactual diagnostics, not acceptable leakage policies.',
                           'Article counts/query cap bounds are not semantic proposition counts.',
                           'Gold bans and prior group assignments are retained in every scenario.',
                           'Removing locked_prior_group edge entries does not remove locked group unions, which the assigner always enforces.']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = diagnostic()
    if args.output.exists():
        raise FileExistsError('immutable_diagnostic_exists')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,ensure_ascii=True))
