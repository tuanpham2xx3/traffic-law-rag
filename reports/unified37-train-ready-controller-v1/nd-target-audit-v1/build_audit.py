"""Create-only C4 evidence derivative; verify mode is read-only."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HARNESS = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1'
REGISTRY = HARNESS / 'integrated-v10/audit/normalized-registry.json'
WAVE = HARNESS / 'nd-wave-v3/edges.json'
TARGETS = HARNESS / 'target-verification-v4/targets.json'
EXTERNAL = ROOT / 'reports/unified37-33-relation-closure-audit-v2/external-source-evidence.json'
SEARCH = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/nd/search-ledger.json'


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def encode(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def canonical_hash(value) -> str:
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8'))


def extract_scope(pdf: Path, article: int) -> dict:
    reader = PdfReader(str(pdf))
    raw_pages = [page.extract_text() or '' for page in reader.pages]
    # Remove only a complete Gazette running-header line. Preserve legal text,
    # numbers, punctuation and PDF extraction spacing verbatim.
    pages = [re.sub(r'(?m)^[ \t]*(?:\d+[ \t]+)?CÔNG BÁO/[^\n]*(?:\n|$)', '', text) for text in raw_pages]
    combined = '\n'.join(pages)
    starts = []
    cursor = 0
    for page, text in enumerate(pages, 1):
        starts.append((cursor, page))
        cursor += len(text) + 1
    matches = list(re.finditer(r'(?m)^\s*Điều\s+' + str(article) + r'\.', combined))
    assert len(matches) == 1, ('article boundary ambiguous', article, len(matches))
    start = matches[0].start()
    next_heading = re.search(r'(?m)^\s*Điều\s+' + str(article + 1) + r'\.', combined[start + 1:])
    assert next_heading, ('next article absent', article)
    end = start + 1 + next_heading.start()
    # The next structural section heading belongs to the next article group,
    # not to the preceding article payload (Article31 ends before Mục2).
    next_section = re.search(r'(?m)^[ \t]*(?:Mục|Chương)\s+\d+[ \t]*$', combined[start + 1:end])
    if next_section:
        end = start + 1 + next_section.start()
    text = combined[start:end]
    selected_pages = [p for i, (offset, p) in enumerate(starts)
                      if combined[max(start, offset):min(end, starts[i + 1][0] if i + 1 < len(starts) else len(combined))].strip()]
    return {'article': article, 'raw_pdf_extract': text, 'quote_sha256': sha(text.encode('utf-8')),
            'physical_pages': selected_pages, 'coordinate_system': 'part-local physical PDF page',
            'normalization': 'Complete Gazette running-header lines removed; all legal text and PDF line wrapping retained',
            'raw_page_extract_sha256': {str(p): sha(raw_pages[p - 1].encode('utf-8')) for p in selected_pages}}


def outputs() -> dict[str, bytes]:
    pins = {}
    for path in (REGISTRY, WAVE, TARGETS, EXTERNAL, SEARCH, HARNESS / 'nd-wave-v3/inputs.json',
                 HARNESS / 'final-acceptance-v13/queue-dispositions.json'):
        pins[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    registry = read(REGISTRY)
    edges = [edge for edge in registry['edges'] if edge['source_doc'] in ('ND-218-2026', 'ND-220-2026')]
    assert len(edges) == 339 and len({e['edge_id'] for e in edges}) == 339
    old_ids = {e['edge_id'] for e in read(WAVE)}
    assert old_ids == {e['edge_id'] for e in edges}
    rows = []
    for edge in edges:
        assert type(edge['target_canonical_verified']) is bool
        verification = edge.get('target_verification') or {}
        reason = None if edge['target_canonical_verified'] else verification.get('reason') or edge.get('block_reason') or 'NO_CURRENT_TARGET_VERIFICATION_REASON'
        rows.append({
            'edge_id': edge['edge_id'], 'source_doc': edge['source_doc'],
            'source_provision': edge['source_provision'], 'target_doc': edge['target_doc'],
            'target_provisions': edge['target_provisions'], 'operation': edge['operation'],
            'scope_kind': edge['scope_kind'], 'target_edition': edge.get('target_edition'),
            'target_canonical_verified': edge['target_canonical_verified'],
            'target_verification_status': verification.get('status'), 'missing_target_reason': reason,
            'parent_edge_canonical_json_sha256': canonical_hash(edge),
            'parent_target_verification_sha256': canonical_hash(verification),
            'closure_complete': False, 'admitted': False,
        })
    assert sum(not r['target_canonical_verified'] for r in rows) == 168
    doc = next(d for d in read(EXTERNAL)['documents'] if d['instrument_id'] == 'ND-144-2025')
    pdf_info = next(f for f in doc['files'] if f['path'].endswith('part1.pdf'))
    pdf = ROOT / pdf_info['path']
    assert sha(pdf.read_bytes()) == pdf_info['sha256']
    pins[pdf_info['path']] = pdf_info['sha256']
    article31 = extract_scope(pdf, 31)
    article46 = extract_scope(pdf, 46)
    assert article31['physical_pages'] == [27, 28, 29]
    text46 = article46['raw_pdf_extract']
    clause1 = re.search(r'(?ms)^\s*1\.\s+(.*?)(?=^\s*2\.\s+)', text46)
    assert clause1, 'Article46 clause1 not uniquely bounded'
    point_c = re.search(r'(?ms)^\s*c\)\s+(.*?)(?=^\s*[dđ]\)\s+|\Z)', clause1.group())
    assert point_c, 'Article46 point c absent'
    point_c_text = point_c.group()
    assert '01 tháng 01' in point_c_text and '31 tháng 12' in point_c_text
    source_edges = {e['target_provisions'][0]: e for e in edges if e['target_doc'] == 'ND-144-2025'}
    bindings = []
    for target, scope in (
        ('Điều 31', article31),
        ('điểm c khoản 1 Điều 46', {
            'article': 46, 'clause': 1, 'point': 'c', 'raw_pdf_extract': point_c_text,
            'quote_sha256': sha(point_c_text.encode('utf-8')), 'physical_pages': [38],
            'coordinate_system': 'part-local physical PDF page',
            'parent_heading_and_clause_leadin': 'Điều 46. Trách nhiệm của các bộ, cơ quan ngang bộ và chính quyền địa phương; 1. Bộ Xây dựng',
            'normalization': 'none; PDF extraction line wrapping retained',
        }),
    ):
        edge = source_edges[target]
        ev = edge['evidence']
        snapshot = Path(ev['snapshot_path'])
        source_text_path = Path(ev['text_path'])
        assert sha(snapshot.read_bytes()) == ev['snapshot_sha256']
        source_text = source_text_path.read_text(encoding='utf-8')
        assert sha(source_text.encode('utf-8')) == ev['text_sha256']
        assert sha(edge['operative_quote'].encode('utf-8')) == edge['operative_quote_sha256']
        assert edge['operative_quote'] in source_text
        pins[snapshot.relative_to(ROOT).as_posix()] = sha(snapshot.read_bytes())
        pins[source_text_path.relative_to(ROOT).as_posix()] = sha(source_text_path.read_bytes())
        bindings.append({
            'edge_id': edge['edge_id'], 'target_doc': 'ND-144-2025', 'target_provision': target,
            'official_record': doc['official_record'], 'official_pdf_path': pdf_info['path'],
            'official_pdf_sha256': pdf_info['sha256'], 'source_operative_quote': edge['operative_quote'],
            'source_operative_quote_sha256': edge['operative_quote_sha256'],
            'source_docx_sha256': ev['snapshot_sha256'], 'source_text_quote_exact': True,
            'scope_evidence': scope, 'status': 'SCOPED_OFFICIAL_ORIGINAL_PAYLOAD_LOCATED',
            'target_canonical_verified': False, 'pdf_visual_fidelity_certified': False,
            'edition_chain_complete': False, 'incoming_reverse_closure_complete': False,
            'protected_split_checked': False, 'admitted': False,
            'remaining_gate': 'Verify exact target edition chain, visual page fidelity, source-group/protected split; no promotion from locator or extraction alone',
        })
    reason_counts = Counter(r['missing_target_reason'] for r in rows if not r['target_canonical_verified'])
    by_doc = {}
    for name in ('ND-218-2026', 'ND-220-2026'):
        subset = [r for r in rows if r['source_doc'] == name]
        by_doc[name] = {'edges': len(subset), 'latest_canonical_true': sum(r['target_canonical_verified'] for r in subset),
                        'latest_canonical_false': sum(not r['target_canonical_verified'] for r in subset),
                        'missing_reason_counts': dict(Counter(r['missing_target_reason'] for r in subset if not r['target_canonical_verified']))}
    summary = {
        'schema': 'unified37-nd-target-audit-v1', 'as_of': '2026-11-02', 'reviewer': 'Codex /root/closure_nd_audit',
        'provider_calls': 0, 'edges': 339, 'latest_canonical_true_preserved': 171,
        'latest_canonical_false_preserved': 168, 'missing_reason_counts': dict(reason_counts), 'by_document': by_doc,
        'nd144_scoped_payload_bindings': len(bindings), 'new_canonical_promotions': 0,
        'new_split_issued': False, 'train_admitted': 0,
        'gate': 'BLOCKED_TARGET_EDITION_REVERSE_CLOSURE_AND_PROTECTED_SPLIT',
        'search_ledger_disposition': 'Historical identity/discovery queries; complete incoming queue/ranked-result evidence absent',
        'limitations': ['171 inherited canonical flags are preserved, not independently recertified by this derivative',
                        'Two new original-PDF extracts locate full target payload but do not certify as-amended edition chain or visual fidelity',
                        'ND144 AppendixIV Form15 remains unresolved; original source text has extraction spacing artifacts retained unchanged',
                        'C4 obligations8/9/10/11 remain blocked; no Gold/question data opened'],
    }
    report = f'''# C4 target evidence audit

339 edges accounted for exactly once. Latest integrated-v10 flags preserved: **171 canonical true /168 false**.
This derivative does not recertify inherited true flags or promote any target.

Two NĐ144 original official payloads are located with source directive, PDF bytes/hash and physical page:
- Article31: PDF part1 pp.27–29.
- Article46(1)(c): PDF part1 p.38, retaining Article46/Ministry of Construction lead-in.

The source NĐ218 Article39(2) repeal quote is exact in the pinned official DOCX text. These are scoped original-payload bindings only. Exact target edition chain, visual fidelity, reverse closure and protected split are still unverified.

Missing-target reason counts: `{dict(reason_counts)}`. See `edge-inventory.jsonl` for all339 latest metadata rows and `missing-targets.jsonl` for168 pending rows.

Gate: `{summary['gate']}`. Provider calls0; source/old artifacts unchanged; new canonical promotions0; split0; TRAIN0.
'''
    return {
        'input-manifest.json': encode({'inputs': pins}),
        'edge-inventory.jsonl': ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows).encode('utf-8'),
        'missing-targets.jsonl': ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows if not r['target_canonical_verified']).encode('utf-8'),
        'nd144-scoped-evidence.json': encode(bindings), 'summary.json': encode(summary),
        'report.md': report.encode('utf-8'),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('build', 'verify'))
    args = parser.parse_args()
    data = outputs()
    manifest = {'schema': 'unified37-nd-target-manifest-v1', 'outputs': {n: sha(b) for n, b in data.items()},
                'builder_sha256': sha(Path(__file__).read_bytes())}
    if args.action == 'build':
        data['manifest.json'] = encode(manifest)
        for name, raw in data.items():
            path = HERE / name
            if path.exists() and path.read_bytes() != raw:
                raise ValueError(f'REFUSE_OVERWRITE_NEW_REVISION_REQUIRED {name}')
        for name, raw in data.items():
            (HERE / name).write_bytes(raw)
    saved = read(HERE / 'manifest.json')
    assert saved == manifest
    for name, raw in data.items():
        assert (HERE / name).read_bytes() == raw, name
    print('PASS:339 current edges/171 true/168 missing preserved;2 ND144 scoped original payloads;canonical promotions0;TRAIN0')


if __name__ == '__main__':
    main()
