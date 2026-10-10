"""Read-only release preflight; no secret values or user records exported."""
import hashlib
import json
import shlex
import subprocess
import argparse
from pathlib import Path
from datetime import datetime, timezone
from tools.deploy.daytona_fs import _client

ROOT = Path('reports/production-candidate-20261010/P0')
CODE = r'''import json,hashlib,shutil
from pathlib import Path
root=Path('/home/daytona/traffic-rag/app/current').resolve()
files=[]
for p in sorted(root.rglob('*')):
 if p.is_file() and p.suffix in {'.py','.json','.yaml','.toml','.txt'} and not any(x in p.parts for x in ('.venv','__pycache__','.git')) and 'secret' not in str(p).lower() and p.name != '.env':
  files.append({'path':str(p.relative_to(root)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
disk=shutil.disk_usage('/home/daytona')
model=Path('/home/daytona/traffic-rag/models/legal-reranker-v2-int8/model-int8.onnx')
corpus=Path('/home/daytona/traffic-rag/corpus/current')
corpus_files=[]
if corpus.exists():
 for p in corpus.rglob('*'):
  if p.is_file() and p.suffix in {'.jsonl','.json','.yaml'}:
   corpus_files.append({'path':str(p.relative_to(corpus)), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
print(json.dumps({'release_path':str(root),'release_exists':root.is_dir(),'files':files,'corpus_files':corpus_files,'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest() if model.exists() else None,'disk':{'total':disk.total,'used':disk.used,'free':disk.free}}))'''

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--output',type=Path,default=ROOT/'manifest.json')
 args=parser.parse_args()
 ROOT.mkdir(parents=True,exist_ok=True)
 target=args.output
 if target.exists(): raise RuntimeError('immutable_output_exists')
 box=_client().get('75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
 result=box.process.exec('python3 -c '+shlex.quote(CODE),timeout=60)
 if result.exit_code: raise RuntimeError('remote_probe_failed')
 data=json.loads(result.result)
 data['observed_at']=datetime.now(timezone.utc).isoformat()
 data['local_head']=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
 data['branch']=subprocess.check_output(['git','branch','--show-current'],text=True).strip()
 data['dirty_entry_count']=len(subprocess.check_output(['git','status','--porcelain'],text=True).splitlines())
 target.parent.mkdir(parents=True,exist_ok=True)
 target.write_text(json.dumps(data,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in data.items() if k!='files'}))

if __name__=='__main__': main()
