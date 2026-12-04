/home/daytona/traffic-rag/venv/bin/python - <<'PY'
import json
from pathlib import Path
for name in ('generation', 'review'):
    path = Path('/home/daytona/traffic-rag/incoming/end-flow-language48-scope-v1-' + name + '-results.json')
    if not path.exists():
        print(json.dumps({'stage': name, 'started': False}))
        continue
    data = json.loads(path.read_text())
    rows = data['results']
    print(json.dumps({'stage': name, 'completed': len(rows),
                      'ok': sum(r.get('ok', False) for r in rows),
                      'errors': [r.get('error_class') for r in rows if not r.get('ok')]}))
PY
