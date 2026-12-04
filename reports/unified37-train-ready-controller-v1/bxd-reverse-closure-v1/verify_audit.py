from __future__ import annotations
import hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    manifest=json.loads((OUT/'input-manifest.json').read_text(encoding='utf-8'))['inputs']
    for rel,want in manifest.items():
        p=ROOT/Path(rel)
        if not p.is_file() or sha(p)!=want: raise SystemExit(f'FAIL input hash: {rel}')
    rows=[json.loads(x) for x in (OUT/'marker-dispositions.jsonl').read_text(encoding='utf-8').splitlines() if x]
    if len(rows)!=50: raise SystemExit(f'FAIL marker count {len(rows)}')
    if len({r['marker_id'] for r in rows})!=50: raise SystemExit('FAIL duplicate marker IDs')
    if any(not r.get('disposition','').startswith('QUARANTINE_') for r in rows): raise SystemExit('FAIL unquarantined marker')
    summ=json.loads((OUT/'summary.json').read_text(encoding='utf-8'))
    if summ['marker_count']!=50 or summ['train_admitted']!=0 or summ['provider_calls']!=0: raise SystemExit('FAIL summary gates')
    if summ['reverse_closure_complete'] or summ['cv3017_payload_resolved']: raise SystemExit('FAIL unsupported closure assertion')
    out_manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))['files']
    for rel,want in out_manifest.items():
        p=OUT/rel
        if not p.is_file() or sha(p)!=want: raise SystemExit(f'FAIL output hash: {rel}')
    print(f"PASS_BOUNDED: {len(rows)} unique target/reference markers; all quarantined; inputs={len(manifest)} and outputs={len(out_manifest)} hashes verified; provider_calls=0; train_admitted=0")

if __name__=='__main__': main()
