import ast,hashlib,json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3'); work=p/'proposal-working.py'; src=work.read_text(encoding='utf-8'); tree=ast.parse(src)
sumry=json.loads((p/'call409-summary.json').read_text(encoding='utf-8')); outer=sumry['result']; assert outer['ok'] is True and outer['finish_reason']=='stop'; repl=outer['response']['replacements']; names={'_verify_api293','verify_attempt','reconstruct'}; assert set(repl)==names
lines=src.splitlines(keepends=True); nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
for name,fn in sorted(repl.items(),key=lambda kv:nodes[kv[0]].lineno,reverse=True):
 n=next(x for x in ast.parse(fn).body if isinstance(x,ast.FunctionDef)); assert n.name==name; old=nodes[name]; lines[old.lineno-1:old.end_lineno]=[fn.rstrip('\n')+'\n']
result=''.join(lines); ast.parse(result); work.write_text(result,encoding='utf-8',newline='\n')
prov=p/'proposal-working-provenance.json'; d=json.loads(prov.read_text(encoding='utf-8')); d['replacements'].update({name:{'source':'Gemini 9router response','response':'call409-summary.json result.response.replacements','request_sha256':sumry['request_sha256'],'wire_sha256':sumry['wire_sha256'],'raw_sha256':sumry['raw_sha256'],'function_sha256':hashlib.sha256(repl[name].encode()).hexdigest()} for name in names}); d['proposal_sha256']=hashlib.sha256(work.read_bytes()).hexdigest(); prov.write_text(json.dumps(d,indent=2),encoding='utf-8'); print('AST PASS; applied 3 functions; sha',d['proposal_sha256'])
