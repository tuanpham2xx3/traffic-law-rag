import copy
import hashlib
import json
from pathlib import Path

import pytest
from pypdf import PdfWriter

from tools.data.unified37_sources import materialize_sources


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def discovery(tmp_path):
    pdf = tmp_path / 'original.pdf'
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(str(pdf))
    rows = []
    ids = [f'DOC-{i}' for i in range(29)] + [f'MULTI-{i}-P{j}' for i in range(4) for j in (1, 2)]
    for doc in ids:
        md = tmp_path / (doc + '.md')
        md.write_bytes(('---\ndoc_id: ' + doc + '\n---\n<!-- tc_page: 1 -->\n').encode())
        canonical = doc.rsplit('-P', 1)[0] if '-P' in doc else doc
        rows.append({'markdown_path': str(md), 'markdown_sha256': digest(md), 'doc_id': doc,
                     'doc_id_derived_from_filename': False, 'canonical_instrument_id': canonical,
                     'part_id': doc.rsplit('-', 1)[-1] if '-P' in doc else None,
                     'source_pdf_pointer': str(pdf), 'source_pdf_declared_sha256': digest(pdf),
                     'source_pdf_bindings': [{'path': str(pdf), 'sha256': digest(pdf), 'page_count': 1}],
                     'markdown_page_markers': {'count': 1, 'minimum': 1, 'maximum': 1,
                                              'numbering': 'part-local'},
                     'frontmatter_page_metadata': {'source_page_range': '1-1'}})
    return {'rows': rows, 'summary': {'markdown_files': 37, 'canonical_instruments': 33}}


def test_copies_37_sources_33_instruments_dedups_pdf_and_preserves_coordinates(discovery, tmp_path):
    output = tmp_path / 'edition'
    receipt = materialize_sources(discovery, output)
    assert receipt['markdown_count'] == 37
    assert receipt['instrument_count'] == 33
    assert receipt['pdf_count'] == 1
    sources = [json.loads(x) for x in (output / 'sources.jsonl').read_text().splitlines()]
    documents = [json.loads(x) for x in (output / 'documents.jsonl').read_text().splitlines()]
    assert len(documents) == 33
    assert next(d for d in documents if d['instrument_id'] == 'MULTI-0')['source_ids'] == ['MULTI-0-P1', 'MULTI-0-P2']
    for original, copied in zip(discovery['rows'], sources):
        assert (output / copied['markdown_path']).read_bytes() == Path(original['markdown_path']).read_bytes()
        assert copied['markdown_page_markers'] == original['markdown_page_markers']
        assert copied['part_id'] == original['part_id']
        assert copied['original_markdown_path'] == original['markdown_path']
        assert copied['pdf_bindings'][0]['page_count'] == 1
    manifest = json.loads((output / 'source-manifest.json').read_text())
    assert len(manifest['files']) == 40  # 37 markdown + one PDF + two registries
    for entry in manifest['files']:
        assert digest(output / entry['path']) == entry['sha256']


@pytest.mark.parametrize('failure', ['count', 'alias', 'duplicate', 'changed_md', 'missing_pdf', 'changed_pdf', 'page_count'])
def test_rejects_invalid_inputs_before_creating_output(discovery, tmp_path, failure):
    data = copy.deepcopy(discovery)
    row = data['rows'][0]
    if failure == 'count':
        data['rows'].pop()
    elif failure == 'alias':
        row['canonical_instrument_id'] = 'WRONG'
    elif failure == 'duplicate':
        data['rows'][1]['doc_id'] = row['doc_id']
        data['rows'][1]['canonical_instrument_id'] = row['canonical_instrument_id']
    elif failure == 'changed_md':
        Path(row['markdown_path']).write_bytes(b'changed')
    elif failure == 'missing_pdf':
        row['source_pdf_bindings'][0]['path'] = str(tmp_path / 'absent.pdf')
    elif failure == 'changed_pdf':
        row['source_pdf_bindings'][0]['sha256'] = '0' * 64
    else:
        row['source_pdf_bindings'][0]['page_count'] = 2
    output = tmp_path / 'edition'
    with pytest.raises((ValueError, FileNotFoundError)):
        materialize_sources(data, output)
    assert not output.exists()


def test_refuses_existing_output_without_mutation(discovery, tmp_path):
    output = tmp_path / 'edition'
    output.mkdir()
    marker = output / 'keep.txt'
    marker.write_bytes(b'immutable')
    with pytest.raises(FileExistsError):
        materialize_sources(discovery, output)
    assert list(output.iterdir()) == [marker]
    assert marker.read_bytes() == b'immutable'


def test_part_alias_normalization_accepts_partn(discovery, tmp_path):
    for row in discovery['rows']:
        if row['part_id']:
            row['doc_id'] = row['doc_id'].replace('-P', '-PART')
            row['part_id'] = row['part_id'].replace('P', 'PART')
    receipt = materialize_sources(discovery, tmp_path / 'edition')
    assert receipt['instrument_count'] == 33
