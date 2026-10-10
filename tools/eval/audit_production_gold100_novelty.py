"""Inventory historical source-family overlap; never certify semantic novelty."""
import json
from pathlib import Path
import yaml
from tools.eval.prepare_production_gold100 import family,strings,sha,ROOT

def main():
    historical=Path('C:/PROJECT/GP-corpus-clean-v2/data/laws/workspace_v2')
    paths=list((historical/'eval').rglob('*.yaml'))
    paths+=list((historical/'colab').rglob('train.jsonl'))
    exclusions=set();pins={};errors=[]
    for p in paths:
        try:
            data=yaml.safe_load(p.read_text(encoding='utf-8')) if p.suffix=='.yaml' else [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]
            pins[str(p)]=sha(p)
            exclusions.update(family(s) for s in strings(data) if '::dieu_' in s)
        except (ValueError,yaml.YAMLError):errors.append(str(p))
    rows=json.loads((ROOT/'source-selection.json').read_text(encoding='utf-8'))
    overlap=[{'id':r['id'],'family':r['source']['split_family']} for r in rows if 'source' in r and r['source']['split_family'] in exclusions]
    data={'independent_holdout_approved':False,'historical_inputs':pins,'family_count':len(exclusions),'overlap':overlap,'input_errors':errors,'semantic_novelty_pending':True,'limitations':'Proposed citation IDs in drafts are included; training negative source IDs may also count as exposure. No legal correctness or temporal validity certified.'}
    target=ROOT/'historical-overlap-audit.json'
    with target.open('x',encoding='utf-8') as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps({'historical_inputs':len(pins),'known_families':len(exclusions),'overlap_cases':len(overlap),'parse_errors':len(errors)}))

if __name__=='__main__':main()
