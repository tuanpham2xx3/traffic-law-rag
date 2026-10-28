"""Explicit prompt revision adapter; does not edit pinned worker source files."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from tools.data import run_corrected_coverage_qualification as worker
from tools.data.prepare_deeper_coverage import OUT,DEEP_EXTRACT,DEEP_JUDGE
from tools.data.improve_synthetic_pilot import normalize

ORIGINAL_EXTRACTION=worker.valid_extraction
ORIGINAL_JUDGMENT=worker.valid_judgment
PRIOR=[]


def is_prior_fact(atom,prior):
    return (normalize(atom['fact']) in {normalize(p['fact']) for p in prior}
            or normalize(atom['quote']) in {normalize(p['quote']) for p in prior})


def deeper_extraction(row,packet):
    return ORIGINAL_EXTRACTION(row,packet) and not any(
        a.get('coverage')=='new' and is_prior_fact(a,PRIOR) for a in row['atoms'])


def deeper_judgment(row,packet,extraction):
    if not ORIGINAL_JUDGMENT(row,packet,extraction):return False
    return not any(v.get('accepted') is True and v.get('coverage')=='new'
                   and is_prior_fact(extraction['atoms'][v['index']],PRIOR) for v in row['atoms'])


def configure(root):
    global PRIOR
    root=Path(root)
    PRIOR=worker.read(root/'prior-extracted-atom-registry.json')
    worker.EXTRACT=DEEP_EXTRACT;worker.JUDGE=DEEP_JUDGE
    worker.valid_extraction=deeper_extraction;worker.valid_judgment=deeper_judgment
    return root


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=OUT)
    parser.add_argument('--audit',action='store_true');args=parser.parse_args()
    root=configure(args.root)
    print(json.dumps(worker.audit(root) if args.audit else worker.run(root),ensure_ascii=False))
