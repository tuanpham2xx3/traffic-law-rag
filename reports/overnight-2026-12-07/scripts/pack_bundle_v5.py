import zipfile
from pathlib import Path

src = Path('reports/train431-learning-curve-v1/01-harness-preflight/bundle-v5')
dst = Path('reports/overnight-2026-12-07/colab-p5/bundle-v5.zip')
dst.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(dst, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
    for p in sorted(src.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts:
            zf.write(p, p.relative_to(src).as_posix())
print('Wrote', dst, 'size_mb=', round(dst.stat().st_size / (1024 * 1024), 2))
