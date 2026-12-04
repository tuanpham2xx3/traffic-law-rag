import json, re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
h=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')
packets=[json.loads(s) for s in (root/h/'source-relative-question-wave8-plan-v3/packets.jsonl').read_text(encoding='utf-8').splitlines()]
seen={}
for x in packets:
    f=root/x['source']['source_md']; text=f.read_text(encoding='utf-8')
    m=re.search(r'(?m)^source_pdf:\s*(.*)$',text)
    source=m.group(1).strip().strip('"') if m else ''
    p=Path(source)
    seen[x['doc_id']]={'source_md':x['source']['source_md'],'source_pdf':source,'exists':p.exists()}
print(json.dumps(seen,ensure_ascii=False,indent=2))
