"""Read-only sanitized exception summary; never prints raw user logs or environment."""
import base64
import json
import shlex

from daytona_fs import _client

REMOTE = '''from pathlib import Path
import re,json
import sqlite3,time
p=Path('/home/daytona/traffic-rag/logs/api.loop.log')
s=p.read_text(errors='replace')[-64000:]
classes=re.findall(r'(?m)^\\s*((?:[A-Za-z_][A-Za-z_0-9]*\\.)*[A-Za-z_][A-Za-z_0-9]*(?:Error|Exception)):',s)
known=['database is locked','database table is locked','disk I/O error','database or disk is full','readonly database','unable to open database file','no such table','no such column']
causes=[x for x in known if x in s]
constraints=re.findall(r'(UNIQUE|NOT NULL|CHECK|FOREIGN KEY) constraint failed(?:: ([A-Za-z_][A-Za-z_0-9., ]*))?',s)
missing=re.findall(r"No module named '([A-Za-z_][A-Za-z_0-9.]*)'",s)
frames=re.findall(r'File "(/home/daytona/traffic-rag/[^"\\n]+)", line ([0-9]+)',s)
conn=sqlite3.connect('file:/home/daytona/traffic-rag/state/runtime.sqlite3?mode=ro',uri=True)
n=conn.execute("SELECT count(*) FROM request_status r WHERE r.status IN ('completed','refused','failed','expired','cancelled','rejected') AND r.updated_at <= ? AND EXISTS (SELECT 1 FROM feedback f WHERE f.request_id=r.request_id)",(time.time()-3600,)).fetchone()[0]
fk=[]
for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
    if re.fullmatch('[A-Za-z_][A-Za-z_0-9]*',t):
        fk.extend({'child':t,'parent':r[2],'child_column':r[3],'parent_column':r[4]} for r in conn.execute('PRAGMA foreign_key_list('+t+')') if r[2] in ('sessions','request_status'))
print(json.dumps({'exception_classes':classes[-8:],'known_causes':causes,'constraints':constraints[-8:],'missing_modules':missing[-8:],'frames':frames[-12:],'expired_requests_with_retained_feedback':n,'actual_relevant_foreign_keys':fk,'log_bytes':p.stat().st_size}))
'''

if __name__=='__main__':
    payload=base64.b64encode(REMOTE.encode()).decode()
    code='import base64;exec(base64.b64decode('+repr(payload)+'))'
    response=_client().get('75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7').process.exec('python3 -c '+shlex.quote(code),timeout=30)
    if response.exit_code:
        raise SystemExit('Sanitized read-only diagnostic failed.')
    result=json.loads(response.result.strip())
    print(json.dumps(result))
