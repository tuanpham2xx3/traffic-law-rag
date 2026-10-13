"""Attach explicit canonical joins without changing legal source labels."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALIASES = {
    '118/2025/QH15': 'LAW-118-2025', '89/2026/NĐ-CP': 'ND-89-2026',
    '37/2026/TT-BCA': 'TT-37-2026-BCA', '59/2025/TT-BXD': 'TT-59-2025-BXD',
    '76/2025/TT-BCA': 'TT-76-2025-BCA', '13/2025/TT-BCA': 'TT-13-2025-BCA',
    'TT-11-2024/TT-BGTVT': 'TT-11-2024-BGTVT',
    'TT-40-2025-TT-BXD': 'TT-40-2025-BXD',
}


def attach(graph):
    for event in graph['events']:
        for field in ('source', 'target'):
            label = event[field + '_doc']
            event[field + '_canonical_id'] = ALIASES.get(label, label)
    return graph


if __name__ == '__main__':
    path = ROOT / 'reports/current-law-v1/event-graph-partial-v1.json'
    graph = attach(json.loads(path.read_text(encoding='utf-8')))
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'events_mapped': len(graph['events']), 'admitted': 0}))
