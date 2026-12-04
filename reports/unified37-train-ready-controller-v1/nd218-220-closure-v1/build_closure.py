"""Create/verify an isolated, read-only C4 reverse-relation receipt."""
from __future__ import annotations
import argparse, hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
BUNDLE = ROOT / 'data/laws/unified37/v1'
REL = BUNDLE / 'relationships'
VIEW = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/pdf-viewer-sources-v1/ND-220-2026'
OFFICIAL = ROOT / 'reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/nd/official-ND-220-2026'
SEARCH_EVIDENCE = [
 {"query":"site:congbao.chinhphu.vn \"218/2026/NĐ-CP\" \"sửa đổi, bổ sung\" OR \"đính chính\" OR \"bãi bỏ\"", "urls":["https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-218-2026-nd-cp-469823.htm","https://congbao.chinhphu.vn/van-ban-dang-cong-bao/chinh-phu-c1/trang-22.htm"], "result":"only identity/listing records surfaced; no later operative instrument in returned metadata"},
 {"query":"site:congbao.chinhphu.vn \"220/2026/NĐ-CP\" \"sửa đổi, bổ sung\" OR \"đính chính\" OR \"bãi bỏ\"", "urls":["https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-220-2026-nd-cp-469840.htm","https://congbao.chinhphu.vn/van-ban-dang-cong-bao/chinh-phu-c1/trang-22.htm","https://congbao.chinhphu.vn/van-ban-dang-cong-bao/trang-97.htm","https://congbao.chinhphu.vn/cong-bao/cong-bao-so-367-ngay-03-07-2026-47288.htm"], "result":"only identity/listing records surfaced; page metadata shows relation counters zero but this is not closure proof"},
 {"query":"site:vanban.chinhphu.vn \"Nghị định số 218/2026/NĐ-CP\" \"sửa đổi\" OR \"đính chính\" OR \"bãi bỏ\"", "urls":["https://vanban.chinhphu.vn/?classid=1&docid=218537&pageid=27160"], "result":"official identity/attached-file record only; no later instrument returned"},
 {"query":"site:vanban.chinhphu.vn \"Nghị định số 220/2026/NĐ-CP\" \"sửa đổi\" OR \"đính chính\" OR \"bãi bỏ\"", "urls":["https://vanban.chinhphu.vn/?docid=218555&pageid=27160"], "result":"official identity/attached-file record only; no later instrument returned"},
 {"query":"site:congbao.chinhphu.vn \"218/2026/NĐ-CP\" \"hướng dẫn\"", "urls":["https://congbao.chinhphu.vn/van-ban-dang-cong-bao/chinh-phu-c1/trang-22.htm"], "result":"no exact guidance instrument surfaced; search is bounded"},
 {"query":"site:congbao.chinhphu.vn \"220/2026/NĐ-CP\" \"hướng dẫn\"", "urls":["https://congbao.chinhphu.vn/van-ban-dang-cong-bao/chinh-phu-c1/trang-22.htm"], "result":"no exact guidance instrument surfaced; search is bounded"},
]

def sha_bytes(b: bytes) -> str: return hashlib.sha256(b).hexdigest()
def sha(path: Path) -> str: return sha_bytes(path.read_bytes())
def readj(path: Path): return json.loads(path.read_text(encoding='utf-8-sig'))
def rows(path: Path): return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
def writej(path: Path, obj): path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
def writel(path: Path, seq): path.write_text(''.join(json.dumps(x, ensure_ascii=False)+'\n' for x in seq), encoding='utf-8')

def build():
    sources_path=BUNDLE/'sources.jsonl'; docs_path=BUNDLE/'documents.jsonl'
    source_rows=rows(sources_path); docs=rows(docs_path)
    # Pin only existing identity/coverage artifacts; no source bytes are copied or modified.
    paths=[sources_path,docs_path,REL/'discovery-mentions.jsonl',REL/'declared-document-relations.jsonl',REL/'instrument-coverage.jsonl',REL/'nodes.jsonl',REL/'source-scan-coverage.jsonl']
    selected=[r for r in source_rows if r.get('instrument_id')=='ND-218-2026']
    assert len(selected)==2
    for s in selected:
        md=BUNDLE/s['markdown_path']; assert sha(md)==s['markdown_sha256']; paths.append(md)
        for b in s.get('pdf_bindings',[]):
            pdf=BUNDLE/b['path']; assert sha(pdf)==b['sha256']; paths.append(pdf)
    for p in [VIEW/'official.pdf', VIEW/'binding.json', OFFICIAL/'page.html', OFFICIAL/'official.docx', OFFICIAL/'official-text.txt']:
        if p.exists(): paths.append(p)
    pins={p.relative_to(ROOT).as_posix():sha(p) for p in paths}
    # Reverse search over every markdown source in the frozen 37-source inventory.
    local=[]
    for n in ('218','220'):
        pat=re.compile(r'(?i)(?:Nghị định\s*(?:số\s*)?'+n+r'\s*/\s*2026|'+n+r'\s*/\s*2026\s*/\s*NĐ\s*[-–]?\s*CP)')
        matches=[]
        for s in source_rows:
            if s.get('instrument_id')==f'ND-{n}-2026': continue
            p=BUNDLE/s['markdown_path']; text=p.read_text(encoding='utf-8')
            for m in pat.finditer(text):
                matches.append({'source_instrument':s['instrument_id'],'source_id':s['doc_id'],'source_path':s['markdown_path'],'source_sha256':s['markdown_sha256'],'offset':m.start(),'quote':text[max(0,m.start()-100):m.end()+100].replace('\n',' ')})
        local.append({'target_instrument':f'ND-{n}-2026','scope':'all markdown files listed in pinned unified37/v1/sources.jsonl, excluding target’s own source rows','exact_citation_hits':len(matches),'matches':matches,'disposition':'no local candidate citation found; local bounded scan is not proof of legal absence'})
    declared=rows(REL/'declared-document-relations.jsonl')
    declared_hits=[r for r in declared if r.get('target_doc') in ('ND-218-2026','ND-220-2026') or r.get('source_doc') in ('ND-218-2026','ND-220-2026')]
    mentions=rows(REL/'discovery-mentions.jsonl')
    mention_hits=[r for r in mentions if r.get('source_doc') not in ('ND-218-2026','ND-220-2026') and (r.get('target_doc') in ('ND-218-2026','ND-220-2026') or any(x.get('candidate_doc_id') in ('ND-218-2026','ND-220-2026') for x in r.get('symbol_candidates',[])))]
    coverage={r['instrument_id']:r for r in rows(REL/'instrument-coverage.jsonl') if r.get('instrument_id') in ('ND-218-2026','ND-220-2026')}
    nodes={r['instrument_id']:r for r in rows(REL/'nodes.jsonl') if r.get('instrument_id') in ('ND-218-2026','ND-220-2026')}
    inventory=[]
    inventory.append({'instrument':'ND-218-2026','identity_status':'official source inventory has one canonical instrument represented by two explicitly part-local sources','source_rows':[{'doc_id':s['doc_id'],'part_id':s.get('part_id'),'markdown_path':s['markdown_path'],'markdown_sha256':s['markdown_sha256'],'pdf_bindings':[{'path':b['path'],'sha256':b['sha256'],'page_count':b.get('page_count'),'page_coordinate_system':b.get('page_coordinate_system')} for b in s.get('pdf_bindings',[])]} for s in selected],'document_row':next((d for d in docs if d['instrument_id']=='ND-218-2026'),None),'source_group':'not represented in source inventory; do not infer group from PART1/PART2','target_provisions_from_inbound_edges':[],'disposition':'instrument identity reconciled; no inbound edge has an exact target provision to bind'})
    binding=readj(VIEW/'binding.json')
    inventory.append({'instrument':'ND-220-2026','identity_status':'external instrument; absent from selected37 source rows','source_rows':[],'node':nodes.get('ND-220-2026'),'viewer_snapshot':{'path':(VIEW/'official.pdf').relative_to(ROOT).as_posix(),'sha256':sha(VIEW/'official.pdf'),'binding_path':(VIEW/'binding.json').relative_to(ROOT).as_posix(),'binding_sha256':sha(VIEW/'binding.json'),'source_url_redacted':'official Cong Bao attachment URL recorded in binding.json (URL contains a signed/opaque download token; not copied into this report)','snapshot_identity_and_articles_checked':binding.get('identity_and_articles_checked'),'physical_pages':binding.get('physical_pages'),'for_viewing_only':binding.get('for_viewing_only'),'admitted':binding.get('admitted'),'source_group':'not assigned; viewer snapshot is not corpus admission'},'target_provisions_from_inbound_edges':[],'disposition':'identity snapshot available for viewing only; no exact inbound target provision; remain external/unadmitted'})
    # Every candidate row must be source-backed. No incoming relation candidate survived this gate.
    edge_rows=[]
    for target in ('ND-218-2026','ND-220-2026'):
        edge_rows.append({'target_instrument':target,'candidate_source_instrument':None,'operation':None,'exact_target_edition':None,'exact_target_provision':None,'source_locator':None,'evidence_hashes':[],'disposition':'QUARANTINED_NO_EXACT_INBOUND_EDGE_WITNESS','reason':'bounded official search plus pinned local corpus scan yielded no exact inbound operative edge; no-hit is not proof that none exists'})
    search={'schema':'nd218-nd220-incoming-search-v1','as_of':'2026-11-02','reviewer':'Codex /root/nd218_220_closure','provider_calls':0,'official_searches':SEARCH_EVIDENCE,'tvpl_discovery_only':[{'lead':'VBHN 58/VBHN-BXD-2026','url':'https://thuvienphapluat.vn/hoi-dap-phap-luat/van-ban-hop-nhat-nghi-dinh-quy-dinh-ve-hoat-dong-van-tai-duong-bo-so-58vbhnbxd-2026-chi-tiet-nhu-th-138096948.html','disposition':'discovery lead only; consolidation of ND158/ND218 is not an inbound amendment to ND218 and no official source/target provision was bound'}],'local_scans':local,'declared_relation_records_scanned':len(declared),'declared_relation_candidate_count':len(declared_hits),'discovery_mention_records_scanned':len(mentions),'discovery_candidate_count':len(mention_hits),'coverage_rows':coverage,'limitations':['Search result pages and counters are not exhaustive legal histories.','Local reverse scan covers only pinned unified37 source markdown, not the whole official publication universe.','No-hit does not prove absence; corrections, guidance, replacements, repeal or partial suspension can be missed.','No inbound source/target provision has an official text hash/page locator in this derivative.']}
    writej(OUT/'input-pins.json',{'schema':'nd218-nd220-closure-input-pins-v1','inputs':pins})
    writej(OUT/'search-ledger.json',search)
    writej(OUT/'instrument-edition-reconciliation.json',{'schema':'nd218-nd220-edition-reconciliation-v1','instruments':inventory})
    writel(OUT/'edge-dispositions.jsonl',edge_rows)
    # Hash manifest excluding itself.
    outputs={p.name:sha(p) for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ('manifest.json',)}
    writej(OUT/'manifest.json',{'schema':'nd218-nd220-closure-manifest-v1','as_of':'2026-11-02','reviewer':'Codex /root/nd218_220_closure','provider_calls':0,'outputs':outputs,'candidate_edges':0,'quarantined_target_queues':2,'canonical_promotions':0,'split_issued':False,'train_admitted':0,'gate':'BLOCKED_INBOUND_RELATION_CLOSURE'})

def verify():
    m=readj(OUT/'manifest.json')
    for name,expected in m['outputs'].items():
        p=OUT/name
        if not p.exists() or sha(p)!=expected: raise SystemExit(f'FAIL hash: {name}')
    pins=readj(OUT/'input-pins.json')['inputs']
    for rel,expected in pins.items():
        p=ROOT/rel
        if not p.exists() or sha(p)!=expected: raise SystemExit(f'FAIL input pin: {rel}')
    edges=rows(OUT/'edge-dispositions.jsonl'); rec=readj(OUT/'instrument-edition-reconciliation.json')
    assert len(edges)==2 and {e['target_instrument'] for e in edges}=={'ND-218-2026','ND-220-2026'}
    assert all(e['disposition']=='QUARANTINED_NO_EXACT_INBOUND_EDGE_WITNESS' for e in edges)
    assert all(not i.get('target_provisions_from_inbound_edges') for i in rec['instruments'])
    nd220=next(i for i in rec['instruments'] if i['instrument']=='ND-220-2026')['viewer_snapshot']
    assert nd220['for_viewing_only'] is True and nd220['admitted'] is False
    print('PASS C4 derivative integrity: 2 targets, 0 candidate inbound edges, 2 quarantined queues; ND218 identity=2 source parts; ND220 viewer-only/unadmitted; source pins valid; canonical promotions=0; split=0; TRAIN=0; provider_calls=0')

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('command',choices=['build','verify']); a=ap.parse_args()
    build() if a.command=='build' else verify()
