"""Read-only public shadow progress; suppress transport error/credential text."""
import argparse
import json
import re

from tools.deploy.daytona_fs import _client


def progress(sandbox, run_name):
    if not re.fullmatch(r'[a-z0-9-]{1,80}',run_name):
        raise ValueError('invalid_run_name')
    try:
        box=_client().get(sandbox)
        data=json.loads(box.fs.download_file('/home/daytona/traffic-rag/incoming/'+run_name+'-results.json'))
        rows=data['results']
        return {'run':run_name,'completed':len(rows),'ok':sum(r['ok'] is True for r in rows),
            'errors':[{ 'id':r['id'],'error_class':r.get('error_class')} for r in rows if not r['ok']]}
    except Exception as exc:
        return {'run':run_name,'progress_available':False,'error_class':type(exc).__name__}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sandbox',default='75d25fe0-ca13-4bcc-aa82-d00ab69ea1f7')
    p.add_argument('--run-name',required=True)
    a=p.parse_args()
    print(json.dumps(progress(a.sandbox,a.run_name)))
