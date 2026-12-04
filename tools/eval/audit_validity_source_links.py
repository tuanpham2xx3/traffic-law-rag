"""Corpus-bound date-source provenance census, never legal applicability."""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import re

CORPUS = Path('reports/final-acceptance-next-v1/corpus/tt65-split-v1/corpus_v1_chunks.candidate.jsonl')
CORPUS_SHA = '0b76514fd2987e6d5b085e8c1a6a3e025efd448e6b46295f6c9cc83069cf9f21'
ROOT = Path('reports/source-aware-retrieval-next-v1')
START = re.compile(r'có\s+hiệu\s+lực(?:\s+thi\s+hành)?\s+(?:kể\s+)?từ\s+ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})', re.I)
SELF = re.compile(r'(?:luật|nghị\s+định|thông\s+tư)\s+này', re.I)
FOREIGN_NAMED = re.compile(r'(?:luật|nghị\s+định|thông\s+tư)\s+(?:số\s+)?\d+\s*/', re.I)
EXCEPTION = re.compile(r'\btrừ\b|ngoại\s+lệ|chuyển\s+tiếp|theo\s+quy\s+định\s+của\s+pháp\s+luật|(?:điểm|khoản)\s+\d', re.I)


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def doc_family(doc):
    return re.sub(r'-P[12]$', '', doc) if isinstance(doc, str) else None


def witnesses(source):
    body = source['text']
    found = []
    issues = []
    for match in START.finditer(body):
        # Syntactic self-reference only; not a semantic authority/validity proof.
        prefix = body[max(0, match.start() - 300):match.start()]
        self_refs = list(SELF.finditer(prefix))
        if not self_refs or FOREIGN_NAMED.search(prefix[self_refs[-1].end():]):
            issues.append('effective_phrase_without_own_document_reference')
            continue
        try:
            iso = date(int(match[3]), int(match[2]), int(match[1])).isoformat()
        except ValueError:
            issues.append('invalid_explicit_date')
            continue
        found.append({'date': iso, 'start': match.start(), 'end': match.end(),
                      'origin_quote': match.group(), 'source_body_sha256': digest(body)})
    if len({w['date'] for w in found}) > 1:
        issues.append('multiple_contradictory_effective_dates')
    elif len(found) > 1:
        issues.append('multiple_effective_phrases_ambiguous')
    if not found:
        issues.append('no_unique_authoritative_effective_date_phrase')
    return {'source_chunk_id': source['chunk_id'], 'doc_id': source.get('doc_id'),
            'official_symbol': source.get('official_symbol'), 'source_body_sha256': digest(body),
            'source_record_sha256': digest(json.dumps(source, ensure_ascii=False, sort_keys=True, separators=(',', ':'))),
            'page_start': source.get('page_start'), 'page_end': source.get('page_end'),
            'source_md': source.get('source_md'), 'witnesses': found,
            'exception_text_flagged': bool(EXCEPTION.search(body)),
            'issues': sorted(set(issues)), 'applicability_verified': False}


def audit(records):
    by_id = {}
    for row in records:
        cid = row.get('chunk_id')
        if not isinstance(cid, str) or not cid or cid in by_id or not isinstance(row.get('text'), str):
            raise ValueError('duplicate_or_malformed_corpus_source')
        by_id[cid] = row
    source_ids = set()
    for row in records:
        validity = row.get('validity')
        if isinstance(validity, dict) and isinstance(validity.get('source_chunk_ids'), list):
            source_ids.update(s for s in validity['source_chunk_ids'] if isinstance(s, str))
    sources = {cid: witnesses(by_id[cid]) for cid in sorted(source_ids) if cid in by_id}
    rows = []
    issue_counts = Counter()
    for target in records:
        validity = target.get('validity')
        issues = []
        links = []
        if not isinstance(validity, dict):
            validity = {}
            issues.append('missing_validity_metadata')
        verified = validity.get('effective_date_verified')
        raw_date = validity.get('effective_date')
        if verified is not True:
            issues.append('false_or_missing_verified_flag')
        if 'effective_date_verified' in target and target['effective_date_verified'] is not verified:
            issues.append('top_level_verification_conflict')
        try:
            expected = date.fromisoformat(raw_date).isoformat() if isinstance(raw_date, str) else None
            if expected is None or expected != raw_date:
                issues.append('missing_or_noncanonical_metadata_date')
        except ValueError:
            expected = None
            issues.append('invalid_metadata_date')
        if 'effective_date' in target and target['effective_date'] != raw_date:
            issues.append('top_level_date_conflict')
        references = validity.get('source_chunk_ids')
        if (not isinstance(references, list) or not references or any(not isinstance(s, str) or not s for s in references)
                or len(set(s for s in references if isinstance(s, str))) != len(references)):
            issues.append('missing_malformed_or_duplicate_source_ids')
            references = references if isinstance(references, list) else []
        distinct_dates = set()
        for cid in references:
            problems = []
            if not isinstance(cid, str) or cid not in by_id:
                problems.append('dangling_source_id')
                links.append({'source_chunk_id': cid if isinstance(cid, str) else None,
                              'link_valid': False, 'issues': problems, 'applicability_verified': False})
                continue
            source, evidence = by_id[cid], sources[cid]
            if (not target.get('doc_id') or not source.get('doc_id') or
                    doc_family(target['doc_id']) != doc_family(source['doc_id'])):
                problems.append('foreign_document_identity')
            if not target.get('official_symbol') or target.get('official_symbol') != source.get('official_symbol'):
                problems.append('foreign_or_missing_official_symbol')
            problems.extend(evidence['issues'])
            dates = {w['date'] for w in evidence['witnesses']}
            distinct_dates.update(dates)
            if len(dates) != 1 or expected not in dates:
                problems.append('effective_date_disagrees_or_unresolved')
            if verified is not True or expected is None:
                problems.append('target_date_not_verified')
            links.append({'source_chunk_id': cid, 'source_body_sha256': evidence['source_body_sha256'],
                          'link_valid': not problems, 'issues': sorted(set(problems)),
                          'exception_text_flagged': evidence['exception_text_flagged'],
                          'applicability_verified': False})
        if len(distinct_dates) > 1:
            issues.append('multiple_linked_effective_dates')
        link_issues = [i for link in links for i in link['issues']]
        if link_issues:
            issues.append('one_or_more_source_links_unusable')
        # No independently valid link is sufficient to certify temporal scope.
        valid = bool(links) and not issues and all(link['link_valid'] for link in links)
        allissues = sorted(set(issues + link_issues))
        issue_counts.update(allissues)
        rows.append({'chunk_id': target['chunk_id'], 'doc_id': target.get('doc_id'),
                     'official_symbol': target.get('official_symbol'), 'metadata_effective_date': raw_date,
                     'metadata_effective_date_verified': verified, 'provenance_links_usable': valid,
                     'link_count': len(links), 'links': links, 'issues': allissues,
                     'exception_text_flagged': any(link.get('exception_text_flagged') for link in links),
                     'applicability_verified': False})
    return {'version': 'validity-source-link-census-v1', 'shadow_only': True, 'promoted': False,
            'provider_calls': 0, 'encoding_calls': 0, 'serving_changes': 0,
            'corpus_count': len(records), 'linked_source_id_count': len(source_ids),
            'existing_source_id_count': len(sources), 'dangling_source_ids': sorted(source_ids - set(by_id)),
            'verified_metadata_rows': sum(r['metadata_effective_date_verified'] is True for r in rows),
            'all_links_provenance_usable_rows': sum(r['provenance_links_usable'] for r in rows),
            'valid_link_occurrences': sum(l['link_valid'] for r in rows for l in r['links']),
            'exception_flagged_rows': sum(r['exception_text_flagged'] for r in rows),
            'issue_counts': dict(sorted(issue_counts.items())), 'sources': sources, 'rows': rows,
            'applicability_verified': False, 'expiry_verified': False, 'current_law_verified': False,
            'limits': ['Only exact corpus provenance and explicit own-document date phrases are checked.',
                       'Exception text is flagged, never scoped or applied to other provisions.',
                       'A valid date source link is NOT proof of legal applicability, expiry, amendment resolution or current law.',
                       'Authoritative PDF authenticity and OCR fidelity are not revalidated by this syntactic census.',
                       'Historical cited dates are ignored unless anchored by the exact effective-date phrase.',
                       'Raw text/record SHA values are computed directly; legacy content_hash is not assumed a raw-body hash.']}


def run(corpus=CORPUS, root=ROOT):
    names = ('validity-link-audit.json', 'validity-link-audit.md')
    if any((root / n).exists() for n in names):
        raise ValueError('immutable_audit_exists')
    if sha(corpus) != CORPUS_SHA:
        raise ValueError('frozen_corpus_drift')
    records = [json.loads(l) for l in corpus.read_text(encoding='utf-8').splitlines() if l.strip()]
    if len(records) != 5613:
        raise ValueError('corpus_denominator')
    result = audit(records)
    if sha(corpus) != CORPUS_SHA:
        raise ValueError('corpus_drift_during_audit')
    result['input_pins'] = {str(corpus.resolve()): CORPUS_SHA, str(Path(__file__).resolve()): sha(Path(__file__))}
    root.mkdir(parents=True, exist_ok=True)
    with (root / names[0]).open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    lines = ['# Validity date-source provenance census', '',
             f"All {result['corpus_count']} raw corpus records; {result['verified_metadata_rows']} nested verified metadata records.",
             f"All-linked-source provenance usable: {result['all_links_provenance_usable_rows']}; valid link occurrences: {result['valid_link_occurrences']}.",
             f"Unique linked source IDs: {result['linked_source_id_count']}; dangling IDs: {len(result['dangling_source_ids'])}.",
             f"Exception text flagged on {result['exception_flagged_rows']} targets; applicability remains unresolved for ALL rows.", '',
             '## Defect census (overlapping counts)', '', '| Issue | Rows |', '| --- | ---: |']
    lines += [f'| {k} | {v} |' for k, v in result['issue_counts'].items()]
    lines += ['', '## Limits', '', *result['limits'], '',
              'Detailed per-target links, source body/record hashes, exact date quotes/offsets and pages are in the JSON.',
              'No Gold case IDs, provider/encoding calls, corpus edits, allocation or serving changes.']
    with (root / names[1]).open('x', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--corpus', type=Path, default=CORPUS)
    p.add_argument('--root', type=Path, default=ROOT)
    report = run(**vars(p.parse_args()))
    print(json.dumps({k: report[k] for k in ('corpus_count', 'all_links_provenance_usable_rows', 'issue_counts')}, ensure_ascii=True))
