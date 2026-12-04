"""Promote the verified v84 overlay from v83; keep both releases for rollback."""
import hashlib
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--release', default='rag-v84-reference-evidence-routing')
parser.add_argument('--expected-current', default='rag-v83-license-exam-citation-parity')
args = parser.parse_args()
if not args.release.startswith('rag-v') or '/' in args.release or '..' in args.release:
    raise RuntimeError('Invalid release name')
base = Path('/home/daytona/traffic-rag')
app = base / 'app'
current = app / 'current'
previous = current.resolve(strict=True)
release = app / 'releases' / args.release
archive = base / 'incoming' / (args.release + '.zip')
if previous.name != args.expected_current:
    raise RuntimeError('Unexpected live release; refusing stale promotion')
if release.exists():
    raise RuntimeError('Immutable v84 release already exists')
with zipfile.ZipFile(archive) as package:
    manifest = json.loads(package.read('release-overlay-manifest.json'))
    for record in manifest['files']:
        member = record['path']
        if member.startswith('/') or '..' in Path(member).parts:
            raise RuntimeError('Unsafe member path')
        if hashlib.sha256(package.read(member)).hexdigest() != record['sha256']:
            raise RuntimeError('Overlay checksum mismatch')
    shutil.copytree(previous, release, symlinks=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    package.extractall(release)
check = subprocess.run([str(base / 'venv/bin/python'), '-m', 'compileall', '-q', str(release / 'traffic_rag')])
if check.returncode:
    raise RuntimeError('Remote compilation failed; current untouched')
pending = app / (args.release + '-pending')
pending.symlink_to(release, target_is_directory=True)
pending.replace(current)
result = subprocess.run(['pkill', '-f', '[u]vicorn traffic_rag.api.local_main:app'])
print(json.dumps({'previous': str(previous), 'current': str(current.resolve()), 'restart_signal': result.returncode}))
