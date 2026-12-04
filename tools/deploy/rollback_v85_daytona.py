"""Restore the last accepted pinned release after the v85 quality gate failed."""
from pathlib import Path
import argparse
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--expected-current', default='rag-v85-exact-bypass-precedence')
args = parser.parse_args()
if '/' in args.expected_current or '..' in args.expected_current or not args.expected_current.startswith('rag-v'):
    raise RuntimeError('Invalid expected release')
app = Path('/home/daytona/traffic-rag/app')
current = app / 'current'
if current.resolve().name != args.expected_current:
    raise RuntimeError('Live release changed; refusing stale rollback')
target = app / 'releases/rag-v83-license-exam-citation-parity'
if not (target / 'traffic_rag/api/local_main.py').is_file():
    raise RuntimeError('Rollback source is missing')
pending = app / 'rollback-v83-pending'
pending.symlink_to(target, target_is_directory=True)
pending.replace(current)
subprocess.run(['pkill', '-f', '[u]vicorn traffic_rag.api.local_main:app'], check=False)
print('Restored ' + str(current.resolve()))
