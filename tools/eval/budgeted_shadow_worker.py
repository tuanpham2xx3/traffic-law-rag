"""Isolated two-job6144-token canary; no serving writes or repeated attempts."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlsplit
from traffic_rag.runtime.gemini import AntigravityProvider,config_from_env,usage_projection


def main():
    p=argparse.ArgumentParser();p.add_argument('--jobs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    jobs=json.loads(a.jobs.read_text(encoding='utf-8'))
    if len(jobs)!=2 or len({j['id'] for j in jobs})!=2 or a.output.exists():raise ValueError('two_job_create_only')
    cfg=config_from_env(env_path='/dev/null');u=urlsplit(cfg.antigravity_base_url)
    if cfg.provider!='antigravity' or cfg.model_id!='gemini-3.7-flash-medium' or u.scheme!='http' or u.hostname!='127.0.0.1' or u.port!=8877 or u.path.rstrip('/')!='/v1' or u.username or u.password or u.query or u.fragment:raise ValueError('provider_policy')
    provider=AntigravityProvider(base_url=cfg.antigravity_base_url,max_output_tokens=6144)
    result={'provider':'antigravity','model':cfg.model_id,'max_output_tokens':6144,'timeout_seconds':60,'results':[]}
    for job in jobs:
        start=time.perf_counter();response=None
        row={'id':job['id'],'prompt_sha256':hashlib.sha256(job['prompt'].encode()).hexdigest(),'ok':False,'response':None}
        try:
            response=provider.generate(prompt=job['prompt'],model_id=cfg.model_id,api_key=cfg.api_keys[0] if cfg.api_keys else '',timeout_seconds=60)
            row.update(ok=True,response=dict(response))
        except Exception:row['error_class']='provider_or_timeout'
        row.update(usage=usage_projection(response),elapsed_ms=(time.perf_counter()-start)*1000);result['results'].append(row)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({'complete_jobs':2,'ok':sum(r['ok'] for r in result['results'])}))


if __name__=='__main__':
    try:main()
    except Exception:
        print(json.dumps({'worker_failed':True}));raise SystemExit(1)
