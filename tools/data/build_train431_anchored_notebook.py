"""Build a self-contained anchoring launcher using the already shared bundle."""
import ast
import json
import hashlib
from pathlib import Path

from tools.data.build_train431_download_notebook import build


def main():
    notebook = build('1vcp8ccryunZg4FeSyWCBe64ATUHLnLWe',
        'c23eb092b362d53140c8d98481f3dea2723fdb572f88325dba61f77da37f668a')
    runner = Path('tools/eval/train431_anchored.py').read_text(encoding='utf-8')
    notebook['cells'][0]['source'] = ['# TRAIN431 anchored S431 — bounded experiment\n',
        'Select T4/L4/A100 and Run all. Two epochs, one configuration. Keep runtime active after completion.\n']
    code = f'''ANCHORED = OUTDIR / 'train431_anchored.py'
ANCHORED.write_text({runner!r}, encoding='utf-8')
RUNS = OUTDIR / 'anchored-runs'
subprocess.run([sys.executable, str(ANCHORED), '--bundle', str(BUNDLE), '--output', str(RUNS)], check=True)
print((RUNS / 'selection.json').read_text())
'''
    notebook['cells'][3]['source'] = code.splitlines(True)
    notebook['cells'][4]['source'] = '''# Print decision before any browser download, which may hang in Colab.
print((RUNS / 'selection.json').read_text())
REPORTS = OUTDIR / 'download-reports'
REPORTS.mkdir(exist_ok=False)
for source in OUTDIR.rglob('*.json'):
    if REPORTS in source.parents or 'checkpoint' in source.parts:
        continue
    target = REPORTS / source.relative_to(OUTDIR)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
report_zip = shutil.make_archive(str(OUTDIR / 'anchored-reports'), 'zip', REPORTS)
print('Reports:', report_zip)
print('Checkpoints:', RUNS)
print('Keep this runtime active. Download reports from the Files panel when convenient.')
'''.splitlines(True)
    for cell in notebook['cells']:
        if cell['cell_type'] == 'code':
            ast.parse(''.join(cell['source']))
    target = Path('reports/train431-learning-curve-v1/anchoring-v1/TRAIN431_Anchored.ipynb')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(notebook, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    from tools.eval.train431_anchored import CONFIG
    contract = dict(schema='train431-anchoring-handoff-v1', config=CONFIG,
        runner_sha256=hashlib.sha256(runner.encode('utf-8')).hexdigest(),
        notebook_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        bundle_manifest_sha256='2aa09b3e92d0010551c5b0eac52740e54819bba96eb730bc58c4ed7a3033c23a',
        objective='BCE + 0.1 * MSE(student_logit, frozen_base_logit)',
        teacher_inputs='S431 TRAIN pairs only', maximum_epochs=2,
        locked_test_read=False, optimizer_steps=0, status='NEEDS_USER_COLAB_RUN')
    (target.parent/'contract.json').write_text(json.dumps(contract, indent=2)+'\n', encoding='utf-8')
    print(target)


if __name__ == '__main__':
    main()
