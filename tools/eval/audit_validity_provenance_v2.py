"""New create-only v2 census, preserving earlier source/audit/model attempts."""
from collections import Counter
import json
from pathlib import Path
from tools.eval.audit_validity_source_links import CORPUS, CORPUS_SHA, sha
from traffic_rag.runtime.validity_provenance_links_v2 import resolve_date_provenance_v2

ROOT = Path('reports/source-aware-retrieval-next-v1')


def main():
    out = ROOT / 'strict-provenance-v2-audit.json'
    if out.exists() or sha(CORPUS) != CORPUS_SHA: raise ValueError('immutable_audit_or_source_drift')
    records = [json.loads(s) for s in CORPUS.read_text(encoding='utf-8').splitlines()]
    corpus = {r['chunk_id']: r for r in records}
    if len(records) != len(corpus) or len(records) != 5613: raise ValueError('corpus_inventory')
    rows, reasons = [], Counter()
    for seed in records:
        try:
            links, issue = resolve_date_provenance_v2(seed, corpus), None
        except ValueError as exc:
            links, issue = [], str(exc)
            reasons[issue] += 1
        rows.append({'chunk_id': seed['chunk_id'], 'provenance_usable': issue is None,
                     'links': links, 'blocked_reason': issue, 'applicability_verified': False})
    if sha(CORPUS) != CORPUS_SHA: raise ValueError('source_drift_during_audit')
    from traffic_rag.runtime import validity_provenance_links, validity_provenance_links_v2, full_channel_union
    paths = [Path(__file__), Path(validity_provenance_links.__file__), Path(validity_provenance_links_v2.__file__), Path(full_channel_union.__file__)]
    report = {'version': 'strict-date-provenance-v2', 'corpus_count': len(rows),
              'usable_seed_count': sum(r['provenance_usable'] for r in rows),
              'usable_link_count': sum(len(r['links']) for r in rows), 'blocked_reasons': dict(sorted(reasons.items())),
              'rows': rows, 'input_pins': {str(CORPUS): CORPUS_SHA, **{str(p): sha(p) for p in paths}},
              'provider_calls': 0, 'encoding_calls': 0, 'serving_changes': 0, 'promoted': False,
              'applicability_verified': False, 'current_law_verified': False,
              'limits': ['Only source provenance: document namespace/URL guards are not PDF authenticity or legal authority proof.',
                         'Exceptions and date-scope applicability remain unresolved; no validity/expiry timeline inferred.',
                         'Blocked links do not prove corresponding legal text is incorrect.',
                         'Earlier source/model/Gold/results untouched; Gemini votes cannot bypass these guards.']}
    with out.open('x', encoding='utf-8') as f: json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: report[k] for k in ('corpus_count', 'usable_seed_count', 'usable_link_count', 'blocked_reasons')}))


if __name__ == '__main__': main()
