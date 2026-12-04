import ast,hashlib,json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3'); work=p/'proposal-working.py'; src=work.read_text(encoding='utf-8'); tree=ast.parse(src)
outer=json.loads((p/'raw/api-406-80f83d6fb12b0b5a.json').read_text(encoding='utf-8')); assert outer['ok'] is True and outer['finish_reason']=='stop'; repl=outer['response']['replacements']; names={'_verify_ordinary','validate_dispositions'}; assert set(repl)==names
lines=src.splitlines(keepends=True); nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
for name,fn in sorted(repl.items(),key=lambda kv:nodes[kv[0]].lineno,reverse=True):
 n=next(x for x in ast.parse(fn).body if isinstance(x,ast.FunctionDef)); assert n.name==name; ast.parse(fn); old=nodes[name]; lines[old.lineno-1:old.end_lineno]=[fn.rstrip('\n')+'\n']
result=''.join(lines); ast.parse(result); work.write_text(result,encoding='utf-8',newline='\n')
prov=p/'proposal-working-provenance.json'; d=json.loads(prov.read_text(encoding='utf-8')); d['replacements'].update({name:{'source':'Gemini 9router response','response':'raw/api-406-80f83d6fb12b0b5a.json','request_sha256':'fb4284d99c367473f439a2c6502966326640d90731c94708ca48a4a5852f4071','wire_sha256':'805dcbada78ac35082f489e3231e0e00f2b5d7abd724486bbdbc2936425ad76e','raw_sha256':'3240089840088b683d58ec6872a2f7eb19898b293ed20c624c6e8b9ba8477fd2','function_sha256':hashlib.sha256(repl[name].encode()).hexdigest()} for name in names}); d['proposal_sha256']=hashlib.sha256(work.read_bytes()).hexdigest(); prov.write_text(json.dumps(d,indent=2),encoding='utf-8'); print('AST PASS; applied 2 functions; sha',d['proposal_sha256'])

