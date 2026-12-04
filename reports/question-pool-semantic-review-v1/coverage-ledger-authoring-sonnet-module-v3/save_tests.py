import json
from pathlib import Path
p=Path('reports/question-pool-semantic-review-v1/coverage-ledger-authoring-sonnet-module-v3')
outer=json.loads((p/'raw/api-410-cf2a2f8a5ebc16e9.json').read_text(encoding='utf-8'))
assert outer['ok'] is True and outer['finish_reason']=='stop'
text=outer['response']['test_file']
text=text.replace('ROOT / "proposal-working.py"','Path(__file__).with_name("proposal-working.py")')
out=p/'test_coverage_ledger_v3.py'; out.write_text(text,encoding='utf-8',newline='\n'); print('saved',out,'bytes',out.stat().st_size)
