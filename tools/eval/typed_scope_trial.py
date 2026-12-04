"""Source hierarchy replay with explicit admission/citation changes, immutable."""
import argparse
import json
from collections import Counter
from pathlib import Path

from tools.eval.proposition_shadow import read, write, sha
from tools.eval.source_excerpt_trial import payload
from tools.eval.unit_verification_trial import verifier
from tools.eval.typed_response_trial import replay
from traffic_rag.runtime import bounded_response_policy_v2 as legacy
from traffic_rag.runtime import typed_response_policy as candidate
from traffic_rag.runtime.typed_exam_rules import extract_exam_rule
from traffic_rag.runtime.document_scope_bridge import verify_exam_document_scope
from traffic_rag.runtime.pinned_document_aliases import build_document_aliases

ROOT = Path('reports/end-flow-v1/scope-replay-v1')
CORPUS = Path('reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl')
CORPUS_SHA = '0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21'
NL = Path('reports/unit-verification-next-v1/language60-recovered-v1')


def corpus_and_aliases():
    if sha(CORPUS) != CORPUS_SHA:
        raise ValueError('pinned_corpus_drift')
    corpus = [json.loads(line) for line in CORPUS.read_text(encoding='utf-8').splitlines() if line.strip()]
    if len(corpus) != 5613:
        raise ValueError('corpus_count_drift')
    return corpus, build_document_aliases(corpus, corpus_sha256=CORPUS_SHA)


def add_document_scopes(c, corpus):
    chunks = list(c['admitted_chunks'])
    existing = {x['chunk_id'] for x in chunks}
    admitted_bridges, skipped = [], []
    for rule in c['admitted_chunks']:
        if extract_exam_rule(rule).get('status') != 'source_rule':
            continue
        identities = (rule.get('doc_id'), rule.get('official_symbol'))
        scopes = [s for s in corpus if (s.get('doc_id'), s.get('official_symbol')) == identities
            and isinstance(s.get('article_path'), dict) and s['article_path'].get('article') == 'Điều 1']
        bridge = verify_exam_document_scope([rule], scopes)
        if bridge['status'] != 'verified_source_purpose':
            continue
        additions = [s for s in scopes if s['chunk_id'] not in existing]
        if len(chunks) + len(additions) > 20:
            skipped.append({'reason': 'scope_admission_budget_no_source_eviction',
                            'rule_chunk_id': rule['chunk_id']})
            continue
        for source in scopes:
            if source['chunk_id'] not in existing:
                chunks.append(source)
                existing.add(source['chunk_id'])
        admitted_bridges.append(bridge)
    if len(chunks) > 20:
        raise ValueError('augmented_admission_budget')
    return {**c, 'admitted_chunks': chunks,
        'original_admitted_chunk_ids': [x['chunk_id'] for x in c['admitted_chunks']],
        'added_document_scope_chunk_ids': [x['chunk_id'] for x in chunks if x['chunk_id'] not in
            {s['chunk_id'] for s in c['admitted_chunks']}], 'document_scope_bridges': admitted_bridges,
            'scope_admission_skipped': skipped}


def replay_scoped(c, d, ledger, corpus, aliases):
    original = replay(c, d, ledger)
    aug = add_document_scopes(c, corpus)
    kw = dict(question=c['question'], trusted_context=c.get('trusted_context', []),
        chunks=aug['admitted_chunks'], ledger=ledger, payload=payload(d))
    decisions, reports = legacy.verify_units(**kw)
    before = legacy.compose_response(**kw, hard_unit_decisions=decisions)
    out = candidate.compose_response(**kw, hard_unit_decisions=decisions, document_aliases=aliases)
    if out['legacy'] != before:
        raise ValueError('matched_augmented_legacy_drift')
    return {'id': c['id'], 'original_legacy': original['before'],
        'augmented_legacy': before, 'candidate': out,
        'added_admitted_scope_ids': aug['added_document_scope_chunk_ids'],
        'scope_bridges': aug['document_scope_bridges'], 'hard_reports': reports}


def main():
    if ROOT.exists():
        raise ValueError('immutable_run_exists')
    corpus, aliases = corpus_and_aliases()
    cs = {c['id']: c for c in read(NL / 'canary-cases.json')}
    canary = [replay_scoped(cs[r['id']], r['draft'], cs[r['id']]['ledger'], corpus, aliases)
        for r in read(NL / 'generated.json') if r['evaluated']]
    base = Path('reports/answer-evidence-v1')
    contracts = {c['id']: c for c in read(base / 'candidate/contracts.json')}
    ledgers = read(base / 'candidate/ledgers.json')
    units = {**read(base / 'candidate/units.json'), **read(base / 'recovery-v1/units.json')}
    previous = {r['id']: r['after'] for r in read(Path('reports/unit-verification-next-v1/regression90/report.json'))['rows']}
    regression = []
    for r in read(base / 'recovery-v1/report.json')['rows']:
        c, d = contracts[r['id']], r['draft']
        _, original = verifier(c['question'], d['answer'], d['citations'], c['admitted_chunks'])
        if original != previous[r['id']]:
            raise ValueError('original_whole_gate_drift')
        row = replay_scoped(c, units[r['id']], ledgers[r['id']], corpus, aliases)
        row['original_whole_verdict'] = original['verdict']
        regression.append(row)
    summary = {'provider_calls': 0, 'serving_changed': False, 'promoted': False,
        'corpus_count': len(corpus), 'corpus_sha256': CORPUS_SHA,
        'original_hard_gate_passed_90': sum(r['original_whole_verdict'] == 'passed' for r in regression),
        'original_canary': dict(Counter(r['original_legacy']['disposition'] for r in canary)),
        'augmented_canary': dict(Counter(r['augmented_legacy']['disposition'] for r in canary)),
        'candidate_canary': dict(Counter(r['candidate']['candidate_disposition'] for r in canary)),
        'original_unit_policy_90': dict(Counter(r['original_legacy']['disposition'] for r in regression)),
        'candidate_unit_policy_90': dict(Counter(r['candidate']['candidate_disposition'] for r in regression)),
        'new_repaired_queries_90': sum(bool(r['candidate']['repairs']) for r in regression),
        'source_scope_added_queries_90': sum(bool(r['added_admitted_scope_ids']) for r in regression),
        'independent_holdout': False, 'current_validity_verified': False, 'full90_quality_accepted': False}
    ROOT.mkdir(parents=True)
    write(ROOT, 'report.json', {**summary, 'canary_rows': canary, 'regression_rows': regression})
    paths = [CORPUS, NL / 'canary-cases.json', NL / 'generated.json', base / 'candidate/contracts.json',
        base / 'candidate/ledgers.json', base / 'candidate/units.json', base / 'recovery-v1/units.json',
        base / 'recovery-v1/report.json', Path('traffic_rag/runtime/typed_response_policy.py'),
        Path('traffic_rag/runtime/typed_question_coverage.py'), Path('traffic_rag/runtime/exam_statement_verifier.py'),
        Path('traffic_rag/runtime/document_scope_bridge.py'), Path('traffic_rag/runtime/pinned_document_aliases.py'),
        Path('tools/eval/typed_scope_trial.py')]
    write(ROOT, 'manifest.json', {'pins': {str(p): sha(p) for p in paths},
        'alias_registry_rows': len(aliases.rows), 'alias_registry_corpus_sha256': aliases.corpus_sha256})
    print(summary)


if __name__ == '__main__':
    main()
