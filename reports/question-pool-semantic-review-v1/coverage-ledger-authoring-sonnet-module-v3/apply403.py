import ast,hashlib,json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3')
work=p/'proposal-working.py'; source=work.read_text(encoding='utf-8'); tree=ast.parse(source)
outer=json.loads((p/'raw/api-403-f10349ae7569743c.json').read_text(encoding='utf-8'))
assert outer['ok'] is True and outer['finish_reason']=='stop'
fn=outer['response']['replacements']['reconstruct']; node=next(n for n in ast.parse(fn).body if isinstance(n,ast.FunctionDef)); assert node.name=='reconstruct'; ast.parse(fn)
lines=source.splitlines(keepends=True); old=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='reconstruct'); lines[old.lineno-1:old.end_lineno]=[fn.rstrip('\n')+'\n']; result=''.join(lines); ast.parse(result); work.write_text(result,encoding='utf-8',newline='\n')
prov=p/'proposal-working-provenance.json'; data=json.loads(prov.read_text(encoding='utf-8')); data['replacements']['reconstruct']={'source':'Gemini 9router response','response':'raw/api-403-f10349ae7569743c.json','request_sha256':'410c6f85adf3a413f37405193eff57128cde2ec0b7aa2cff1ad555a3155ccfef','wire_sha256':'0050d71690975a26aa87cea42303132aa6b6811277e034292ff17c8e938260e9','raw_sha256':'641b2035542ad05e4e017553d09b34a6bd041c5acf7e5ef09dea03c61c7b0970','function_sha256':hashlib.sha256(fn.encode()).hexdigest()}; data['proposal_sha256']=hashlib.sha256(work.read_bytes()).hexdigest(); prov.write_text(json.dumps(data,indent=2),encoding='utf-8')
print('ast PASS; applied reconstruct from API403; proposal sha256',data['proposal_sha256'])
