"""Build standalone Colab launcher; never modify the pinned bundle."""
import argparse
import ast
import json
from pathlib import Path


def build(file_id: str, archive_hash: str) -> dict:
    cells = []

    def add(kind: str, text: str) -> None:
        cell = {"cell_type": kind, "metadata": {}, "source": text.splitlines(True)}
        if kind == "code":
            ast.parse(text)
            cell.update(execution_count=None, outputs=[])
        cells.append(cell)

    add("markdown", "# TRAIN431 — direct download bridge\nSelect T4/L4, then Run all. No Drive mount required. Outputs remain in /content until downloaded; download them before ending the runtime. Each run has a unique directory.\n")
    add("code", f'''from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, subprocess, sys, zipfile, shutil
subprocess.run([sys.executable, '-m', 'pip', 'install', 'gdown==5.2.0'], check=True)
import gdown
ARCHIVE = Path('/content/train431-bundle-v5.zip')
EXPECTED = {archive_hash!r}
if not ARCHIVE.exists() or hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != EXPECTED:
    gdown.download(id={file_id!r}, output=str(ARCHIVE), quiet=False)
assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == EXPECTED, 'Archive integrity failed'
BUNDLE = Path('/content/train431-bundle-v5')
BUNDLE.mkdir(exist_ok=True)
with zipfile.ZipFile(ARCHIVE) as archive:
    for item in archive.infolist():
        target = (BUNDLE / item.filename).resolve()
        assert target.is_relative_to(BUNDLE.resolve()), 'Unsafe archive path'
    archive.extractall(BUNDLE)
RUNNER = BUNDLE / 'train431_learning_curve.py'
assert RUNNER.is_file()
RUN_ID = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
OUTDIR = Path('/content/train431-results') / RUN_ID
OUTDIR.mkdir(parents=True, exist_ok=False)
print('Output directory:', OUTDIR)
''')
    add("code", '''subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(BUNDLE / 'requirements.txt')], check=True)
subprocess.run([sys.executable, '-c', "import torch; assert torch.cuda.is_available(), 'Select GPU T4/L4'; print(torch.cuda.get_device_name(0))"], check=True)
def run(action, output, runs_dir=None):
    command = [sys.executable, str(RUNNER), '--bundle', str(BUNDLE), '--output', str(output), '--action', action]
    if runs_dir is not None:
        command.extend(['--runs-dir', str(runs_dir)])
    subprocess.run(command, check=True)
run('cpu-fixture', OUTDIR / 'cpu-fixture.json')
run('gpu-preflight', OUTDIR / 'gpu-preflight.json')
gpu = json.loads((OUTDIR / 'gpu-preflight.json').read_text())
assert gpu['gate'] == 'PASS_COLAB_GPU_PREFLIGHT'
assert gpu['optimizer_steps'] == 0
''')
    add("code", '''assert json.loads((OUTDIR / 'gpu-preflight.json').read_text())['gate'] == 'PASS_COLAB_GPU_PREFLIGHT'
RUNS = OUTDIR / 'training-runs'
run('train-all', RUNS)
assert (RUNS / 'runs.json').is_file()
run('select-validation', OUTDIR / 'selection.json', RUNS)
print((OUTDIR / 'selection.json').read_text())
''')
    add("code", '''from google.colab import files
# Small report archive downloads first; model files remain separately accessible.
REPORTS = OUTDIR / 'download-reports'
REPORTS.mkdir(exist_ok=False)
for source in OUTDIR.rglob('*.json'):
    if REPORTS in source.parents:
        continue
    target = REPORTS / source.relative_to(OUTDIR)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
report_zip = shutil.make_archive(str(OUTDIR / 'train431-reports'), 'zip', REPORTS)
files.download(report_zip)
print('Keep this runtime active until reports are checked and selected model is retrieved.')
print('All checkpoints:', RUNS)
''')
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "accelerator": "GPU"}, "nbformat": 4, "nbformat_minor": 5}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--file-id', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(build(args.file_id, args.sha256), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('PASS: notebook cells parse; bundle unchanged:', args.output)
