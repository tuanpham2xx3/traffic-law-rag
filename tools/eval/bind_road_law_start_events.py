"""Source-relative Road Law commencement/transition, preserving early exception."""
import hashlib
import json
import re
from pathlib import Path
import fitz
from tools.eval.map_current_law_event_identities import attach

ROOT = Path(__file__).resolve().parents[2]


def main():
    pdf = ROOT / 'reports/current-law-v1/snapshots-missing-identities/raw/law35-original.bin'
    with fitz.open(pdf) as document:
        text = document[68].get_text()
    article85 = re.split(r'Điều\s+85\.', text)[1].split('Điều  86.')[0]
    article86 = re.split(r'Điều\s+86\.', text)[1].split('Luật này được Quốc hội')[0]
    def clauses(value):
        markers = list(re.finditer(r'(?m)^\s*(\d+)\.', value))
        return [re.sub(r'\s+', ' ', value[m.start():markers[i+1].start() if i+1 < len(markers) else len(value)]).strip()
                for i, m in enumerate(markers)]
    start, transition = clauses(article85), clauses(article86)
    if len(start) != 3 or len(transition) != 2:
        raise ValueError('Unexpected source clause count')
    definitions = [
        ('law35-general-start', 'start', 'LAW-DUONGBO-2024', 'all except Article85(2)', '2025-01-01', start[0]),
        ('law35-early-start', 'start', 'LAW-DUONGBO-2024', 'Article42(2)(a),(b), Article43, Article50, Article84(1)', '2024-10-01', start[1]),
        ('law35-repeal-law23-conditional', 'repeal_partial', 'LAW-23-2008', 'all except cases in Article86 of LAW-DUONGBO-2024', '2025-01-01', start[2]),
        ('law35-existing-investment-transition', 'transition', 'LAW-DUONGBO-2024', 'Article86(1)', '2025-01-01', transition[0]),
        ('law35-existing-expressway-transition', 'transition', 'LAW-DUONGBO-2024', 'Article86(2)', '2025-01-01', transition[1]),
    ]
    events = [dict(event_id=eid, kind=kind, source_doc='LAW-DUONGBO-2024', target_doc=target,
                   target_provision=provision, effective_from=effective, source_quote=quote, source_page=69,
                   source_url='https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/9/35-2024-qh15.pdf',
                   source_snapshot_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(), coverage_cutoff='2026-10-13',
                   review_status='reviewed_source_relative', coverage_complete=False,
                   independent_review='main and coverage_stop_audit visual review physical69')
              for eid, kind, target, provision, effective, quote in definitions]
    path = ROOT / 'reports/current-law-v1/event-graph-partial-v1.json'
    graph = json.loads(path.read_text(encoding='utf-8'))
    ids = {row['event_id'] for row in events}
    graph['events'] = [row for row in graph['events'] if row['event_id'] not in ids] + events
    attach(graph)
    path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(events), 'total': len(graph['events']), 'admitted': 0}))


if __name__ == '__main__':
    main()
