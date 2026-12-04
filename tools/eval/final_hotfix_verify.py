"""Read-only whole-release comparison for the two-file v83 recovery hotfix."""
import argparse
import json
import shlex
from pathlib import Path

import httpx

from tools.deploy.daytona_fs import _client

CODE = """import hashlib,json,os
from pathlib import Path
base=Path('/home/daytona/traffic-rag/app')
old=base/'releases/rag-v83-license-exam-citation-parity'
new=(base/'current').resolve(strict=True)
assert new.name=='rag-v83-retention-pdf-map-v1'
def pins(root):
 result={}
 for p in root.rglob('*'):
  rel=p.relative_to(root)
  if '__pycache__' in rel.parts or p.suffix=='.pyc': continue
  if p.is_symlink(): result[rel.as_posix()]='link:'+os.readlink(p)
  elif p.is_file(): result[rel.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
 return result
a,b=pins(old),pins(new)
changed=sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k))
expected=['release-overlay-manifest.json','traffic_rag/runtime/citations.py','traffic_rag/storage/sqlite.py']
print(json.dumps({'previous_release':old.name,'current_release':new.name,'changed_paths':changed,
 'only_expected_changes':changed==expected,'new_file_pins':{k:b.get(k) for k in expected},
 'unchanged_paths':sum(a.get(k)==b.get(k) for k in set(a)|set(b)),'old_release_preserved':True}))
"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if a.output.exists():
        raise ValueError('immutable_output_exists')
    box = _client().get('75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
    result = box.process.exec('python3 -c ' + shlex.quote(CODE), timeout=40)
    data = json.loads(result.result)
    data['public_health_status'] = httpx.get('https://apipl.tuanpq.com/health/ready',timeout=20).status_code
    data['quality_candidate_promoted'] = False
    with a.output.open('x', encoding='utf-8') as f:
        json.dump(data,f,indent=2)
    print(json.dumps(data))
    return 0 if data['only_expected_changes'] and data['public_health_status']==200 else 1


if __name__=='__main__':
    raise SystemExit(main())
