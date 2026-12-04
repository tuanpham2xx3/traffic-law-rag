"""Read-only exact reconstruction, source and disposition verifier."""
import json
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_audit import HERE, ROOT, compute, sha


def main():
    manifest=json.loads((HERE/'manifest.json').read_text(encoding='utf-8'))
    assert sha((HERE/'build_audit.py').read_bytes())==manifest['builder_sha256']
    for name,expected in manifest['outputs'].items(): assert sha((HERE/name).read_bytes())==expected,name
    for name,expected in json.loads((HERE/'input-manifest.json').read_text(encoding='utf-8'))['inputs'].items():
        assert sha((ROOT/name).read_bytes())==expected,name
    outputs,summary=compute()
    for name,data in outputs.items(): assert data==(HERE/name).read_bytes(),name
    assert summary['operations_audited']==15
    assert summary['full_table_fidelity_certified']==0 and summary['train_admitted']==0
    assert summary['C3_complete'] is False
    print('PASS:15 source-bound structural audits; scoped findings retained; full table fidelity0/TRAIN0/C3 incomplete')


if __name__=='__main__': main()
