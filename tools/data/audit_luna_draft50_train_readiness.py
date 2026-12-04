"""Audit draft50 against serving chunks and explicit TRAIN pair requirements."""
import json
from collections import Counter
from pathlib import Path
from tools.data.all33_authoring_fact_seeds import ROOT, load_jsonl, sha_bytes, write_stage


def main():
    release = ROOT / 'reports/all33-luna-draft50-release-v1'
    draft = ROOT / 'reports/luna-draft50-output-v2/questions.jsonl'
    corpus = ROOT / 'data/laws/runtime/corpus/current/corpus_v1_chunks.jsonl'
    jobs = load_jsonl(release / 'worker-job.jsonl')
    questions = {r['slot_id']: r for r in load_jsonl(draft)}
    chunks = load_jsonl(corpus)
    docs = {r['doc_id'] for r in chunks}
    rows = []
    for job in jobs:
        q = questions.get(job['slot_id'])
        doc_chunks = [c for c in chunks if c['doc_id'] == job['instrument_id']]
        quote = job['required_facts'][0]['quote']
        exact = [c for c in doc_chunks if quote in c.get('text', '')]
        rows.append({
            'slot_id': job['slot_id'], 'instrument_id': job['instrument_id'],
            'question_present': q is not None, 'runtime_instrument_present': job['instrument_id'] in docs,
            'runtime_chunks_for_instrument': len(doc_chunks),
            'exact_source_quote_chunk_ids': [c['chunk_id'] for c in exact],
            'positive_status': ('EXACT_QUOTE_WITNESS_FOUND_REVIEW_REQUIRED' if exact else
                                'MANUAL_RUNTIME_ALIGNMENT_REQUIRED' if doc_chunks else 'BLOCKED_INSTRUMENT_ABSENT_FROM_RUNTIME'),
            'negative_pairs_present': False, 'train_admitted': False,
        })
    counts = Counter(r['positive_status'] for r in rows)
    summary = {
        'gate': 'HOLD_NOT_TRAIN_READY', 'draft_questions': len(questions),
        'runtime_chunks': len(chunks), 'runtime_instruments': len(docs),
        'exact_quote_witness_found_review_required': counts['EXACT_QUOTE_WITNESS_FOUND_REVIEW_REQUIRED'],
        'manual_runtime_alignment_required': counts['MANUAL_RUNTIME_ALIGNMENT_REQUIRED'],
        'blocked_instrument_absent_from_runtime': counts['BLOCKED_INSTRUMENT_ABSENT_FROM_RUNTIME'],
        'rows_with_reviewed_negatives': 0, 'train_ready_rows': 0, 'train_admissions': 0,
        'reason': 'Question/answer drafts have not been semantically admitted; 40 selected instruments have no current runtime chunks and all50 lack reviewed negatives. Exact quote presence alone does not admit a positive.',
        'runtime_corpus_sha256': sha_bytes(corpus.read_bytes()),
        'draft_sha256': sha_bytes(draft.read_bytes()),
    }
    write_stage(ROOT / 'reports/luna-draft50-train-readiness-audit-v1',
                {'slot-audit.jsonl': rows, 'summary.json': summary},
                schema='luna-draft50-train-readiness-audit-v1', inputs=[release / 'manifest.json', draft, corpus, Path(__file__)], passed=False)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
