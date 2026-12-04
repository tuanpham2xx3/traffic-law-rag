"""Read-only contract progress. Does not score Gold or certify model answers."""
import json
import re
from tools.deploy.daytona_fs import _client
from tools.eval.next_identity_retrieval import SANDBOX
from tools.eval.evidence_bound_candidate import ROOT,verify
from tools.eval.proposition_shadow import read,valid_result
from traffic_rag.runtime.evidence_bound_answer import validate_answer


def main():
    verify()
    raw=json.loads(_client().get(SANDBOX).fs.download_file('/home/daytona/traffic-rag/incoming/evidence-bound90-generation-v1-results.json'))
    jobs={j['id']:j['prompt'] for j in read(ROOT/'generation-jobs.json')}
    cases={c['id']:c for c in read(ROOT/'contracts.json')};ledgers=read(ROOT/'ledgers.json')
    valid=0;errors=[]
    for r in raw['results']:
        try:
            c=cases[r['id']]
            validate_answer(valid_result(r,jobs[r['id']]),c['question'],c['trusted_context'],c['admitted_chunks'],ledgers[r['id']])
            valid+=1
        except (ValueError,KeyError,TypeError) as e:
            code=str(e)
            errors.append({'id':r['id'],'class':type(e).__name__,
                'contract_code':code if re.fullmatch(r'[a-z_]{1,80}',code) else 'contract_failed'})
    print(json.dumps({'received':len(raw['results']),'contracts_valid':valid,'errors':errors,'gold_scored':False}))


if __name__=='__main__':
    try:main()
    except Exception:
        print(json.dumps({'preview_available':False}));raise SystemExit(1)
