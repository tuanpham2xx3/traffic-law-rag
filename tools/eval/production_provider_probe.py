"""Metadata-only provider endpoint probe, no generation or secret output."""
import json
import shlex
from pathlib import Path
from tools.deploy.daytona_fs import _client

CODE=r'''import json,urllib.request,urllib.error
from traffic_rag.runtime.gemini import config_from_env
cfg=config_from_env(env_path='/dev/null');out={'provider':cfg.provider,'model':cfg.model_id}
try:
 request=urllib.request.Request(cfg.antigravity_base_url.rstrip('/')+'/models',headers={'Authorization':'Bearer '+(cfg.api_keys[0] if cfg.api_keys else 'local-antigravity')})
 with urllib.request.urlopen(request,timeout=15) as r:
  body=json.loads(r.read());out.update(status=r.status,models=[x['id'] for x in body.get('data',[]) if isinstance(x,dict) and isinstance(x.get('id'),str) and 'gemini' in x['id']][:30])
except urllib.error.HTTPError as e:out['status']=e.code
except Exception as e:out['error_class']=type(e).__name__
print(json.dumps(out))'''

def main():
 box=_client().get('75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
 command="bash -c "+shlex.quote('set -a; source /home/daytona/traffic-rag/secrets/runtime-antigravity.env; set +a; export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/home/daytona/traffic-rag/app/current; /home/daytona/traffic-rag/venv/bin/python -B -c '+shlex.quote(CODE))
 result=box.process.exec(command,timeout=40)
 data=json.loads(result.result)
 target=Path('reports/production-candidate-20261010/P4/provider-probe.json')
 with target.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2)
 print(json.dumps(data))

if __name__=='__main__':main()
