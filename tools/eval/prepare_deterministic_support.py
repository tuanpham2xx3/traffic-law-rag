"""Explicit zero-model-call partition producer for a new immutable shadow run."""
import argparse
import json
from pathlib import Path

from tools.eval.proposition_shadow import main, read, sha, write
from tools.eval.deterministic_draft_partition import partition_payload
from traffic_rag.runtime.proposition_review import digest


def prepare(root, fixture):
    main('prepare', root, fixture)
    contracts = {c['id']:c for c in read(root/'contracts.json')}
    records = []
    for job in read(root/'extract-jobs.json'):
        c = contracts[job['id']]
        row = {'id':job['id'],'prompt_sha256':digest(job['prompt']),
            'origin':'deterministic_partition_not_provider','planned_extraction_prompt_executed':False,
            'ok':False,'response':None,'usage':None}
        try:
            row.update(ok=True,response=partition_payload(c['draft']))
        except (ValueError,TypeError):
            row['error_class']='deterministic_partition_failure'
        records.append(row)
    write(root,'extract-results.json',{'model':None,'provider':None,'model_calls':0,
        'method':'deterministic-exact-draft-partition-v1','results':records})
    paths=[Path(__file__),Path('tools/eval/deterministic_draft_partition.py'),
        root/'extract-results.json',root/'extract-jobs.json',root/'contracts.json']
    write(root,'deterministic-manifest.json',{'model_calls':0,'semantic_fields':'unknown',
        'semantic_decomposition_verified':False,'pins':{str(p):sha(p) for p in paths}})
    main('review-prepare',root,fixture)
    return {'planned_drafts':len(records),'partitions_valid':sum(r['ok'] for r in records),
        'extraction_model_calls':0,'review_jobs':len(read(root/'review-jobs.json'))}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dir',type=Path,required=True)
    p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(prepare(a.dir,a.fixture)))
