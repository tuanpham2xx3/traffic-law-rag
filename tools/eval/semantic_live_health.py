"""Read-only loopback health probe; never print credentials, process args or bodies."""
import json
import shlex
from tools.deploy.daytona_fs import _client
from tools.eval.next_identity_retrieval import SANDBOX


def main():
    code = '''import urllib.request, urllib.error, json
out={}
for path in ('/health/live','/health/ready'):
 try:
  request=urllib.request.Request('http://127.0.0.1:8000'+path,headers={'Host':'apipl.tuanpq.com'})
  with urllib.request.urlopen(request,timeout=10) as r: out[path]=r.status
 except urllib.error.HTTPError as e: out[path]=e.code
 except Exception: out[path]=None
print(json.dumps(out))'''
    try:
        box = _client().get(SANDBOX)
        result = box.process.exec('python3 -c '+shlex.quote(code), timeout=30)
        data = json.loads(result.result) if result.exit_code == 0 else {}
        print(json.dumps({'loopback_health': data}))
    except Exception:
        print(json.dumps({'health_check': 'transport_unavailable'}))


if __name__ == '__main__':
    main()
