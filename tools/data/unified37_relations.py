"""Import historical legal relations without promoting review or validity gates.

All outputs are derived: source bytes, raw edges, timeline and dispositions remain
unchanged. Discovery mentions are a separate class, never atomic legal events.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path


LEGAL_OPERATIONS = {'amends', 'adds', 'replaces', 'repeals'}
STRUCTURAL_OPERATIONS = {'duplicate', 'lexical_overlap', 'split', 'same_source_group',
                         'same_family', 'overlap', 'lexical', 'source_group'}
EFFECT_PATTERN = re.compile(r'sửa\s+đổi|bổ\s+sung|thay\s+thế|bãi\s+bỏ|hết\s+hiệu\s+lực', re.I)
CITATION_PATTERN = re.compile(r'\b(?:Điều\s*\d+|khoản\s*\d+)|\d+/\d{4}/(?:NĐ-CP|TT-[A-ZĐ]+|QH\d+|VBHN-[A-ZĐ]+)', re.I)
PAGE_PATTERN = re.compile(r'<!--\s*(?:tc_page\s*:\s*|page\s*[:=]?\s*)(\d+)[^>]*-->', re.I)
SYMBOL_PATTERN = re.compile(r'(?<!\d)(\d+)/(\d{4})/(NĐ-CP|TT-[A-ZĐ]+|QH\d+|VBHN-[A-ZĐ]+)', re.I)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hash(path: Path) -> str:
    return _sha(path.read_bytes())


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def _canonical(alias: str | None) -> str | None:
    return re.sub(r'-(?:PART|P)\d+$', '', alias) if alias else None


def _part(alias: str | None) -> str | None:
    match = re.search(r'-(PART\d+|P\d+)$', alias or '')
    return match.group(1) if match else None


def normalize_relationships(records: list[dict], documents: list[dict]) -> list[dict]:
    """Canonicalize endpoints while retaining aliases and all inherited evidence.

    A known date or historical PASS does not constitute new verification. Missing
    endpoints remain unresolved; explicit absent instruments become external nodes.
    """
    aliases = {}
    for doc in documents:
        instrument = doc.get('instrument_id') or doc.get('canonical_doc_id')
        if not instrument:
            raise ValueError('Document has no canonical instrument identity')
        for alias in [instrument, *doc.get('source_ids', []), *doc.get('aliases', [])]:
            if alias in aliases and aliases[alias] != instrument:
                raise ValueError(f'Ambiguous alias: {alias}')
            aliases[alias] = instrument
    result = []
    for record in records:
        row = copy.deepcopy(record)
        row['historical_record'] = copy.deepcopy(record)
        for endpoint in ('source', 'target'):
            alias = record.get(f'{endpoint}_doc')
            canonical = aliases.get(alias, _canonical(alias))
            row[f'{endpoint}_alias'] = alias
            row[f'{endpoint}_doc'] = canonical
            row[f'{endpoint}_part_id'] = _part(alias)
            row[f'{endpoint}_resolution'] = ('unresolved_missing_identity' if canonical is None else
                'internal_bundle_instrument' if canonical in aliases else 'external_missing_from_bundle')
        operation = record.get('operation', record.get('kind'))
        record_type = record.get('record_type')
        if record_type == 'source_discovery_mention':
            category = 'discovery_mention'
        elif record_type == 'declared_document_relation':
            category = 'declared_document_relation'
        elif operation in STRUCTURAL_OPERATIONS or record_type == 'structural_link':
            category = 'structural_link'
        elif operation in LEGAL_OPERATIONS:
            category = 'historical_legal_effect'
        elif operation in ('citation', 'cites', 'reference'):
            category = 'citation'
        else:
            category = 'other_relation'
        disposition = record.get('final_acceptance_v13') or {}
        row.update({
            'relationship_class': category,
            'inherited_disposition': disposition.get('disposition', record.get('disposition')),
            'admitted': False,
            'verified_atomic_event': False,
            'date_certified': False,
            'current_legal_validity_certified': False,
            'current_source_binding_verified': False,
            'target_current_binding_verified': False,
            'review_state': 'inherited_evidence_only_no_new_legal_adjudication',
        })
        if row['source_doc'] == 'ND-236-2026':
            row['provenance_override'] = {
                'authority': 'user decision 2026-10-30 in AGENTS.md',
                'scope': 'internal_reference_criticism_only',
                'decision': 'Preserve literal Điều12 in official PDF and TVPL; do not infer another target or date scope.',
                'does_not_certify': ['current legal validity', 'whole-source fidelity', 'TRAIN admission', 'relation closure'],
            }
        result.append(row)
    return result


def _symbol_targets(quote: str) -> list[dict]:
    found = []
    for match in SYMBOL_PATTERN.finditer(quote):
        number, year, kind = match.groups()
        upper = kind.upper()
        if upper == 'NĐ-CP':
            candidate = f'ND-{int(number)}-{year}'
        elif upper.startswith('TT-'):
            candidate = f'TT-{int(number)}-{year}-{upper[3:]}'
        else:
            candidate = None
        found.append({'literal_symbol': match.group(), 'candidate_doc_id': candidate,
                      'resolution_verified': False})
    return found


def scan_source(text: str, source: dict) -> list[dict]:
    """Return exact matching lines, including local page markers when present.

    Scanning is lexical discovery, not semantic legal extraction. A page marker is
    a locator from Markdown, not independent PDF image verification.
    """
    rows = []
    page = None
    offset = 0
    frontmatter = text.startswith('---\n') or text.startswith('---\r\n')
    for number, raw in enumerate(text.splitlines(keepends=True), 1):
        line = raw.rstrip('\r\n')
        if frontmatter:
            if number > 1 and line == '---':
                frontmatter = False
            offset += len(raw)
            continue
        marker = PAGE_PATTERN.search(line)
        if marker:
            page = int(marker.group(1))
            offset += len(raw)
            continue
        effect = EFFECT_PATTERN.search(line)
        citation = CITATION_PATTERN.search(line)
        if effect or citation:
            quote_hash = _sha(line.encode('utf-8'))
            rows.append({
                'record_id': f"mention:{source.get('source_id')}:{number}:{quote_hash[:16]}",
                'record_type': 'source_discovery_mention',
                'source_doc': source.get('instrument_id'), 'source_id': source.get('source_id'),
                'part_id': source.get('part_id'), 'target_doc': None,
                'mention_kind': 'legal_effect_language' if effect else 'citation_language',
                'operation': 'mention', 'quote': line, 'quote_sha256': quote_hash,
                'line_start': number, 'line_end': number, 'character_start': offset,
                'character_end': offset + len(line), 'physical_page': page,
                'page_coordinate_system': 'physical_pdf_part_local',
                'page_binding_verified': False, 'page_locator_source': 'markdown_marker' if page else None,
                'source_markdown_path': source.get('markdown_path'),
                'source_markdown_sha256': source.get('markdown_sha256'),
                'pdf_bindings': copy.deepcopy(source.get('pdf_bindings', [])),
                'symbol_candidates': _symbol_targets(line),
                'verified_atomic_event': False, 'admitted': False,
                'disposition': 'discovery_only_requires_source_and_scope_review',
            })
        offset += len(raw)
    return rows


def build_relationships(bundle: Path, discovery_path: Path, output: Path | None = None) -> dict:
    """Validate pinned inputs, then atomically emit a new relationships directory."""
    bundle, discovery_path = Path(bundle), Path(discovery_path)
    output = Path(output) if output is not None else bundle / 'relationships'
    if output.exists():
        raise FileExistsError(output)
    discovery = json.loads(discovery_path.read_text(encoding='utf-8'))
    input_pins = []
    for item in discovery['inputs']:
        path = Path(item['path'])
        if _hash(path) != item['sha256']:
            raise ValueError(f'Historical input hash mismatch: {path}')
        input_pins.append(item)
    documents = _read_jsonl(bundle / 'documents.jsonl')
    sources = _read_jsonl(bundle / 'sources.jsonl')
    if len(documents) != 33 or len(sources) != 37:
        raise ValueError('Expected33 instruments and37 source files')
    source_manifest = json.loads((bundle / 'source-manifest.json').read_text(encoding='utf-8'))
    for item in source_manifest['files']:
        if _hash(bundle / item['path']) != item['sha256']:
            raise ValueError(f'Bundle input hash mismatch: {item["path"]}')
    input_pins.extend({'path': str(bundle / name), 'sha256': _hash(bundle / name)}
                      for name in ('documents.jsonl', 'sources.jsonl', 'source-manifest.json'))
    pinned = {Path(item['path']).as_posix(): Path(item['path']) for item in discovery['inputs']}
    def historical(suffix: str):
        matches = [p for name, p in pinned.items() if name.endswith(suffix)]
        if len(matches) != 1:
            raise ValueError(f'Expected one pinned historical artifact: {suffix}')
        return json.loads(matches[0].read_text(encoding='utf-8'))
    registry = historical('integrated-v10/audit/normalized-registry.json')
    dispositions = historical('final-acceptance-v13/all-edge-dispositions.json')
    timeline = historical('integrated-v10/timeline.json')
    by_disposition = {row['edge_id']: row for row in dispositions}
    by_timeline = {row['edge_id']: row for row in timeline}
    edge_ids = [row['edge_id'] for row in registry['edges']]
    if len(edge_ids) != 533 or len(set(edge_ids)) != len(edge_ids):
        raise ValueError('Expected533 unique historical legal-effect edges')
    if set(edge_ids) != set(by_disposition) or set(edge_ids) != set(by_timeline):
        raise ValueError('Historical dispositions/timeline do not join exactly')
    imported = []
    for edge in registry['edges']:
        if edge.get('operation') not in LEGAL_OPERATIONS:
            raise ValueError('Non-legal operation in historical legal-effect registry')
        row = copy.deepcopy(edge)
        row['final_acceptance_v13'] = by_disposition[edge['edge_id']]
        row['historical_timeline'] = by_timeline[edge['edge_id']]
        imported.append(row)
    effects = normalize_relationships(imported, documents)
    declared = normalize_relationships([
        {**row, 'record_id': f'declared:{index:03d}', 'record_type': 'declared_document_relation'}
        for index, row in enumerate(discovery['historical_base_metadata_relations'], 1)], documents)
    mentions = []
    coverage = []
    source_lookup = {}
    for source in sources:
        path = bundle / source['markdown_path']
        raw = path.read_bytes()
        if _sha(raw) != source['markdown_sha256']:
            raise ValueError(f'Source hash mismatch: {path}')
        rows = scan_source(raw.decode('utf-8'), source)
        mentions.extend(rows)
        source_lookup[source['source_id']] = source
        coverage.append({'source_id': source['source_id'], 'instrument_id': source['instrument_id'],
                         'part_id': source.get('part_id'), 'markdown_path': source['markdown_path'],
                         'markdown_sha256': source['markdown_sha256'], 'scanned_full_text': True,
                         'line_count': len(raw.decode('utf-8').splitlines()), 'mention_count': len(rows),
                         'effect_language_mentions': sum(r['mention_kind'] == 'legal_effect_language' for r in rows),
                         'citation_language_mentions': sum(r['mention_kind'] == 'citation_language' for r in rows),
                         'mentions_without_page_marker': sum(r['physical_page'] is None for r in rows),
                         'legal_discovery_complete': False})
    # Hash-matching PDF presence is a separate property from quote/locator binding.
    for row in effects:
        evidence = row.get('evidence') or {}
        digest = evidence.get('snapshot_sha256')
        matches = [{'source_id': s['source_id'], 'part_id': s.get('part_id'),
                    'pdf_path': p['path'], 'sha256': p['sha256']}
                   for s in sources if s['instrument_id'] == row['source_doc']
                   for p in s.get('pdf_bindings', []) if digest and p['sha256'] == digest]
        row['selected_bundle_pdf_matches'] = matches
        row['historical_pdf_hash_present_in_bundle'] = bool(matches)
        row['current_binding_disposition'] = 'pending_exact_quote_page_and_target_edition_rebind'
    known = {d['instrument_id'] for d in documents}
    endpoint_ids = {row[key] for row in [*effects, *declared] for key in ('source_doc', 'target_doc') if row.get(key)}
    nodes = [{'instrument_id': d['instrument_id'], 'node_type': 'bundle_instrument',
              'source_ids': d['source_ids'], 'text_available': True} for d in documents]
    nodes.extend({'instrument_id': identifier, 'node_type': 'external_instrument',
                  'source_ids': [], 'text_available': False,
                  'disposition': 'missing_from_selected37_no_text_fabricated'} for identifier in sorted(endpoint_ids - known))
    # Literal citation candidates remain distinct from verified instrument identity.
    candidate_ids = {candidate['candidate_doc_id'] for mention in mentions
                     for candidate in mention['symbol_candidates'] if candidate['candidate_doc_id']}
    for identifier in sorted(candidate_ids - {n['instrument_id'] for n in nodes}):
        nodes.append({'instrument_id': identifier, 'node_type': 'external_citation_candidate',
                      'source_ids': [], 'text_available': False, 'identity_verified': False,
                      'disposition': 'lexical_symbol_candidate_only_not_legal_event_endpoint'})
    per_doc = []
    for doc in documents:
        identifier = doc['instrument_id']
        scans = [r for r in coverage if r['instrument_id'] == identifier]
        per_doc.append({'instrument_id': identifier, 'source_ids': doc['source_ids'],
                        'sources_scanned': len(scans), 'all_sources_scanned': len(scans) == len(doc['source_ids']),
                        'mentions': sum(r['mention_count'] for r in scans),
                        'historical_outgoing_effects': sum(r['source_doc'] == identifier for r in effects),
                        'historical_incoming_effects': sum(r['target_doc'] == identifier for r in effects),
                        'incoming_complete': False, 'outgoing_complete': False, 'current_legal_validity_certified': False})
    summary = {'schema': 'unified37-relationships-v1', 'provider_calls': 0,
               'reviewer': 'Codex /root/inventory37_relations deterministic importer; no new legal adjudication',
               'instrument_count': len(documents), 'source_files_scanned': len(coverage),
               'historical_legal_effects': len(effects), 'operation_counts': dict(Counter(r['operation'] for r in effects)),
               'declared_document_relations': len(declared), 'discovery_mentions': len(mentions),
               'mention_kind_counts': dict(Counter(r['mention_kind'] for r in mentions)),
               'nodes_by_type': dict(Counter(r['node_type'] for r in nodes)),
               'historical_effect_sources_missing_from37': sorted({r['source_doc'] for r in effects} - known),
               'historical_effect_targets_missing_from37': sorted({r['target_doc'] for r in effects} - known),
               'historical_pdf_hash_present_count': sum(r['historical_pdf_hash_present_in_bundle'] for r in effects),
               'exact_current_source_bindings_verified': 0, 'verified_atomic_events': 0,
               'inherited_dispositions': dict(Counter(r['inherited_disposition'] for r in effects)),
               'date_certified_count': 0, 'current_legal_validity_certified': False, 'train_admitted': False,
               'scan_inventory_gate': 'PASS37_SOURCES33_INSTRUMENTS_SCANNED',
               'gate': 'STOP_NOT_MET_TABLE_OR_RELATION_BINDING',
               'binding_blocker': 'Historical PDF hash matches do not reverify exact operative quote/page and target edition in selected37. External source/target text is not in bundle.',
               'source_discovery_sha256': _hash(discovery_path),
               'input_pins': input_pins,
               'nd236_policy': 'Literal Điều12 preserved; user override applies only to internal-reference criticism, never blanket approval.'}
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.relationships-', dir=output.parent))
    try:
        for name, values in [('legal-effects.jsonl', effects), ('declared-document-relations.jsonl', declared),
                             ('discovery-mentions.jsonl', mentions), ('nodes.jsonl', nodes),
                             ('source-scan-coverage.jsonl', coverage), ('instrument-coverage.jsonl', per_doc)]:
            (staging / name).write_text(''.join(_json(row) + '\n' for row in values), encoding='utf-8')
        (staging / 'legacy-base-source-reviews.json').write_text(_json(discovery['historical_base_source_review']) + '\n', encoding='utf-8')
        (staging / 'summary.json').write_text(_json(summary) + '\n', encoding='utf-8')
        manifest = {'schema': 'unified37-relationships-manifest-v1', 'files': [
            {'path': p.name, 'sha256': _hash(p), 'size_bytes': p.stat().st_size}
            for p in sorted(staging.iterdir()) if p.is_file()], 'provider_calls': 0}
        (staging / 'manifest.json').write_text(_json(manifest) + '\n', encoding='utf-8')
        staging.rename(output)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, default=Path('data/laws/unified37/v1'))
    parser.add_argument('--discovery', type=Path, default=Path('reports/corpus-unification37-v1/relation-discovery.json'))
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    summary = build_relationships(args.bundle, args.discovery, args.output)
    print(json.dumps({k: v for k, v in summary.items() if k != 'input_pins'}, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
