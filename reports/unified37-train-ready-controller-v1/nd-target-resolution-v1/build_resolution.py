"""Bounded original-source resolution; build create-only, verify read-only."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from tools.data.unified37_relation_bindings import bind_quote

PARENT = HERE.parent / 'nd-target-audit-v1'
REGISTRY = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/integrated-v10/audit/normalized-registry.json'
BUNDLE = ROOT / 'data/laws/unified37/v1'

def sha(data): return hashlib.sha256(data).hexdigest()
def read(path): return json.loads(path.read_text(encoding='utf-8-sig'))
def enc(value): return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
def rows(path): return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
def jlines(value): return ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in value).encode('utf-8')

def build():
    pins = {}
    def pin(path):
        pins[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    for path in (REGISTRY, BUNDLE/'sources.jsonl', PARENT/'manifest.json', PARENT/'missing-targets.jsonl',
                 PARENT/'nd144-scoped-evidence.json', HERE/'search-ledger.json'):
        pin(path)
    manifest = read(PARENT/'manifest.json')
    for name, expected in manifest['outputs'].items():
        assert sha((PARENT/name).read_bytes()) == expected, name
    source_rows = rows(BUNDLE/'sources.jsonl')
    selected = [r for r in source_rows if r['instrument_id'] in ('ND-158-2024','ND-67-2023')]
    for source in selected:
        path = BUNDLE/source['markdown_path']
        assert sha(path.read_bytes()) == source['markdown_sha256']
        pin(path)
        source['text'] = path.read_text(encoding='utf-8')
        for pdf in source['pdf_bindings']:
            path = BUNDLE/pdf['path']
            assert sha(path.read_bytes()) == pdf['sha256']
            pin(path)
    edges = {e['edge_id']:e for e in read(REGISTRY)['edges']}
    pending = rows(PARENT/'missing-targets.jsonl')
    assert len(pending) == 168
    results, nonarticle = [], []
    for old in pending:
        edge = edges[old['edge_id']]
        assert edge['target_canonical_verified'] is False
        result = dict(old)
        result.update(reviewer='Codex /root/closure_nd_audit', inherited_canonical_flag=False,
                      new_canonical_promotion=False, split_issued=False, train_admitted=False)
        if old['missing_target_reason'] == 'web_scope_not_exactly_bound_to_original_pinned_ocr':
            v = edge.get('target_verification') or {}
            quote = v.get('original_binding_context_quote') or v.get('target_quote')
            binding = bind_quote(quote, edge['target_doc'], selected)
            # A literal match elsewhere in the source cannot independently fix
            # an article/clause/point identity; record context evidence only.
            result['context_binding'] = binding
            if binding['verified_unique_current_markdown_quote']:
                result['resolution_status'] = 'SCOPED_ORIGINAL_CONTEXT_QUOTE_LOCATED'
                result['remaining_gate'] = 'Exact canonical clause/point/edition and selected PDF fidelity still require verification; context quote alone is insufficient'
            else:
                result['resolution_status'] = 'QUARANTINED_HISTORICAL_WEB_CONTEXT_NOT_EXACT_IN_CURRENT_ORIGINAL'
                result['remaining_gate'] = 'Compare source-bound original PDF and exact local target scope; do not alter source or assume edition conflict from text mismatch'
        elif old['missing_target_reason'] == 'target_document_snapshot_missing':
            evidence = next((b for b in read(PARENT/'nd144-scoped-evidence.json') if b['edge_id']==old['edge_id']),None)
            assert evidence is not None
            result['scoped_official_payload_evidence'] = evidence
            result['resolution_status'] = 'SCOPED_OFFICIAL_ORIGINAL_PAYLOAD_LOCATED'
            result['remaining_gate'] = evidence['remaining_gate']
        else:
            target = ' | '.join(old['target_provisions'])
            kind = 'form' if re.search(r'Mẫu',target,re.I) else 'appendix' if re.search(r'Phụ lục',target,re.I) else 'title' if re.search(r'title|tiêu đề|tên',target,re.I) else 'chapter' if re.search(r'Chương',target,re.I) else 'section' if re.search(r'Mục',target,re.I) else 'non_article_other'
            result['target_artifact_kind'] = kind
            result['target_artifact_key'] = edge['target_doc']+'|'+target
            result['resolution_status'] = 'QUARANTINED_EXACT_NONARTICLE_SCOPE_PAYLOAD_UNBOUND'
            result['remaining_gate'] = 'Bind complete original target title/appendix/form payload, exact part/page/hash and operation scope; document/heading match alone insufficient'
            nonarticle.append(result)
        results.append(result)
    assert len(nonarticle) == 95
    inventory = []
    for key in sorted({r['target_artifact_key'] for r in nonarticle}):
        group = [r for r in nonarticle if r['target_artifact_key']==key]
        inventory.append({'artifact_key':key,'artifact_kind':group[0]['target_artifact_kind'],
                          'edge_ids':[r['edge_id'] for r in group], 'operations':dict(Counter(r['operation'] for r in group)),
                          'status':'QUARANTINED_EXACT_SCOPE_PAYLOAD_UNBOUND'})
    summary = {'schema':'nd-target-resolution-v1','as_of':'2026-11-02','reviewer':'Codex /root/closure_nd_audit','provider_calls':0,
               'pending_rows_accounted':len(results),'prior_canonical_false_preserved':len(results),
               'scope_mismatch_rows':71,'historical_missing_snapshot_rows':2,'nonarticle_rows':95,
               'resolution_status_counts':dict(Counter(r['resolution_status'] for r in results)),
               'nonarticle_artifact_keys':len(inventory),'artifact_kind_counts':dict(Counter(r['target_artifact_kind'] for r in nonarticle)),
               'new_canonical_promotions':0,'new_split_issued':False,'train_admitted':0,
               'incoming_queries':len(read(HERE/'search-ledger.json')['queries']),
               'reverse_search_complete':False,'gate':'BLOCKED_EXACT_SCOPE_EDITION_PDF_AND_REVERSE_CLOSURE',
               'limitations':['Scoped context match does not recertify canonical target, operation, edition or protected split',
                              'All95 non-article targets remain quarantined without exact complete payload evidence',
                              'Inbound search no-results is query-specific; indexed listings do not prove legal absence',
                              'No current-law/Gold/test/TRAIN certification; old sources and artifacts unchanged']}
    report = ('# C4 pending-target resolution\n\n'+
              f"All168 pending rows accounted. Status counts: `{summary['resolution_status_counts']}`.\n\n"+
              f"95 non-article rows inventory into {len(inventory)} exact artifact keys, all quarantined pending payload. " +
              'Two formerly missing NĐ144 targets now have scoped official original-PDF payload/page/hash evidence. '+
              'Inherited canonical flags remain false; no promotion is inferred.\n\n'+
              'search-ledger.json records six actual inbound searches with exact returned URL lists, two query-specific no-results, and explicit incomplete reverse closure. Outgoing sources are pinned historical official observations.\n\n'+
              f"Gate: `{summary['gate']}`. Provider calls0; new split0; TRAIN0.\n")
    return {'input-manifest.json':enc({'inputs':pins}), 'resolutions.jsonl':jlines(results),
            'nonarticle-artifact-inventory.json':enc(inventory),'summary.json':enc(summary),'report.md':report.encode('utf-8')}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('action',choices=('build','verify')); args=ap.parse_args()
    data=build(); manifest={'schema':'nd-target-resolution-manifest-v1','outputs':{n:sha(b) for n,b in data.items()},
                           'builder_sha256':sha(Path(__file__).read_bytes()),'search_ledger_sha256':sha((HERE/'search-ledger.json').read_bytes())}
    if args.action=='build':
        data['manifest.json']=enc(manifest)
        for name,content in data.items():
            p=HERE/name
            if p.exists() and p.read_bytes()!=content: raise ValueError('REFUSE_OVERWRITE_CREATE_REVISION '+name)
        for name,content in data.items(): (HERE/name).write_bytes(content)
    assert read(HERE/'manifest.json')==manifest
    for name,content in data.items(): assert (HERE/name).read_bytes()==content,name
    print('PASS:168 pending targets accounted;inherited flags unchanged;95 nonarticle quarantine;6 inbound queries;canonical/TRAIN0')

if __name__=='__main__': main()
