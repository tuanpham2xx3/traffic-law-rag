"""Audit reserved evaluation source capacity without generating or moving splits."""
import json
from collections import Counter
from pathlib import Path

from tools.data.improve_synthetic_pilot import BOILERPLATE,family,topic
from tools.data.synthetic_500 import safe_packet,tt13_roots
from tools.data.refill_reranker_500 import ROOT
from tools.data.pilot_synthetic_questions import CORPUS


def main():
    manifest=json.loads(Path('reports/synthetic-500-20261025/split-manifest.json').read_text(encoding='utf-8'))
    chunks=[json.loads(l) for l in CORPUS.read_text(encoding='utf-8').splitlines() if l.strip()]
    roots=tt13_roots(chunks)
    reports={}
    for split in ('validation','test'):
        groups=[g for g in manifest['groups'] if g['split']==split]
        fams={f for g in groups for f in g['families']}
        eligible=[]
        for c in chunks:
            if family(c['chunk_id']) not in fams or '::dieu_' not in c['chunk_id']:continue
            if not c.get('page_start') or c.get('article_path',{}).get('appendix') or c.get('article_path',{}).get('table'):continue
            if not 350<=len(c.get('text',''))<=2200 or BOILERPLATE.search(safe_packet(c)['text']):continue
            if c['doc_id']=='TT-13-2025-BCA-P1' and roots.get(c['chunk_id']) not in {6,7,9,10,11,12}:continue
            eligible.append(c)
        counts=Counter(family(c['chunk_id']) for c in eligible)
        reports[split]={'target':200,'groups':len(groups),'eligible_chunks':len(eligible),
             'article_families':len(counts),'upper_bound_by_caps':sum(min(8,n*3) for n in counts.values()),
             'topics_by_document_heuristic':dict(Counter(topic(c['doc_id']) for c in eligible)),
             'source_ids':[c['chunk_id'] for c in eligible],
             'feasible_200_under_current_contract':sum(min(8,n*3) for n in counts.values())>=200}
    report={'gate':'STOP_NOT_MET','reason':'Target 200 per split exceeds reserved-source caps before semantic dedup.',
            'splits':reports,'generated_questions':0,'moved_source_groups':0,
            'next_action':'Review source disjointness vs intent-disjoint evaluation design; possibly target smaller diverse eval sets or expand source pool. Never relabel train questions as independent test.',
            'notes':'Upper bounds are not guaranteed distinct facts, complete source coverage, validated questions or independent samples.'}
    (ROOT/'eval-capacity.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:{f:v for f,v in d.items() if f!='source_ids'} for k,d in reports.items()},ensure_ascii=False))


if __name__=='__main__':main()
