"""Freeze a reviewed source-relative derivative of the two question batches.

This gate audits source-relative candidate eligibility; it never edits the V72
TRAIN controller or trains/promotes a model.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import re
import shutil

from tokenizers import Tokenizer
from tools.data.question_next50 import body_key
from tools.data.question_pilot50_gate import source_contains
from tools.eval.verify_question_pilot50 import canonical_hash, digest

ROOT = Path(__file__).resolve().parents[2]
INPUTS = [ROOT / 'reports/unified37-question-pilot50-hardneg-v3/questions.jsonl',
          ROOT / 'reports/unified37-question-next50-v2/questions.jsonl']
OUT = ROOT / 'reports/unified37-merged100-v3'
META = ROOT / 'tmp/merge100-root'
SEM = ROOT / 'tmp/merge100-semantics'
SPLIT = ROOT / 'tmp/merge100-split'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def readj(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def readjl(path):
    return [json.loads(x) for x in Path(path).read_text(encoding='utf-8-sig').splitlines() if x.strip()]


def writej(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')


def writejl(path, rows):
    path.write_text(''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in rows), encoding='utf-8', newline='\n')


def htext(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def verify_input_manifest(path):
    m = readj(path)
    for pin in m['artifacts']:
        p = ROOT / pin['path'] if pin['path'].startswith('reports/') else path.parent / pin['path']
        require(p.is_file() and digest(p) == pin['sha256'], 'input_artifact_drift:' + str(p))


def structural(q, tokenizer, tokenizer_hash):
    require(q['fact_revision_sha256'] == canonical_hash(q['required_facts']), 'fact_revision:' + q['id'])
    fields = [q[k] for k in ('query', 'intent', 'topic', 'style')] + [f['text'] for f in q['required_facts']]
    require(all('\ufffd' not in x for x in fields), 'unicode_replacement:' + q['id'])
    require(all('?' not in x for x in fields[1:]), 'corrupt_metadata_or_fact:' + q['id'])
    require('?' not in q['query'].rstrip().rstrip('?').rstrip(), 'corrupt_query:' + q['id'])
    pos = [c for c in q['candidates'] if c['label'] == 'positive']
    neg = [c for c in q['candidates'] if c['label'] == 'negative']
    require(pos and len(neg) >= 2, 'label_counts:' + q['id'])
    require(len({body_key(c.get('source_passage', c['passage'])) for c in neg}) == len(neg), 'duplicate_negative_prose:' + q['id'])
    for f in q['required_facts']:
        require(any(source_contains(c['passage'], f['source_quote']) for c in pos), 'quote_not_visible:' + q['id'])
    for c in q['candidates']:
        ph = htext(c['passage'])
        require(c.get('passage_sha256', ph) == ph, 'passage_hash:' + q['id'])
        if 'passage_sha256' not in c:
            c['passage_hash_origin'] = 'derived from exact passage in the hash-pinned parent candidate row'
        c['passage_sha256'] = ph
        n = len(tokenizer.encode(q['query'], c['passage']).ids)
        require(n <= 384, 'runtime_token_overflow:' + q['id'] + ':' + c['chunk_id'])
        c['merge_runtime_pair384'] = {'tokens': n, 'max_length': 384, 'tokenizer_sha256': tokenizer_hash, 'entire_passage_visible': True}
        require(c['label'] != 'negative' or c.get('supported_fact_indices') == [], 'partial_as_negative:' + q['id'])
    return {'question_id': q['id'], 'question_sha256': canonical_hash(q), 'verdict': 'PASS_STRUCTURAL',
            'positive_pairs': len(pos), 'negative_pairs': len(neg),
            'maximum_pair_tokens': max(c['merge_runtime_pair384']['tokens'] for c in q['candidates']), 'provider_calls': 0}


def render(questions):
    e = html.escape
    cards = []
    for q in questions:
        facts = ''.join('<li>' + e(f['text']) + '<blockquote>' + e(f['source_quote']) + '</blockquote></li>' for f in q['required_facts'])
        sep = '\u00b7'
        cs = ''.join('<details' + (' open' if c['label'] == 'positive' else '') + '><summary>' + e(c['label'] + ' ' + c['doc_id']) + ' ' + str(c['page_start']) + ' ' + str(c['merge_runtime_pair384']['tokens']) + '/384 tokens</summary><pre>' + re.sub(r' +(?=\n|$)', lambda m: '&#32;' * len(m.group()), e(c['passage'])) + '</pre></details>' for c in q['candidates'])
        cards.append('<article><small>' + e(q['id'] + ' ' + q['topic']) + '</small><h2>' + e(q['query']) + '</h2><ol>' + facts + '</ol>' + cs + '</article>')
    title = '100 c\u00e2u source-relative \u0111\u00e3 g\u1ed9p'
    intro = 'Source, split, labels, duplicate triage and runtime token checks are recorded. Not admitted to global TRAIN; current law is not certified.'
    return '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + title + '</title><style>body{font:16px/1.6 system-ui;max-width:1100px;margin:auto;padding:24px;background:#f4f7f9}article{background:white;padding:24px;margin:20px 0;border:1px solid #cbd5df;border-radius:12px}pre,blockquote{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f7f9;padding:14px}summary{cursor:pointer;padding:10px}h2{font-size:21px}</style><h1>' + title + '</h1><p>' + intro + '</p>' + ''.join(cards) + '</html>\n'


def build(output, split_summary, split_audit):
    require(not output.exists(), 'immutable_output_exists')
    for p in INPUTS:
        verify_input_manifest(p.parent / 'manifest.json')
    original = {q['id']: (p, q) for p in INPUTS for q in readjl(p)}
    require(len(original) == 100, 'input_not100_unique_ids')
    pins = readj(SPLIT / 'input-pins.json')
    for path, sha in pins.items():
        require(digest(ROOT / path) == sha, 'source_audit_pin_drift:' + path)
    ss = readj(split_summary)
    require(ss['blocked_pairs'] == 0 and ss['source_relative_pair_pass'] == 488, 'source_audit_not_pass')
    audited = readjl(split_audit)
    require(len(audited) == 488, 'source_audit_count')
    for r in audited:
        p, q = original[r['question_id']]
        require(r['question_sha256'] == canonical_hash(q), 'source_audit_question_binding')
        require(r['candidate_sha256'] == canonical_hash(q['candidates'][r['candidate_index']]), 'source_audit_candidate_binding')
        require(not r['issues'], 'source_audit_pair_blocked')
    sem = readj(SEM / 'summary.json')
    require(sem['questions_read_with_query_facts_and_all_positive_passages'] == 100 and not sem['proposed_duplicate_exclusions'], 'semantic_duplicate_dispositions_pending')
    for pin in sem['outputs']:
        require(digest(SEM / pin['path']) == pin['sha256'], 'semantic_audit_drift')
    metadata = {r['question_id']: r for r in readjl(META / 'metadata-decisions.jsonl')}
    corrections = {q['id']: q for q in readjl(SEM / 'corrections/questions.jsonl')}
    receipt = readj(META / 'corrections-acceptance.json')
    require(receipt['verdict'] == 'PASS' and receipt['provider_calls'] == 0, 'corrections_not_accepted')
    for pin in receipt['artifacts']:
        require(digest(ROOT / pin['path']) == pin['sha256'], 'correction_receipt_drift')
    accepted = {r['question_id']: r for r in receipt['questions']}
    require(set(corrections) == set(accepted), 'correction_set_mismatch')
    pool = readj(ROOT / 'reports/unified37-question-pilot50-v1/source-pool.json')
    tokpath = Path(pool['runtime_tokenizer_path'])
    tok = Tokenizer.from_file(str(tokpath));tok.no_padding();tok.no_truncation()
    th = digest(tokpath)
    questions, checks, dispositions = [], [], []
    for qid, (p, old) in original.items():
        md = metadata[qid]
        require(md['parent_question_sha256'] == canonical_hash(old) and md['parent_file_sha256'] == digest(p), 'metadata_binding:' + qid)
        q = copy.deepcopy(corrections.get(qid, old))
        if qid in corrections:
            require(accepted[qid]['parent_question_sha256'] == canonical_hash(old) and accepted[qid]['corrected_question_sha256'] == canonical_hash(q), 'correction_question_binding:' + qid)
        if qid == 'unified37-b02-b-031':
            context = readj(SEM / 'corrections/context-evidence.json')
            require(context['visible_runtime_rebuilt_exactly'] and context['source_markdown_sha256'], 'country_context_unverified')
            require(q['candidates'][0]['page_start'] == 59 and q['candidates'][0]['page_end'] == 59, 'source_clause_page_changed')
            q['candidates'][0]['runtime_context_pages'] = {'start': 58, 'end': 59, 'reason': 'The exact Article 44 heading/preamble crosses the prior page boundary; source clause itself remains page 59.', 'evidence_artifact': 'audit/correction-context-evidence.json'}
        q['original_metadata'] = md['original_metadata']
        for key in ('topic', 'intent', 'style'):
            q[key] = md[key]
        q.update({'schema': 'unified37-merged100-source-relative-v1', 'source_relative_only': True,
                  'train_admitted': False, 'current_law_certified': False, 'provider_calls': 0,
                  'merge_lineage': {'parent_artifact': p.relative_to(ROOT).as_posix(), 'parent_artifact_sha256': digest(p),
                                    'parent_question_sha256': canonical_hash(old), 'semantic_correction_applied': qid in corrections,
                                    'metadata_decision_sha256': canonical_hash(md)},
                  'global_train_status': 'PENDING_DATASET280_FREEZE_VALIDATION_TEST_BASELINE',
                  'source_relative_candidate_eligible': True})
        checks.append(structural(q, tok, th))
        questions.append(q)
        dispositions.append({'question_id': qid, 'disposition': 'RETAIN_SOURCE_RELATIVE_CANDIDATE', 'semantic_correction_applied': qid in corrections,
                             'metadata_repair': bool(md.get('metadata_repair')), 'global_train_admitted': False, 'reviewer': 'Codex /root', 'provider_calls': 0})
    require(len({q['query'].casefold().strip() for q in questions}) == 100, 'duplicate_query')
    taxonomy = readj(META / 'taxonomy.json')
    counts = Counter(q['topic'] for q in questions)
    source_rows = readjl(ROOT / 'data/laws/unified37/v1/sources.jsonl')
    docmap = {s['source_id']: s['canonical_instrument_id'] for s in source_rows}
    pos = [c for q in questions for c in q['candidates'] if c['label'] == 'positive']
    docs = Counter(docmap.get(c['doc_id'], c['doc_id']) for c in pos)
    universe = sorted({s['canonical_instrument_id'] for s in source_rows})
    coverage = {'primary_topic_question_counts': {t: counts[t] for t in taxonomy['topics']},
                'zero_question_topics': [t for t in taxonomy['topics'] if not counts[t]],
                'positive_canonical_document_counts': dict(docs), 'positive_document_count': len(docs),
                'source_universe_canonical_documents': len(universe), 'unrepresented_documents': sorted(set(universe) - set(docs)),
                'positive_families': len({c['canonical_family'] for c in pos}),
                'positive_source_groups': len({c['source_group_id'] for c in pos}),
                'required_fact_records': sum(len(q['required_facts']) for q in questions),
                'semantic_partial_overlap_pairs': sem['pair_dispositions'].get('partial_overlap_distinct', 0),
                'whole_corpus_proposition_coverage': None, 'whole_corpus_denominator_verified': False,
                'interpretation': 'Question allocation and source-family counts only. Compound fact records are not certified independent answer units. All100 are direct source-relative questions; no slang/follow-up coverage is established.'}
    summary = {'gate': 'PASS_MERGE100_SOURCE_RELATIVE_AUDIT', 'questions_retained': 100, 'duplicates_removed': 0,
               'positive_pairs': len(pos), 'negative_pairs': sum(len(q['candidates']) - 1 for q in questions),
               'maximum_pair_tokens': max(x['maximum_pair_tokens'] for x in checks), 'minimum_negatives_per_question': min(x['negative_pairs'] for x in checks),
               'source_split_pairs_audited': len(audited), 'semantic_triage_pairs_reviewed': sem['manually_reviewed_triage_pairs'],
               'semantic_corrections': len(corrections), 'metadata_repairs': sum(bool(x.get('metadata_repair')) for x in metadata.values()),
               'primary_topics_with_questions': len(counts), 'primary_topics_total': len(taxonomy['topics']),
               'train_admitted': False, 'source_relative_only': True, 'current_law_certified': False, 'provider_calls': 0,
               'gold_test_contents_opened': False,
               'question_count_reconciliation': {'current_v72_active_train_ids': 66, 'merged100_ids_distinct_from_v72': 100,
                   'distinct_ids_before_revalidation': 166, 'target_train_questions': 200,
                   'additional_train_slots_if_all_166_are_revalidated_and_admitted': 34,
                   'partial_proposition_overlap_pairs_in_merged100': 20},
               'next_locked_action': 'Reconcile V72 66 and these100 IDs under the current split/semantic contract; only if all are revalidated and admitted, source34 additional TRAIN questions for the 200 target. Separately freeze40 validation/40 test under protected source groups and run the same-protocol baseline.'}
    output.mkdir(parents=True);audit=output/'audit';audit.mkdir()
    copies=[(SPLIT/'input-pins.json','source-input-pins.json'),(split_summary,'source-summary.json'),(split_audit,'source-pair-audit.jsonl'),
            (SPLIT/'question-results.jsonl','source-question-results.jsonl'),(SPLIT/'source-revision-checks-v2.jsonl','source-revision-checks-v2.jsonl'),
            (SPLIT/'receipt.json','source-audit-receipt.json'),(SPLIT/'label-contradictions.jsonl','label-contradictions.jsonl'),
            (SEM/'summary.json','semantic-summary.json'),(SEM/'pair-reviews.jsonl','semantic-pair-reviews.jsonl'),
            (SEM/'triage.jsonl','semantic-triage.jsonl'),(SEM/'scope-findings.jsonl','semantic-scope-findings.jsonl'),
            (SEM/'corrections/diffs.jsonl','correction-diffs.jsonl'),(SEM/'corrections/context-evidence.json','correction-context-evidence.json'),
            (SEM/'corrections/summary.json','correction-summary.json'),
            (SEM/'corrections/questions.jsonl','corrected-questions.jsonl'),(SEM/'corrections/reviews.jsonl','correction-reviews.jsonl'),
            (META/'corrections-acceptance.json','corrections-acceptance.json'),(META/'metadata-decisions.jsonl','metadata-decisions.jsonl'),
            (META/'taxonomy.json','taxonomy.json'),(META/'git-transport-repair.json','git-transport-repair.json')]
    copies.extend([(INPUTS[0].parent/'manifest.json','parent-pilot50-manifest.json'),(INPUTS[1].parent/'manifest.json','parent-next50-manifest.json')])
    for src,name in copies:shutil.copyfile(src,audit/name)
    (output/'.gitattributes').write_text('* -text whitespace=cr-at-eol\n**/* -text whitespace=cr-at-eol\n',encoding='utf-8')
    writejl(output/'questions.jsonl',questions);writejl(output/'dispositions.jsonl',dispositions);writejl(output/'structural-checks.jsonl',checks)
    writej(output/'coverage.json',coverage);writej(output/'summary.json',summary)
    (output/'review.html').write_text(render(questions),encoding='utf-8')
    remaining = summary['question_count_reconciliation']['additional_train_slots_if_all_166_are_revalidated_and_admitted']
    report=('# Nghi\u1ec7m thu g\u1ed9p hai l\u00f4100 c\u00e2u\n\nGate: `'+summary['gate']+'`.\n\n100 c\u00e2u \u0111\u01b0\u1ee3c gi\u1eef,100 positive +'+str(summary['negative_pairs'])+' negative; max'+str(summary['maximum_pair_tokens'])+'/384 tokens. Ba c\u00e2u s\u1eeda ph\u1ea1m vi/fact \u0111\u00e3 rejudge; n\u0103m metadata \u0111\u01b0\u1ee3c s\u1eeda t\u1eeb query/fact nguy\u00ean v\u1eb9n. Kh\u00f4ng ph\u00e1t hi\u1ec7n duplicate ho\u00e0n to\u00e0n trong93 c\u1eb7p triage \u0111\u00e3 duy\u1ec7t;20 c\u1eb7p ch\u1ed3ng th\u00e0nh ph\u1ea7n v\u1eabn kh\u00e1c ch\u1ee7 th\u1ec3/\u0111i\u1ec1u ki\u1ec7n.\n\nNgu\u1ed3n/split:488 c\u1eb7p \u0111\u1ea7u v\u00e0o qua audit; kh\u00f4ng ph\u00e1t hi\u1ec7n overlap Gold283 ho\u1eb7c validation40. M\u1ecdi candidate m\u1edbi v\u1eabn `train_admitted:false`.\n\n\u0110\u1ed9 ph\u1ee7: ch\u1ec9'+str(len(counts))+'/9 nh\u00f3m c\u00f3 c\u00e2u; c\u00e1c nh\u00f3m c\u00f2n tr\u1ed1ng: '+', '.join(coverage['zero_question_topics'])+'. C\u00f3 positive t\u1eeb'+str(len(docs))+'/'+str(len(universe))+' v\u0103n b\u1ea3n theo registry; \u0111\u00e2y kh\u00f4ng ph\u1ea3i ph\u1ea7n tr\u0103m \u0111\u1ed9 ph\u1ee7 n\u1ed9i dung.\n\nGit provenance CRLF \u0111\u00e3 \u0111\u01b0\u1ee3c kh\u00f4i ph\u1ee5c t\u1eeb bytes local kh\u1edbp manifest v\u00e0 kh\u00f3a -text. B\u1ea3n next50-v1 v\u1eabn b\u1ecb lo\u1ea1i kh\u1ecfi s\u1eed d\u1ee5ng.\n\nTrong 280 m\u1ee5c ti\u00eau hi\u1ec7n h\u00e0nh, V72 c\u00f366 ID TRAIN v\u00e0 batch n\u00e0y th\u00eam100 ID kh\u00f4ng tr\u00f9ng ID; n\u1ebfu c\u1ea3166 \u0111\u01b0\u1ee3c revalidate/nh\u1eadn TRAIN th\u00ec c\u00f2n'+str(remaining)+' ch\u1ed7 TRAIN, kh\u00f4ng ph\u1ea3i100. Hi\u1ec7n100 c\u00e2u n\u00e0y ch\u01b0a \u0111\u01b0\u1ee3c nh\u1eadn TRAIN. Ch\u01b0a m\u1edf train: c\u00f2n freeze validation40/test40 v\u00e0 baseline c\u00f9ng protocol; kh\u00f4ng d\u00f9ng validation c\u0169 b\u00e3o h\u00f2a \u0111\u1ec3 tuy\u00ean b\u1ed1 model m\u1edbi t\u1ed1t h\u01a1n.\n')
    (output/'report.md').write_text(report,encoding='utf-8')
    writej(output/'manifest.json',{'schema':'unified37-merged100-manifest-v1','gate':summary['gate'],
        'input_questions':[{'path':p.relative_to(ROOT).as_posix(),'sha256':digest(p)} for p in INPUTS],
        'tokenizer_path':str(tokpath),'tokenizer_sha256':th,'provider_calls':0,
        'artifacts':[{'path':p.relative_to(output).as_posix(),'sha256':digest(p)} for p in sorted(output.rglob('*')) if p.is_file()]})
    return verify(output)


def verify(output):
    m=readj(output/'manifest.json')
    for pin in m['artifacts']:require(digest(output/pin['path'])==pin['sha256'],'artifact_drift:'+pin['path'])
    for pin in m['input_questions']:require(digest(ROOT/pin['path'])==pin['sha256'],'parent_drift')
    tok=Tokenizer.from_file(m['tokenizer_path']);tok.no_padding();tok.no_truncation()
    require(digest(Path(m['tokenizer_path']))==m['tokenizer_sha256'],'tokenizer_drift')
    rows=readjl(output/'questions.jsonl');require(len(rows)==len({q['id'] for q in rows})==100,'count')
    for q in rows:
        require(q['train_admitted'] is False and q['source_relative_only'] is True,'scope_flags')
        structural(copy.deepcopy(q),tok,m['tokenizer_sha256'])
    return {'gate':m['gate'],'verified_questions':len(rows),'artifact_hashes_verified':len(m['artifacts'])}


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--verify',action='store_true');ap.add_argument('--output',type=Path,default=OUT)
    ap.add_argument('--split-summary',type=Path,default=SPLIT/'summary.json');ap.add_argument('--split-audit',type=Path,default=SPLIT/'source-gate-audit.jsonl')
    args=ap.parse_args();print(json.dumps(verify(args.output) if args.verify else build(args.output,args.split_summary,args.split_audit),ensure_ascii=False,indent=2))
