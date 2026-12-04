"""Read-only reconstruction verifier; no exports or manifest rewrites."""
from pathlib import Path
import json
from build_index import compute, sha, HERE, ROOT


def main():
    manifest = json.loads((HERE / 'manifest.json').read_text(encoding='utf-8'))
    assert manifest['builder_sha256'] == sha((HERE / 'build_index.py').read_bytes())
    for name, expected in manifest['outputs'].items():
        assert sha((HERE / name).read_bytes()) == expected, name
    inputs = json.loads((HERE / 'input-manifest.json').read_text(encoding='utf-8'))
    for name, expected in inputs['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    rebuilt, summary = compute()
    for name, data in rebuilt.items():
        assert data == (HERE / name).read_bytes(), name
    assert summary['rows'] == 15
    assert summary['verified_heading_page_boundaries'] == 15
    assert summary['nonempty_native_pdf_scopes'] == 9
    assert summary['existing_ocr_fallback_scopes'] == 6
    assert summary['table_fidelity_certified'] == 0
    visual_manifest = json.loads((HERE / 'visual-review-manifest.json').read_text(encoding='utf-8'))
    for name, expected in visual_manifest['files'].items():
        assert sha((HERE / name).read_bytes()) == expected, name
    visual = json.loads((HERE / 'boundary-review.json').read_text(encoding='utf-8'))
    rows = [json.loads(line) for line in (HERE / 'index.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    for instrument, receipt in visual['documents'].items():
        selected = [row for row in rows if row['source_doc'] == instrument]
        assert [row['pdf']['start_page'] for row in selected] == receipt['physical_start_pages']
        assert [row['pdf']['end_page'] for row in selected] == receipt['physical_end_pages']
        assert all(row['pdf']['sha256'] == receipt['pdf_sha256'] for row in selected)
    print('PASS:15 heading boundaries/15 selected Markdown slices;9 native/6 pinned OCR;table fidelity=0;no admission')


if __name__ == '__main__':
    main()
