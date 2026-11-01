"""Materialize the immutable 37-file source edition, without legal promotion."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

from pypdf import PdfReader


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def materialize_sources(discovery: dict, output: Path) -> dict:
    """Validate all inputs before copying; refuse any existing edition directory.

    Registry paths are relative to output. Original absolute paths, source hashes,
    physical part IDs and local page metadata remain explicit. The manifest names
    only this function's outputs; later relation/table artifacts cannot change it.
    """
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    rows = discovery.get('rows', [])
    if len(rows) != 37:
        raise ValueError('Expected exactly 37 Markdown source rows')
    ids: set[str] = set()
    instruments: dict[str, list[str]] = {}
    pdfs: dict[str, Path] = {}
    sources = []
    markdown_inputs = []
    page_cache = {}
    for row in rows:
        doc_id = row['doc_id']
        if not isinstance(doc_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', doc_id):
            raise ValueError('Unsafe or missing source ID')
        if doc_id in ids:
            raise ValueError(f'Duplicate source/destination: {doc_id}')
        ids.add(doc_id)
        match = re.search(r'-(P\d+|PART\d+)$', doc_id)
        canonical = re.sub(r'-(?:P\d+|PART\d+)$', '', doc_id)
        part = match.group(1) if match else None
        if row.get('canonical_instrument_id') != canonical or row.get('part_id') != part:
            raise ValueError(f'Inconsistent instrument/part identity: {doc_id}')
        instruments.setdefault(canonical, []).append(doc_id)
        md = Path(row['markdown_path'])
        if not md.is_file():
            raise FileNotFoundError(md)
        if _hash(md) != row['markdown_sha256']:
            raise ValueError(f'Markdown hash mismatch: {doc_id}')
        markdown_inputs.append(md)
        bindings = row.get('source_pdf_bindings') or []
        if not bindings:
            raise ValueError(f'Missing PDF binding: {doc_id}')
        copied_bindings = []
        for binding in bindings:
            pdf = Path(binding['path'])
            if not pdf.is_file():
                raise FileNotFoundError(pdf)
            digest = _hash(pdf)
            if digest != binding['sha256']:
                raise ValueError(f'PDF hash mismatch: {doc_id}')
            declared = row.get('source_pdf_declared_sha256')
            if declared and declared != digest:
                raise ValueError(f'PDF differs from declared source hash: {doc_id}')
            if digest not in page_cache:
                page_cache[digest] = len(PdfReader(str(pdf)).pages)
            count = page_cache[digest]
            if type(binding.get('page_count')) is not int or binding['page_count'] != count:
                raise ValueError(f'PDF page count mismatch: {doc_id}')
            marker = row.get('markdown_page_markers', {})
            if marker.get('minimum') is not None and not (1 <= marker['minimum'] <= marker['maximum'] <= count):
                raise ValueError(f'Invalid part-local page range: {doc_id}')
            pdfs.setdefault(digest, pdf)
            copied_bindings.append({**binding, 'original_path': binding['path'],
                                    'path': f'sources/pdfs/{digest}.pdf',
                                    'part_id': part, 'page_coordinate_system': 'physical_pdf_part_local'})
        sources.append({
            **{k: v for k, v in row.items() if k not in ('markdown_path', 'source_pdf_bindings')},
            'source_id': doc_id, 'instrument_id': canonical,
            'original_markdown_path': row['markdown_path'],
            'markdown_path': f'sources/markdown/{doc_id}.md',
            'pdf_bindings': copied_bindings,
            'source_approval': 'not assessed', 'current_legal_validity': 'not assessed',
            'train_admission': 'not assessed',
        })
    if len(instruments) != 33:
        raise ValueError('Expected exactly 33 canonical instruments')
    documents = [{'instrument_id': instrument, 'source_ids': members,
                  'source_approval': 'not assessed', 'current_legal_validity': 'not assessed'}
                 for instrument, members in sorted(instruments.items())]
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f'.{output.name}-sources-', dir=output.parent))
    try:
        files = []

        def record(relative: str, kind: str) -> None:
            path = staging / relative
            files.append({'path': relative, 'sha256': _hash(path),
                          'size_bytes': path.stat().st_size, 'kind': kind})

        for md, source in zip(markdown_inputs, sources):
            relative = source['markdown_path']
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(md, target)
            if _hash(target) != source['markdown_sha256']:
                raise ValueError(f'Source changed during copy: {md}')
            record(relative, 'markdown_source')
        for digest, pdf in sorted(pdfs.items()):
            relative = f'sources/pdfs/{digest}.pdf'
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pdf, target)
            if _hash(target) != digest:
                raise ValueError(f'Source changed during copy: {pdf}')
            record(relative, 'pdf_source')
        for filename, records in [('sources.jsonl', sources), ('documents.jsonl', documents)]:
            (staging / filename).write_text(''.join(_json(r) + '\n' for r in records), encoding='utf-8')
            record(filename, 'registry')
        receipt = {'schema': 'unified37-source-manifest-v1', 'markdown_count': len(sources),
                   'instrument_count': len(documents), 'pdf_count': len(pdfs),
                   'provider_calls': 0, 'source_approval': 'not assessed',
                   'current_legal_validity': 'not assessed',
                   'discovery_sha256': hashlib.sha256(_json(discovery).encode('utf-8')).hexdigest(),
                   'discovery_hash_serialization': 'UTF-8 JSON, sort_keys=true, ensure_ascii=false, default separators, no final newline',
                   'files': sorted(files, key=lambda x: x['path'])}
        (staging / 'source-manifest.json').write_text(_json(receipt) + '\n', encoding='utf-8')
        # Windows rename fails if output was created concurrently; no overwrite.
        staging.rename(output)
        return receipt
    except BaseException:
        shutil.rmtree(staging)
        raise
