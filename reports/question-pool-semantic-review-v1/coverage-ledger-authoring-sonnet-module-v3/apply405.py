import ast,hashlib,json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3'); work=p/'proposal-working.py'; src=work.read_text(encoding='utf-8'); tree=ast.parse(src)
outer=json.loads((p/'raw/api-405-dfff41320c73cf04.json').read_text(encoding='utf-8')); assert outer['ok'] is True and outer['finish_reason']=='stop'; repl=outer['response']['replacements']; names={'_verify_ordinary','validate_dispositions'}; assert set(repl)==names
lines=src.splitlines(keepends=True); nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
for name,fn in sorted(repl.items(),key=lambda kv:nodes[kv[0]].lineno,reverse=True):
 n=next(x for x in ast.parse(fn).body if isinstance(x,ast.FunctionDef)); assert n.name==name; ast.parse(fn); old=nodes[name]; lines[old.lineno-1:old.end_lineno]=[fn.rstrip('\n')+'\n']
result=''.join(lines); ast.parse(result); work.write_text(result,encoding='utf-8',newline='\n')
prov=p/'proposal-working-provenance.json'; d=json.loads(prov.read_text(encoding='utf-8')); d['replacements'].update({name:{'source':'Gemini 9router response','response':'raw/api-405-dfff41320c73cf04.json','request_sha256':'93cda09bc516e2671efde12ddc7448f7bd229ed707bfd90da9972025c18194a3','wire_sha256':'339671142fb10fa39d9a300798a491df6b4fa748915a97cc09c5d2f9fb74d74b','raw_sha256':'4f164d247d2109c4db4df5ed24eb97016d83442ed7c98a6d8d0add5f6c5bc8a6','function_sha256':hashlib.sha256(repl[name].encode()).hexdigest()} for name in names}); d['proposal_sha256']=hashlib.sha256(work.read_bytes()).hexdigest(); prov.write_text(json.dumps(d,indent=2),encoding='utf-8'); print('AST PASS; applied 2 functions; sha',d['proposal_sha256'])
