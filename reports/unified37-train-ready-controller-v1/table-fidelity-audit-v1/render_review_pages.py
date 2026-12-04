from pathlib import Path
import json
import fitz

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
INDEX = ROOT / 'reports/unified37-train-ready-controller-v1/appendix-payload-index-v1/index.jsonl'


def main():
    rows = [json.loads(x) for x in INDEX.read_text(encoding='utf-8').splitlines() if x.strip()]
    chosen = {'TT-17-2026-BXD': [12,13,35,36], 'TT-19-2026-BXD': [15,16]}
    folder = HERE / 'review-pages'
    folder.mkdir(parents=True, exist_ok=True)
    for instrument, pages in chosen.items():
        row = next(x for x in rows if x['source_doc'] == instrument)
        doc = fitz.open(ROOT / row['pdf']['path'])
        for number in pages:
            target = folder / f'{instrument}-p{number:04}.png'
            doc[number-1].get_pixmap(matrix=fitz.Matrix(1.4,1.4)).save(target)
    print('Rendered six full source pages for bounded visual structural review')


if __name__ == '__main__':
    main()
