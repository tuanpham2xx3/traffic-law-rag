import ast, hashlib, json
from pathlib import Path
base=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3')
source=(base/'proposal-base.py').read_text(encoding='utf-8')
replacements={}
for fn in ('call401-response.json','call402-response.json'):
    data=json.loads((base/fn).read_text(encoding='utf-8'))['replacements']
    for name, text in data.items():
        node=next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef))
        if node.name != name: raise ValueError(f'{fn}: expected {name}, got {node.name}')
        ast.parse(text)
        replacements[name]=text.rstrip('\n')
lines=source.splitlines(keepends=True)
tree=ast.parse(source)
for node in sorted((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in replacements),key=lambda n:n.lineno,reverse=True):
    lines[node.lineno-1:node.end_lineno]=[replacements[node.name]+'\n']
result=''.join(lines)
ast.parse(result)
(base/'proposal-working.py').write_text(result,encoding='utf-8',newline='\n')
(base/'proposal-working-provenance.json').write_text(json.dumps({'base_sha256':hashlib.sha256((base/'proposal-base.py').read_bytes()).hexdigest(),'replacements':{k:{'source':'Gemini 9router response','response': ('call402-response.json' if k=='reconstruct' else 'call401-response.json'),'sha256':hashlib.sha256(v.encode()).hexdigest()} for k,v in replacements.items()},'artifact_only':True,'no_project_source_modified':True},indent=2),encoding='utf-8')
print('functions applied:',','.join(replacements))
print('sha256:',hashlib.sha256((base/'proposal-working.py').read_bytes()).hexdigest())
print('ast: PASS')
