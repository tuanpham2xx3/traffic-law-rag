from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent
files = ['boundary-review.json', 'manifest.json', 'verify_index.py', 'render_boundaries.py']
files.extend(path.relative_to(HERE).as_posix() for path in sorted((HERE / 'boundary-images').glob('*.png')))
data = (json.dumps({'schema': 'appendix-visual-receipt-manifest-v1', 'files': {
    name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in files
}}, indent=2) + '\n').encode('utf-8')
target = HERE / 'visual-review-manifest.json'
if target.exists() and target.read_bytes() != data:
    raise ValueError('REFUSE_OVERWRITE')
target.write_bytes(data)
print('Visual receipt linked to original immutable index manifest')
