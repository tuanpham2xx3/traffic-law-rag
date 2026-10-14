"""Package only reviewed temporal additions and remote-derived API hook."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
MODULES = ('temporal_release_composition', 'temporal_runtime_adapter',
           'temporal_answer_service', 'temporal_context', 'temporal_validity',
           'validity_provenance_links', 'full_channel_union')
def main():
    path = ROOT/'tmp/bounded-temporal-overlay.zip'
    with ZipFile(path,'w',ZIP_DEFLATED) as package:
        for name in MODULES:
            rel=f'traffic_rag/runtime/{name}.py'
            package.write(ROOT/rel,rel)
        package.write(ROOT/'tools/eval/tt30_transition_predicate.py','tools/eval/tt30_transition_predicate.py')
        package.write(ROOT/'tmp/bounded-live-api-app.py','traffic_rag/api/app.py')
        for rel in ('date-source-review/date-source-review-report.json', 'date-source-review/source-selection.json',
                    'relation-source-review/relation-source-review-adjudicated.json','relation-source-review/source-selection.json'):
            name='reports/validity-current-v1/'+rel
            package.write(ROOT/name,name)
    print(path)
if __name__=='__main__':
    main()
