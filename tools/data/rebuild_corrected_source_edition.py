"""Rebuild an isolated parser-correction candidate; never admits train data."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import difflib
import hashlib
import json
import re
from pathlib import Path

from traffic_corpus.chunking.__main__ import _disambiguate_duplicate_ids
from traffic_corpus.chunking.splitter import chunk_markdown_file
from traffic_corpus.chunking.table_fact_chunks import fact_to_chunk

PIN = 'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e'
DEFAULT_SOURCE = Path('reports/production-candidate-20261010/P4/source-corpus.jsonl')
DEFAULT_EXTERNAL = Path('C:/PROJECT/GP-corpus-clean-v2')
DEFAULT_OUT = Path('reports/reranker-source-correction-20261027')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def body_hash(row):
    return hashlib.sha256(str(row.get('text', '')).encode('utf-8')).hexdigest()


def map_rows(old_rows, new_rows):
    """Do not trust IDs or inherited article metadata when mapping a parser fix."""
    by_body = defaultdict(list)
    by_doc = defaultdict(list)
    for row in new_rows:
        by_body[(row['doc_id'], body_hash(row))].append(row)
        by_doc[row['doc_id']].append(row)
    result = []
    for old in old_rows:
        matches = by_body[(old['doc_id'], body_hash(old))]
        status = 'ambiguous' if len(matches) > 1 else 'unmatched'
        if len(matches) == 1:
            new = matches[0]
            status = ('exact_body_same_location' if old.get('article_path') == new.get('article_path')
                      else 'exact_body_metadata_changed')
        elif not matches:
            text = old.get('text') or ''
            # Containment only proposes candidates. It never certifies split/labels.
            matches = [r for r in by_doc[old['doc_id']]
                       if text and text in (r.get('text') or '')
                       and old.get('page_start') == r.get('page_start')]
            status = 'contained_requires_review' if len(matches) == 1 else ('ambiguous' if matches else 'unmatched')
        result.append({'old_id': old['chunk_id'], 'old_body_sha256': body_hash(old),
                       'old_article_path': old.get('article_path'), 'status': status,
                       'old_pages': [old.get('page_start'), old.get('page_end')],
                       'new_ids': [r['chunk_id'] for r in matches],
                       'new_body_sha256': [body_hash(r) for r in matches],
                       'new_article_paths': [r.get('article_path') for r in matches],
                       'new_pages': [[r.get('page_start'), r.get('page_end')] for r in matches],
                       'train_admitted': False})
    return result


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def audit_mapping(source, out):
    """Explain unresolved ID mappings without certifying semantic labels."""
    source, out = Path(source), Path(out)
    old = {r['chunk_id']: r for r in load(source)}
    new = load(out / 'source-corpus.candidate.jsonl')
    mapping = json.loads((out / 'chunk-mapping.json').read_text(encoding='utf-8'))
    new_by_id = {r['chunk_id']: r for r in new}
    findings = []
    for entry in mapping:
        if entry['status'] not in {'unmatched', 'ambiguous', 'contained_requires_review'}:
            continue
        row = old[entry['old_id']]
        matches = [new_by_id[cid] for cid in entry['new_ids']]
        finding = {'old_id': row['chunk_id'], 'mapping_status': entry['status'],
                   'old_body_sha256': body_hash(row), 'old_article_path': row.get('article_path')}
        if entry['status'] == 'ambiguous':
            finding.update(body_preserved=True, reason='Exact body occurs in multiple new chunks; canonical destination cannot be chosen from body alone.',
                           destination_ids=entry['new_ids'])
        elif entry['status'] == 'contained_requires_review':
            finding.update(body_preserved=bool(matches and row['text'] in matches[0]['text']),
                           reason='Old fragment merged into a longer corrected chunk; exact containment is not label or split certification.',
                           destination_ids=entry['new_ids'])
        else:
            candidates = [r for r in new if r['doc_id'] == row['doc_id']
                          and r.get('page_start') is not None and row.get('page_start') is not None
                          and r['page_start'] <= row['page_end'] + 1
                          and r['page_end'] >= row['page_start'] - 1]
            token_owners, tokens = [], []
            for candidate in candidates:
                words = candidate['text'].split()
                tokens.extend(words)
                token_owners.extend([candidate['chunk_id']] * len(words))
            old_tokens = row['text'].split()
            matcher = difflib.SequenceMatcher(None, old_tokens, tokens, autojunk=False)
            blocks = matcher.get_matching_blocks()
            covered = sum(b.size for b in blocks)
            destinations = list(dict.fromkeys(token_owners[i] for b in blocks for i in range(b.b, b.b + b.size)))
            missing = [' '.join(old_tokens[a:b]) for tag, a, b, c, d in matcher.get_opcodes() if tag in {'delete', 'replace'}]
            finding.update(body_preserved=covered == len(old_tokens),
                           reason='Compare ordered whitespace tokens across nearby corrected chunks. Extra inherited clause introductions or whitespace/splitting changes may interrupt exact substring. Missing token spans are reported explicitly; this is not an automatic ID mapping.',
                           old_tokens=len(old_tokens), retained_ordered_tokens=covered,
                           unmatched_token_spans=missing, destination_ids=destinations,
                           comparison_window='same doc, page interval intersect old span expanded by1 physical page')
            chapter_moves = [s for s in missing if re.fullmatch(r'Chương [IVXLCDM]+', s)]
            if missing and len(chapter_moves) == len(missing):
                metadata_matches = {s: [r['chunk_id'] for r in candidates
                                       if str((r.get('article_path') or {}).get('chapter') or '').startswith(s)]
                                    for s in chapter_moves}
                finding['heading_moves'] = metadata_matches
                finding['content_conserved_as_structural_metadata'] = all(metadata_matches.values())
                finding['reason'] = 'Only standalone chapter markers left the prior legal body; they are now retained as chapter metadata on nearby chunks. Legal body tokens otherwise retained. Not an exact-body mapping or semantic certification.'
        finding['content_conserved'] = finding['body_preserved'] or finding.get('content_conserved_as_structural_metadata', False)
        findings.append(finding)
    affected = [e for e in mapping if e['old_id'] in {'ND-168-2024::dieu_42::0971', 'ND-168-2024::dieu_42::khoan_3::0972'}]
    result = {'reviewer': 'Codex deterministic offline comparison',
              'gate': 'PASS_CONTENT_CONSERVATION_DIAGNOSTIC' if all(f['content_conserved'] for f in findings) else 'STOP_CONTENT_LOSS_UNRESOLVED',
              'mapping_statuses_reviewed': dict(Counter(f['mapping_status'] for f in findings)),
              'reviewed_rows': len(findings), 'rows_without_content_conservation_evidence': sum(not f['content_conserved'] for f in findings),
              'affected_0971_0972': affected, 'findings': findings,
              'limits': 'Token conservation is whitespace-normalized, not PDF layout or legal semantic correctness. Ambiguous IDs remain unresolved. No split, validity or training label admitted; whole-source hold remains.',
              'source_sha256': sha(source), 'new_corpus_sha256': sha(out/'source-corpus.candidate.jsonl'),
              'mapping_sha256': sha(out/'chunk-mapping.json')}
    write(out / 'content-mapping-audit.json', result)
    return result


def run(source=DEFAULT_SOURCE, external=DEFAULT_EXTERNAL, out=DEFAULT_OUT):
    source, external, out = map(Path, (source, external, out))
    if sha(source) != PIN:
        raise ValueError('frozen_source_hash_mismatch')
    if out.exists():
        raise FileExistsError('Edition output already exists; never overwrite a source edition')
    old = load(source)
    frozen_build = external / 'data/laws/runtime/corpus/build/rag-v10-validity'
    if sha(frozen_build / 'candidate/corpus_v1_chunks.jsonl') != PIN:
        raise ValueError('historical_lineage_hash_mismatch')
    lineage = json.loads((frozen_build / 'candidate_manifest.json').read_text(encoding='utf-8'))
    workspace = external / 'data/laws/workspace_v2'
    normative = sorted((workspace / 'documents/normative').glob('*.md'))
    facts_path = workspace / 'documents/tables_semantic/approved_table_facts.jsonl'
    facts = load(facts_path)
    tables = [r for r in old if r.get('level') == 'table_fact']
    expected_tables = {r['chunk_id']: body_hash(r) for r in tables}
    generated_tables = [fact_to_chunk(f) for f in facts]
    if {r['chunk_id']: body_hash(r) for r in generated_tables} != expected_tables:
        raise ValueError('approved_table_body_or_id_drift')
    if len(normative) != lineage['normative_documents_included'] or len(tables) != lineage['table_fact_chunks']:
        raise ValueError('historical_source_count_drift')
    rows, warnings = [], []
    for path in normative:
        if 'allowed_for_normative_index: true' not in path.read_text(encoding='utf-8'):
            raise ValueError(f'normative_not_approved:{path}')
        chunks, notes, _ = chunk_markdown_file(path, repo_root=external)
        rows.extend(c.as_dict() for c in chunks)
        warnings.extend(notes)
    rows = _disambiguate_duplicate_ids(rows)
    # Preserve table fact rows exactly: regenerating them with current catalogue
    # changes187 rows' role/topics/law metadata unrelated to this parser defect.
    rows += tables
    if len({r['chunk_id'] for r in rows}) != len(rows):
        raise ValueError('duplicate_new_chunk_ids')
    mapping = map_rows(old, rows)
    input_paths = [source, frozen_build / 'candidate_manifest.json', facts_path,
                   workspace / 'manifests/corpus_source_manifest.yaml',
                   external / 'data/laws/metadata/validity_overrides.runtime_v2.candidate.yaml', *normative]
    code_paths = [Path(__file__), Path('traffic_corpus/chunking/splitter.py'),
                  Path('traffic_corpus/chunking/parser.py'), Path('traffic_corpus/chunking/schema.py'),
                  Path('traffic_corpus/chunking/table_fact_chunks.py')]
    out.mkdir(parents=True)
    with (out / 'source-corpus.candidate.jsonl').open('w', encoding='utf-8', newline='\n') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
    write(out / 'chunk-mapping.json', mapping)
    summary = {'gate': 'CANDIDATE_ONLY_SOURCE_SPLIT_HOLD', 'source_integrity_hold_retained': True,
               'old_rows': len(old), 'new_rows': len(rows), 'normative_files': len(normative),
               'old_non_table': len(old)-len(tables), 'new_non_table': len(rows)-len(tables),
               'table_fact_rows_preserved_exactly': len(tables),
               'raw_form_files_excluded_from_rebuild': len(list((workspace/'documents/forms_raw').glob('*.md'))),
               'old_form_doc_ids_not_regenerated': sorted({r['doc_id'] for r in old} - {r['doc_id'] for r in rows}),
               'mapping_statuses': dict(Counter(m['status'] for m in mapping)), 'warnings': warnings,
               'train_admitted': 0, 'production_modified': False, 'indexes_built': False,
               'validity_status': 'Not rebound or recertified. Rebuilt normative rows do not inherit old validity metadata.',
               'mapping_limits': 'Exact body supports provenance only, not label/split validity. same_location means article_path only; compare recorded page spans separately. Containments and ambiguities require review; no fuzzy mapping auto-admitted.',
               'source_limits': 'Current Markdown files verified available but historical manifest did not pin their hashes; no claim all current Markdown bytes equal original build inputs.',
               'next_gate': 'Full content/heading/PDF audit, source groups/Gold/heldout split reconstruction and affected label rejudgment before any training or generation.'}
    write(out / 'summary.json', summary)
    write(out / 'manifest.json', {'edition': out.name, 'gate': summary['gate'],
          'inputs': {str(p): sha(p) for p in input_paths}, 'code': {str(p): sha(p) for p in code_paths},
          'outputs': {p.name: sha(p) for p in out.iterdir() if p.is_file()}, 'train_admitted': 0})
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--external', type=Path, default=DEFAULT_EXTERNAL)
    parser.add_argument('--out', type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.external, args.out), ensure_ascii=False))
