"""Bounded shadow variant separates missing answers from unsupported assertions."""
import argparse
import json
from pathlib import Path

from tools.eval.proposition_shadow import main,read,sha,write
from traffic_rag.runtime.proposition_review import review_prompt

POLICY = '''Context-grounding clarification: assess the truth/support of claims actually expressed, not whether every requested independent attribute was answered. Missing an independently requested time, fee, or other fact is a completeness gap; do not by itself mark the remaining correctly grounded claims unsupported. For a genuinely elliptical subject, explicit question scope can resolve the referent ONLY when full cited source establishes the same actor/vehicle/procedure. User questions are not legal evidence. An explicit wrong subject in draft cannot be repaired by question scope. Never assume an unstated governing legal condition, waive an exception, convert conditional sufficiency into unconditional sufficiency, or ignore value/unit/role/comparator mismatches. A missing scope/condition that makes the expressed claim wrong or ungrounded remains unsupported. Review ALL original draft text; this clarification is not a guard bypass or legal certification.\n'''


def prepare(parent,root,fixture):
    if root.exists():
        raise ValueError('immutable_run_exists')
    pm=read(parent/'manifest.json')
    if sha(Path(pm['fixture']))!=pm['fixture_sha256'] or any(sha(parent/n)!=h for n,h in pm['pins'].items()):
        raise ValueError('parent_input_drift')
    if any(sha(parent/n)!=h for n,h in read(parent/'review-manifest.json')['pins'].items()):
        raise ValueError('parent_review_drift')
    if any(sha(Path(n))!=h for n,h in pm.get('code_pins',{}).items()):
        raise ValueError('parent_code_drift')
    parent_contracts=read(parent/'contracts.json')
    # Fresh prepare binds the same fixture/contracts, not observed model verdicts.
    main('prepare',root,fixture)
    if read(root/'contracts.json') != parent_contracts:
        raise ValueError('parent_contract_drift')
    for n in ('extract-results.json','partitions.json','extract-errors.json'):
        write(root,n,read(parent/n))
    partitions={p['id']:p['partition'] for p in read(root/'partitions.json')}
    jobs=[{'id':c['id'],'prompt':POLICY+review_prompt(c['question'],c['draft'],c['cited_ids'],c['admitted_chunks'],partitions[c['id']])}
          for c in parent_contracts if c['id'] in partitions]
    write(root,'review-jobs.json',jobs)
    write(root,'review-manifest.json',{'pins':{n:sha(root/n) for n in
        ('partitions.json','extract-errors.json','review-jobs.json','extract-results.json')}})
    manifest=read(root/'manifest.json')
    # Existing manifest is create-only; a separate pinned policy manifest carries
    # provenance of this newly added prompt producer and reused partitions.
    paths=[Path(__file__),fixture,parent/'contracts.json',parent/'partitions.json',
           parent/'extract-results.json',root/'review-jobs.json',root/'manifest.json']
    write(root,'scope-policy-manifest.json',{'model_extraction_calls':0,'semantic_support_advisory':True,
        'policy_sha256':__import__('hashlib').sha256(POLICY.encode()).hexdigest(),
        'input_pins':{str(p):sha(p) for p in paths},'original_manifest_fixture':manifest['fixture']})
    return {'review_jobs':len(jobs),'new_extraction_calls':0,'candidate':'scope-grounding-shadow-v1'}


def verify(root):
    manifest=read(root/'scope-policy-manifest.json')
    if any(sha(Path(p))!=h for p,h in manifest['input_pins'].items()):
        raise ValueError('scope_policy_drift')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parent',type=Path,required=True)
    p.add_argument('--dir',type=Path,required=True)
    p.add_argument('--fixture',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(prepare(a.parent,a.dir,a.fixture)))
