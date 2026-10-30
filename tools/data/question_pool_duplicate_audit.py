"""Conservative duplicate diagnostics, never automatic semantic exclusions."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import unicodedata
from tools.data.question_pool_campaign import digest, rows, sha
from tools.data.question_pool_source_rebind import verify_manifest

def normalize(text):
    return ' '.join(unicodedata.normalize('NFC',text).casefold().split())

def audit(registry,bindings):
    byid={b['id']:b for b in bindings}
    if len(byid)!=len(bindings) or len({r['id'] for r in registry})!=len(registry):
        raise ValueError('duplicate_id')
    if set(byid)!={r['id'] for r in registry}:raise ValueError('binding_set_mismatch')
    queries=defaultdict(list);evidence=defaultdict(list);unresolved=[]
    for r in registry:
        b=byid[r['id']]
        if b['row_sha256']!=r['row_sha256']:raise ValueError('stale_binding')
        queries[normalize(r['query'])].append(r['id'])
        dest=b.get('destinations') or []
        if b['disposition'] not in {'source_equal','rebound','protected'} or len(dest)!=1:
            unresolved.append(r['id']);continue
        facts=r.get('required_facts')
        if not isinstance(facts,list) or not facts or any(not isinstance(f,dict) or not isinstance(f.get('fact'),str) or not isinstance(f.get('quote'),str) for f in facts):
            unresolved.append(r['id']);continue
        signature={'family':dest[0]['canonical_family'],'facts':sorted((normalize(f['fact']),normalize(f['quote'])) for f in facts)}
        evidence[digest(signature)].append(r['id'])
    groups=lambda d:[{'signature':k,'ids':sorted(v)} for k,v in sorted(d.items()) if len(v)>1]
    return {'questions':len(registry),'exact_normalized_query_groups':groups(queries),
            'same_evidence_variant_groups':groups(evidence),'unresolved_ids':sorted(unresolved),
            'automatic_exclusions':[],'semantic_dedup_complete':False,
            'limitations':['Exact fact+quote+family matches identify variants, not automatic semantic duplicates.',
                           'No accent/number/operator/negation deletion; no lexical-similarity threshold certifies semantic equivalence.']}

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    root=Path.cwd();c=root/'reports/question-pool-reconciliation-v2';s=root/'reports/question-pool-source-rebind-v4'
    if a.output.exists():raise FileExistsError(a.output)
    for folder in (c,s):
        if issues:=verify_manifest(root,folder):raise ValueError(issues)
    result=audit(rows(c/'registry.jsonl'),rows(s/'source-rebind.jsonl'))
    a.output.mkdir(parents=True)
    (a.output/'audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (a.output/'manifest.json').write_text(json.dumps({'inputs':{str(f/'manifest.json'):sha(f/'manifest.json') for f in (c,s)},
        'outputs':{'audit.json':sha(a.output/'audit.json')}},indent=2),encoding='utf-8')
    print(json.dumps({k:len(v) if isinstance(v,list) else v for k,v in result.items() if k!='limitations'}))

if __name__=='__main__':main()
