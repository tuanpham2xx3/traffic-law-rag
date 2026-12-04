"""Create-only stricter feasibility census; no retrieval, inference or source edits."""
from collections import Counter
import json
from pathlib import Path

from tools.eval.audit_validity_source_links import CORPUS, CORPUS_SHA, sha
from traffic_rag.runtime.validity_provenance_links import resolve_date_provenance

ROOT = Path('reports/source-aware-retrieval-next-v1')


def run():
    output = ROOT / 'strict-provenance-audit.json'
    note = ROOT / 'strict-provenance-audit.md'
    if output.exists() or note.exists():
        raise ValueError('immutable_strict_audit_exists')
    if sha(CORPUS) != CORPUS_SHA:
        raise ValueError('source_pin_drift')
    records = [json.loads(line) for line in CORPUS.read_text(encoding='utf-8').splitlines()]
    corpus = {r['chunk_id']: r for r in records}
    if len(records) != 5613 or len(corpus) != 5613:
        raise ValueError('source_denominator_drift')
    rows, issues = [], Counter()
    for seed in records:
        try:
            links = resolve_date_provenance(seed, corpus)
            error = None
        except ValueError as exc:
            links, error = [], str(exc)
            issues[error] += 1
        rows.append({'chunk_id': seed['chunk_id'], 'provenance_usable': error is None,
                     'links': links, 'blocked_reason': error, 'applicability_verified': False})
    if sha(CORPUS) != CORPUS_SHA:
        raise ValueError('source_changed_during_audit')
    from traffic_rag.runtime import validity_provenance_links, full_channel_union
    pins = {str(CORPUS): CORPUS_SHA}
    for path in (Path(__file__), Path(validity_provenance_links.__file__), Path(full_channel_union.__file__)):
        pins[str(path)] = sha(path)
    report = {'version': 'strict-general-date-provenance-census-v1', 'corpus_count': 5613,
              'usable_seed_count': sum(r['provenance_usable'] for r in rows),
              'usable_link_count': sum(len(r['links']) for r in rows),
              'blocked_reasons': dict(sorted(issues.items())), 'rows': rows, 'input_pins': pins,
              'provider_calls': 0, 'encoding_calls': 0, 'serving_changes': 0,
              'promoted': False, 'applicability_verified': False, 'current_law_verified': False,
              'limits': ['Syntactic exact source provenance only; PDF authenticity/OCR not independently rechecked.',
                         'Verified metadata flags do not prove applicability or exception scope.',
                         'Mixed/scoped/quoted dates fail closed; unusable is NOT proof the source law is wrong.',
                         'Official-reference URLs are present, not independently fetched or authenticated.',
                         'No source, label, ranking, Gold or original audit changed.']}
    with output.open('x', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    with note.open('x', encoding='utf-8') as f:
        f.write('# Strict date-provenance feasibility\n\n'
                f"All5613 sources;{report['usable_seed_count']} usable seed records/{report['usable_link_count']} links.\n\n"
                'No applicability/current-law assertion. Earlier broad audit is preserved but NOT authority to enable date closure.\n\n'
                '| Blocked reason | Records |\n| --- | ---: |\n')
        for reason, count in report['blocked_reasons'].items():
            f.write(f'| {reason} | {count} |\n')
        f.write('\n' + '\n'.join(report['limits']) + '\n')
    return report


if __name__ == '__main__':
    report = run()
    print(json.dumps({k: report[k] for k in ('corpus_count', 'usable_seed_count', 'usable_link_count', 'blocked_reasons')}))
