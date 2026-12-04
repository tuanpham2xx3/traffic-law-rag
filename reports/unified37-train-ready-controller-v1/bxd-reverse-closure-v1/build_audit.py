from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
REL = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/bxd-wave-v1/relations.json'
GAP = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/marker-gap-audit-v1.json'
INDEX = ROOT / 'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/index.jsonl'
TABLE = ROOT / 'reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/audit.jsonl'
REPAIRS = ROOT / 'reports/unified37-train-ready-controller-v1/appendix-structure-repair-v1/remaining-nine-dispositions.json'

OFFICIAL_3942 = 'https://drvn.gov.vn/upload/2006538/20250812/3942_ba9ed.pdf'
TVPL_3942 = 'https://thuvienphapluat.vn/cong-van/Giao-thong-Van-tai/Cong-van-3942-CDBVN-TCGT-2025-nghiep-vu-cap-giay-phep-luu-hanh-xe-tai-Thong-tu-12-2025-TT-BXD-671250.aspx'

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def write_json(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    rel = read_json(REL)
    gap = read_json(GAP)
    edge_rows = [e for e in rel['edges'] if e.get('source_doc') in {'TT-17-2026-BXD', 'TT-19-2026-BXD'}]
    markers = []
    for e in edge_rows:
        markers.append({
            'marker_id': 'edge-target:' + e['edge_id'],
            'marker_kind': 'outgoing_edge_target_marker',
            'source_instrument': e['source_doc'],
            'source_provision': e.get('source_provision'),
            'target_instrument': e.get('target_doc'),
            'target_edition': e.get('target_edition'),
            'target_provision': (e.get('target_provisions') or [None])[0],
            'operation': e.get('operation'),
            'edge_id': e['edge_id'],
            'current_edge_verdict': e.get('verdict'),
            'closure_complete': e.get('closure_complete'),
            'disposition': 'QUARANTINE_REVERSE_CLOSURE_PENDING',
            'reason': 'Existing outgoing edge is a candidate/forward witness only; no complete bounded incoming/outgoing closure witness for this target is established by this checkpoint.'
        })
    title = {'marker_id':'TT-14-2025-BXD:0','anchor':'loai_1 document title'}
    if title:
        markers.append({'marker_id': title['marker_id'], 'marker_kind': 'unlinked_document_title_marker',
                        'source_instrument': 'TT-14-2025-BXD', 'target_instrument': 'TT-14-2025-BXD',
                        'marker_text': title.get('text') or title.get('anchor'),
                        'disposition': 'QUARANTINE_GUIDANCE_SOURCE_BINDING_PENDING',
                        'reason': 'Historical marker-gap audit states generic title marker does not establish a TT17 operation; exact guidance/source relation must be bound.'})
    # Officially surfaced guidance documents are tracked as separate source/target identity markers.
    markers.extend([
        {'marker_id': 'guidance-source:3942-CDBVN-TCGT-2025', 'marker_kind': 'official_guidance_document_identity',
         'source_instrument': 'CV-3942/CĐBVN-TCGT-2025', 'target_instrument': 'TT-12-2025-BXD',
         'target_provision': 'document-level guidance relation (scope not yet atomized)',
         'official_url': OFFICIAL_3942, 'crosscheck_url': TVPL_3942,
         'disposition': 'QUARANTINE_EXACT_PAYLOAD_AND_SCOPE_BINDING_PENDING',
         'reason': 'Official-hosted PDF is discoverable and identifies the TT12 guidance subject; no local hash-pinned payload or complete clause-level scope binding was created in this read-only checkpoint.'},
        {'marker_id': 'guidance-source:3017-CDBVN-TCGT-2025', 'marker_kind': 'official_guidance_document_identity',
         'source_instrument': 'CV-3017/CĐBVN-TCGT-2025', 'target_instrument': 'TT-12-2025-BXD',
         'target_provision': 'document-level guidance relation (scope not yet atomized)',
         'official_discovery_url': OFFICIAL_3942,
         'disposition': 'QUARANTINE_EXACT_PAYLOAD_UNRESOLVED',
         'reason': 'Official CV3942 PDF states CV3017/CĐBVN-TCGT dated 01/07/2025 implemented TT12/2025; its exact official payload and clause scope were not located/hash-pinned in this checkpoint.'}
    ])
    if len(markers) != 50:
        raise SystemExit(f'Expected 50 marker rows, built {len(markers)}')

    # Bounded local reverse search across the frozen unified37 Markdown corpus and registered discovery bodies.
    corpus = ROOT / 'data/laws/unified37/v1/sources/markdown'
    local_files = sorted(corpus.glob('*.md')) if corpus.exists() else []
    extra = [ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/vietnamese-bodies-v3'
             / d / 'body.html' for d in ('TT-17-2026-BXD','TT-19-2026-BXD','TT-14-2025-BXD','TT-12-2025-BXD')]
    local_files += [p for p in extra if p.exists()]
    search_terms = ['3942/CĐBVN-TCGT','3017/CĐBVN-TCGT','3942', '3017']
    hits = {term: [] for term in search_terms}
    for p in local_files:
        data = p.read_text(encoding='utf-8', errors='replace').casefold()
        for term in search_terms:
            if term.casefold() in data:
                hits[term].append(p.relative_to(ROOT).as_posix())
    # Run a bounded local reverse query for each atomic target: instrument identity plus target article number.
    marker_search = []
    for row in markers:
        target = row.get('target_instrument') or ''
        identity_terms = []
        if target == 'TT-14-2025-BXD': identity_terms = ['14/2025/TT-BXD', 'TT-14-2025-BXD']
        elif target == 'TT-12-2025-BXD': identity_terms = ['12/2025/TT-BXD', 'TT-12-2025-BXD']
        target_provision = row.get('target_provision') or ''
        import re
        article = re.search(r'(?:Äiá»u|Điều)\s*(\d+)', target_provision, re.IGNORECASE)
        clause = re.search(r'(?:khoáº£n|khoản)\s*(\d+)', target_provision, re.IGNORECASE)
        article_num = article.group(1) if article else None
        clause_num = clause.group(1) if clause else None
        matched = []
        for p in local_files:
            data = p.read_text(encoding='utf-8', errors='replace').casefold()
            identity_hit = any(t.casefold() in data for t in identity_terms)
            # Keep provision probes conservative: require target identity and the exact Arabic locator in one file.
            loc_hit = bool(article_num and re.search(rf'(?:điều|điá»\x81u)\s*{article_num}(?!\d)', data))
            if identity_hit and (loc_hit or not article_num):
                matched.append(p.relative_to(ROOT).as_posix())
        row['bounded_reverse_search'] = {
            'scope':'41 local Markdown files plus existing registered HTML snapshots (see search-provenance.json)',
            'identity_terms':identity_terms,
            'target_article_number_probe':article_num,
            'target_clause_number_probe':clause_num,
            'hit_files':matched,
            'interpretation':'Bounded candidate search only; a hit does not prove relation type, and no hit does not prove global absence.'
        }
        marker_search.append({'marker_id':row['marker_id'],'query_terms':identity_terms,
                              'target_article_number_probe':article_num,'hit_files':matched})

    inputs = [REL, GAP, INDEX, TABLE, REPAIRS]
    input_manifest = {p.relative_to(ROOT).as_posix(): sha(p) for p in inputs}
    input_manifest[str((ROOT/'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/manifest.json').relative_to(ROOT)).replace('\\','/')] = sha(ROOT/'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/manifest.json')
    input_manifest[str((ROOT/'reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/manifest.json').relative_to(ROOT)).replace('\\','/')] = sha(ROOT/'reports/unified37-train-ready-controller-v1/table-fidelity-audit-v1/manifest.json')
    input_manifest[str((ROOT/'reports/unified37-train-ready-controller-v1/appendix-structure-repair-v1/manifest.json').relative_to(ROOT)).replace('\\','/')] = sha(ROOT/'reports/unified37-train-ready-controller-v1/appendix-structure-repair-v1/manifest.json')
    write_json(OUT/'input-manifest.json', {'schema':'bxd-reverse-closure-input-manifest-v1','inputs':input_manifest})
    with (OUT/'marker-dispositions.jsonl').open('w',encoding='utf-8',newline='\n') as f:
        for row in markers:
            f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
    write_json(OUT/'search-provenance.json', {
        'schema':'bxd-reverse-search-provenance-v1','reviewer':'Codex /root/bxd_reverse_closure',
        'provider_calls':0,'performed_utc_date':'2026-11-02',
        'bounded_local_search':{'scope':'all *.md under data/laws/unified37/v1/sources/markdown plus the four registered TT17/TT19/TT14/TT12 Vietnamese-body HTML snapshots',
                                'file_count':len(local_files),'terms':search_terms,'hit_files_by_term':hits,
                                'per_marker_search':marker_search,
                                'interpretation':'No hit is bounded to this enumerated local corpus and does not prove global absence.'},
        'web_searches':[
            {'query':'"3942/CĐBVN-TCGT" "3017/CĐBVN"','result':'Official-hosted CV3942 PDF surfaced at drvn.gov.vn and text states CV3017 dated 01/07/2025 implemented TT12/2025.','url':OFFICIAL_3942},
            {'query':'"3017/CĐBVN-TCGT" "12/2025/TT-BXD"','result':'No direct indexed result surfaced in bounded search; absence is not inferred.','scope':'web search index, query-specific'},
            {'query':'site:drvn.gov.vn "3017/CĐBVN" "Thông tư 12/2025"','result':'No additional direct result surfaced in bounded search; absence is not inferred.','scope':'domain-restricted web search index, query-specific'},
            {'query':'"3942/CĐBVN-TCGT"','result':'TVPL cross-check page identifies CV3942 as guidance on TT12/2025; discovery only, not official evidence.','url':TVPL_3942}
        ],
        'official_evidence':{'cv3942_official_host':'drvn.gov.vn','pdf_url':OFFICIAL_3942,
                             'web_indexed_excerpt':'CV3942 states CV3017/CĐBVN-TCGT dated 01/07/2025 was issued to implement TT12/2025/TT-BXD.',
                             'local_pdf_captured':False,'local_pdf_sha256':None,
                             'limitations':['CV3942 payload not downloaded/hash-pinned here.','CV3017 exact payload not located or bound.','No full legal relation closure inferred from a single guidance recital.']}
    })
    dispositions = {}
    for r in markers:
        dispositions[r['disposition']] = dispositions.get(r['disposition'],0)+1
    hit_counts = [len(r['bounded_reverse_search']['hit_files']) for r in markers if r.get('bounded_reverse_search')]
    write_json(OUT/'summary.json',{
        'schema':'bxd-reverse-closure-v1','reviewer':'Codex /root/bxd_reverse_closure','provider_calls':0,
        'input_hashes':input_manifest,'marker_count':len(markers),'edge_target_markers':len(edge_rows),
        'additional_identity_markers':len(markers)-len(edge_rows),'dispositions':dispositions,
        'local_search_file_count':len(local_files),'local_search_hit_file_counts':{k:len(v) for k,v in hits.items()},
        'per_marker_local_probe':{'markers_with_any_hits':sum(n>0 for n in hit_counts),'markers_no_hit':sum(n==0 for n in hit_counts),
                                  'hit_file_count_min':min(hit_counts) if hit_counts else 0,'hit_file_count_max':max(hit_counts) if hit_counts else 0},
        'official_cv3942_identity_discovered':True,'cv3942_payload_hash_pinned':False,'cv3017_payload_resolved':False,
        'reverse_closure_complete':False,'table_fidelity_certified':0,'train_admitted':0,
        'gate':'QUARANTINED_BOUNDED_SEARCH_ONLY',
        'limitations':['Search results/no-hits are query- and corpus-bounded only.','All 50 markers retain quarantine pending exact source/reverse witnesses.','Existing appendix/table artifacts have locator/scope value only; table payload fidelity remains uncertified.']
    })
    report = '''# BXD reverse-closure checkpoint (bounded)

Gate: `QUARANTINED_BOUNDED_SEARCH_ONLY`. This derivative covers 47 target-provision rows from the TT-17/TT-19 relation wave plus three identity/reference markers (TT-14 title marker, CV3942, CV3017), for 50 total. It does not treat this denominator as the whole legal relation graph.

## Results

- 50/50 marker/reference rows have an explicit disposition; all remain quarantined.
- The 47 existing TT17/TT19 forward edges remain candidate evidence only for reverse closure.
- CV3942 is discoverable as an official-hosted PDF on the Cục Đường bộ Việt Nam domain. Its indexed text says CV3017/CĐBVN-TCGT dated 01/07/2025 was issued to implement TT12/2025/TT-BXD. The PDF was not downloaded or hash-pinned in this checkpoint, so clause-level scope is unresolved.
- CV3017 exact payload was not located/hash-pinned. The bounded web queries produced no additional direct indexed result; this is not evidence of global absence.
- Local bounded search covered 41 Markdown/registered HTML files. CV3942 and CV3017 strings had zero hits in that local scope. Each of the 50 marker rows also stores instrument/provision probe terms and hit file paths.
- Appendix payload index remains locator/text-index only; table fidelity certified = 0. Existing table audit and repair dispositions do not close the relation reverse queue.
- Provider calls = 0; source corpus unchanged; split/question/TRAIN work not performed; train_admitted = 0.

## Sources

- Official-hosted CV3942 PDF: https://drvn.gov.vn/upload/2006538/20250812/3942_ba9ed.pdf
- TVPL discovery/cross-check page for CV3942: https://thuvienphapluat.vn/cong-van/Giao-thong-Van-tai/Cong-van-3942-CDBVN-TCGT-2025-nghiep-vu-cap-giay-phep-luu-hanh-xe-tai-Thong-tu-12-2025-TT-BXD-671250.aspx

## Artifacts and verification

- `marker-dispositions.jsonl`: 50 marker/reference dispositions and bounded local search provenance.
- `search-provenance.json`: bounded corpus, search terms, official discovery, and limitations.
- `input-manifest.json`: hashes of relation wave, marker-gap registry, appendix index, table audit, repair dispositions, and their manifests.
- `py -3 reports/unified37-train-ready-controller-v1/bxd-reverse-closure-v1/verify_audit.py` verifies pinned inputs and quarantined row count.

Exact payload unresolved means quarantine; no no-hit is promoted to a global absence claim.
'''
    (OUT/'report.md').write_text(report,encoding='utf-8')
    output_files=['build_audit.py','verify_audit.py','input-manifest.json','marker-dispositions.jsonl','search-provenance.json','summary.json','report.md']
    manifest={'schema':'bxd-reverse-closure-manifest-v1','files':{name:sha(OUT/name) for name in output_files}}
    write_json(OUT/'manifest.json',manifest)

if __name__ == '__main__':
    main()
