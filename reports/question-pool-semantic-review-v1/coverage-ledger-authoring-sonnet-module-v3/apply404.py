import ast,hashlib,json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3'); work=p/'proposal-working.py'; src=work.read_text(encoding='utf-8'); tree=ast.parse(src)
outer=json.loads((p/'raw/api-404-17d6fd23bc7e263d.json').read_text(encoding='utf-8')); assert outer['ok'] is True and outer['finish_reason']=='stop'
repls=outer['response']['replacements']; names={'_verify_ordinary','validate_dispositions','verify_attempt'}; assert set(repls)==names
lines=src.splitlines(keepends=True); nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
for name,fn in sorted(repls.items(),key=lambda kv:nodes[kv[0]].lineno,reverse=True):
 n=next(x for x in ast.parse(fn).body if isinstance(x,ast.FunctionDef)); assert n.name==name; ast.parse(fn); old=nodes[name]; lines[old.lineno-1:old.end_lineno]=[fn.rstrip('\n')+'\n']
result=''.join(lines); ast.parse(result); work.write_text(result,encoding='utf-8',newline='\n')
prov=p/'proposal-working-provenance.json'; d=json.loads(prov.read_text(encoding='utf-8')); d['replacements'].update({name:{'source':'Gemini 9router response','response':'raw/api-404-17d6fd23bc7e263d.json','request_sha256':'8775995dea29739389169fbf4b531136191939398d20eb2b545f762cde2fd33a','wire_sha256':'898168d6851ab5025f4c5317a8d13b35e5f3631aafc49032039a80b47d1b9760','raw_sha256':'65bd0d14e9ac808a2786201eebea6478b2197894fa5bb4d06b9f9aff17e8768a','function_sha256':hashlib.sha256(repls[name].encode()).hexdigest()} for name in names}); d['proposal_sha256']=hashlib.sha256(work.read_bytes()).hexdigest(); prov.write_text(json.dumps(d,indent=2),encoding='utf-8'); print('AST PASS; applied 3 functions; sha',d['proposal_sha256'])
