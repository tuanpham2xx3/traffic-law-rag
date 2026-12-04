"""Private remote SQLite backup; print only integrity metadata, never user rows."""
import hashlib
import json
import shlex

from tools.deploy.daytona_fs import _client

CODE = """import sqlite3,json,hashlib
from pathlib import Path
source=Path('/home/daytona/traffic-rag/state/runtime.sqlite3')
target=Path('/home/daytona/traffic-rag/state/runtime.before-retention-fix.20261004-v1.sqlite3')
if target.exists(): raise RuntimeError('immutable_backup_exists')
original=sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True)
backup=sqlite3.connect(str(target))
original.backup(backup)
check=backup.execute('PRAGMA quick_check').fetchall()
backup.close(); original.close()
print(json.dumps({'backup_created':True,'quick_check_ok':check==[('ok',)],'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}))
"""

if __name__ == '__main__':
    box = _client().get('75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
    result = box.process.exec('python3 -c ' + shlex.quote(CODE), timeout=30)
    payload = json.loads(result.result)
    if set(payload) != {'backup_created','quick_check_ok','bytes','sha256'} or not payload['quick_check_ok']:
        raise RuntimeError('backup_integrity_failed')
    print(json.dumps(payload))
