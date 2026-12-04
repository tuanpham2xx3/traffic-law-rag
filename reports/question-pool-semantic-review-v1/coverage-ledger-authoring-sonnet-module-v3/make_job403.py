import ast,hashlib,json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3')
s=(p/'proposal-working.py').read_text(encoding='utf-8'); t=ast.parse(s); n=next(x for x in t.body if isinstance(x,ast.FunctionDef) and x.name=='reconstruct')
cur='\n'.join(s.splitlines()[n.lineno-1:n.end_lineno])
job={
 'task':'Return one JSON object: {"replacements":{"reconstruct":"<complete Python function>"}}. Replace only reconstruct; compact comments/docstrings to keep response under 1500 tokens.',
 'requirements':['Use exact project imports/helpers already in function; no provider calls or semantic/source changes.','_import_manifest_verifier()(root, package) returns a list of issue strings; raise if non-empty. Do not treat a returned list as success.','Manifest inputs and outputs must be fully pinned: fail if missing path/hash, file absent, or SHA mismatch; use actual manifest shape and paths. Verify inputs.json equals manifest.inputs hashes.','Require package preflight, packets, state and bulk summary; 102 unique packet ids, exact attempt-id bijection, complete bulk processed/total and stop_reason null.','Require packet source body count exactly equals preflight target_bodies (actual package is 555); do not hardcode 613 units or corpus coverage denominator.','Return current reconstruct contract keys. Fail closed on malformed structures.'],
 'source_function':cur,
 'artifact_context':{'package':'coverage-full92-v11-execution-v3_4b','package_scope':'92 eligible families only; not whole corpus','runtime':'execution/<sha256(preflight.json)>/state.json and bulk-summary.json','manifest_inputs_shape':'absolute-path -> sha256 string; outputs are filename -> sha256 string','expected_packets':102,'preflight_target_bodies':555}
}
(p/'worker-job-call403.json').write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf-8')
print('prompt_json_sha256',hashlib.sha256(json.dumps(job,ensure_ascii=False).encode()).hexdigest(),'source_chars',len(cur))
