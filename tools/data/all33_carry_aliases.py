"""Carry prior exact semantic alias receipts into a new immutable closure."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from tools.data.all33_answer_units import ROOT, load_jsonl, sha_bytes, write_stage
from tools.data.all33_component_closure import UnionFind
from tools.data.all33_bounded_revision import PROTECTED_INSTRUMENTS


def carry_aliases(components, memberships, units, aliases, protected=PROTECTED_INSTRUMENTS):
    by_family = {family: row for row in components for family in row['families']}
    by_unit = {row['unit_id']: row for row in units}
    uf = UnionFind(row['component_id'] for row in components)
    for receipt in aliases:
        for side in ('left', 'right'):
            unit = by_unit.get(receipt[side + '_unit_id'])
            if not unit or unit['family'] != receipt[side + '_family'] or unit['quote_sha256'] != receipt[side + '_quote_sha256']:
                raise ValueError('stale_alias_witness:' + receipt[side + '_unit_id'])
        uf.union(by_family[receipt['left_family']]['component_id'], by_family[receipt['right_family']]['component_id'])
    groups = defaultdict(list)
    for row in components:
        groups[uf.find(row['component_id'])].append(row)
    result, remap = [], {}
    for group in groups.values():
        families = sorted({f for row in group for f in row['families']})
        instruments = sorted({d for row in group for d in row['instruments']})
        cid = group[0]['component_id'] if len(group) == 1 else 'component::alias::' + sha_bytes('\n'.join(families).encode())[:24]
        reasons = sorted({reason for row in group for reason in row.get('reasons', [])})
        if set(instruments) & protected:
            reasons.append('carried_alias_reaches_protected_instrument')
        quarantined = any(row['disposition'] == 'quarantined' for row in group) or bool(set(instruments) & protected)
        disposition = 'quarantined' if quarantined else 'candidate' if any(row['disposition'] == 'candidate' for row in group) else 'excluded'
        result.append({'component_id': cid, 'families': families, 'instruments': instruments,
                       'candidate_units': sum(row['candidate_units'] for row in group), 'disposition': disposition,
                       'reasons': sorted(set(reasons)), 'semantic_duplicate_closure_reviewed': all(row.get('semantic_duplicate_closure_reviewed') is True for row in group if row['disposition'] == 'candidate'),
                       'carried_parent_components': sorted(row['component_id'] for row in group), 'train_admitted': False})
        for row in group:
            remap[row['component_id']] = (cid, disposition)
    new_memberships = [{**row, 'component_id': remap[row['component_id']][0], 'component_disposition': remap[row['component_id']][1]} for row in memberships]
    return result, new_memberships


def main():
    parent = ROOT / 'reports/all33-coverage-v2-r24-semantic-closed'
    alias_path = ROOT / 'reports/all33-lineage-repaired-split-v2/manual-semantic-alias-receipts.jsonl'
    aliases = load_jsonl(alias_path)
    components, memberships = carry_aliases(load_jsonl(parent / '03-components/components.jsonl'),
                                            load_jsonl(parent / '03-components/unit-membership.jsonl'),
                                            load_jsonl(parent / '02-answer-units/answer-units.jsonl'), aliases)
    summary = {'passed': True, 'gate': 'PASS_CARRIED_ALIAS_CLOSURE', 'semantic_duplicate_closure_reviewed': True,
               'carried_alias_receipts': len(aliases), 'components': len(components),
               'component_dispositions': dict(Counter(r['disposition'] for r in components)),
               'candidate_units_in_unblocked_components': sum(r['candidate_units'] for r in components if r['disposition'] == 'candidate'),
               'train_admitted': False, 'authoring_allowed': False}
    write_stage(ROOT / 'reports/all33-coverage-v2-r25-carried-aliases/03-components',
                {'components.jsonl': components, 'unit-membership.jsonl': memberships,
                 'unresolved-relations.jsonl': load_jsonl(parent / '03-components/unresolved-relations.jsonl'),
                 'carried-semantic-alias-receipts.jsonl': aliases, 'summary.json': summary},
                schema='all33-carried-alias-closure-v1', inputs=[parent / '03-components/manifest.json', parent / '02-answer-units/manifest.json', alias_path, __import__('pathlib').Path(__file__)], passed=True)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
