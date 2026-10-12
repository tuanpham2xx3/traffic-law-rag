"""Repeat pinned local acceptance without calling a model or seeding Gold evidence."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, default=Path('reports/validity-current-v1/candidate-reviewed-v1/candidate-corpus.jsonl'))
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError('immutable_output_exists')
    args.output_dir.mkdir(parents=True)
    root = Path('reports/validity-current-v1')
    common = [sys.executable, '-m', 'tools.eval.benchmark_temporal_local',
        '--gold', str(root / 'temporal-gold-v2/provisional-temporal-gold.json'),
        '--baseline', 'reports/production-candidate-20261010/P4/source-corpus.jsonl',
        '--candidate', str(args.candidate),
        '--date-review-report', str(root / 'date-source-review/date-source-review-report.json'),
        '--date-review-selection', str(root / 'date-source-review/source-selection.json'),
        '--expected-date-report-sha', '42aa21fc23473747c30f6d578c4b5ab863f38ed076f608a166ce8099d02cce60',
        '--expected-date-selection-sha', '9086271f4a60fe4d5d048662e6d99de198e7685cfe492945eb1a35316d1be7cb',
        '--relation-review-report', str(root / 'relation-source-review/relation-source-review-adjudicated.json'),
        '--relation-review-selection', str(root / 'relation-source-review/source-selection.json'),
        '--expected-relation-report-sha', '76d39eef99058696b6cc5fe0132e6ff1c7150262643057061764f49ab60d019f',
        '--expected-relation-selection-sha', '40942379d7489822f9d932f61dd8c62832b90c788184fb3e71d619f6782d09da']
    for mode in ('source_provided', 'query_only'):
        subprocess.run(common + ['--mode', mode, '--output', str(args.output_dir / (mode + '.json'))], check=True)


if __name__ == '__main__':
    main()
