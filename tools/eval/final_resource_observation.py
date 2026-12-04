"""Read-only Daytona cgroup/model metadata projection, never dump env/secrets."""
import argparse
import json
import shlex
from pathlib import Path

from tools.deploy.daytona_fs import _client

CODE = """import json,hashlib
from pathlib import Path
keys={'TRAFFIC_RAG_RERANKER_MODEL_PATH','TRAFFIC_RAG_RERANKER_THREADS','TRAFFIC_RAG_RERANKER_ENABLED','GEMINI_MODEL','GEMINI_MODEL_ID','GEMINI_PROVIDER','TRAFFIC_RAG_GEMINI_MODEL_ID','TRAFFIC_RAG_GEMINI_PROVIDER'}
values={}
env=Path('/home/daytona/traffic-rag/secrets/runtime-antigravity.env')
if env.is_file():
 for line in env.read_text().splitlines():
  k,sep,v=line.partition('=')
  k=k.strip().removeprefix('export ')
  if sep and k in keys: values[k]=v.strip().strip(chr(34)).strip(chr(39))
resources={}
for n in ['cpu.max','memory.max','memory.current']:
 p=Path('/sys/fs/cgroup')/n
 resources[n]=p.read_text().strip() if p.is_file() else None
print(json.dumps({'config_projection':values,'cgroup':resources,'read_only':True}))
"""


def observe(sandbox_id, output):
    if output.exists():
        raise ValueError('immutable_output_exists')
    try:
        box=_client().get(sandbox_id)
        result=box.process.exec('python3 -c '+shlex.quote(CODE),timeout=30)
        data=json.loads(result.result)
        if set(data)!={'config_projection','cgroup','read_only'}:
            raise ValueError('unexpected_projection')
        data['allocated_sdk']={k:getattr(box,k,None) for k in ('cpu','memory','disk')}
    except Exception as exc:
        data={'read_only':True,'verified':False,'error_class':type(exc).__name__}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(data,indent=2),encoding='utf-8')
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sandbox',default='75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
    p.add_argument('--output',type=Path,default=Path('reports/final-acceptance/E0/resource-observation-v1.json'))
    a=p.parse_args()
    print(json.dumps(observe(a.sandbox,a.output)))
