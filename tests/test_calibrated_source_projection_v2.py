"""Native projection and safe child creation; all writes use temporary campaigns."""
from copy import deepcopy
import hashlib
import importlib
import json

import pytest

from tests.test_calibrated_evidence_trial_v2 import campaign_v2


def raw_source():
    return dict(chunk_id='doc-1', doc_id='DOC', official_symbol='LAW',
                text='Full native source.', heading_chain=['Chapter I'],
                article_path={'chapter': 'I', 'section': '1'}, page_start=2, page_end=3,
                enriched_text='Other representation', content_hash='sha256:'+'a'*64,
                topics=['traffic'], source_md='doc.md', extract_method='ocr')


def projection():
    spec = importlib.util.find_spec('tools.eval.calibrated_source_projection_v2')
    assert spec is not None, 'native source projection implementation is missing'
    return importlib.import_module(spec.name).project_native_source


def test_raw_metadata_projects_exact_native_schema_without_mutating_source():
    source = raw_source(); before = deepcopy(source)
    native = projection()(source)
    assert set(native) == {'chunk_id', 'doc_id', 'official_symbol', 'text',
                           'heading_chain', 'article_path', 'source_pages', 'source_pdf', 'sha256'}
    assert native['source_pages'] == [2, 3]
    assert native['source_pdf'] is None
    assert native['text'] == 'Full native source.'
    assert native['article_path'] == {'chapter': 'I', 'section': '1'}
    assert native['sha256'] == hashlib.sha256(b'Full native source.').hexdigest()
    assert source == before


@pytest.mark.parametrize('changes', [dict(page_start=None), dict(page_end=1),
    dict(page_start=True), dict(page_end=1004), dict(article_path=None),
    dict(heading_chain=None), dict(text=''), dict(sha256='a'*64)])
def test_missing_locator_or_tampered_source_is_rejected(changes):
    source = raw_source(); source.update(changes)
    with pytest.raises(ValueError): projection()(source)


def test_native_digest_is_verified_and_projection_is_idempotent():
    native = projection()(raw_source())
    assert projection()(native) == native
    native['text'] += 'tampered'
    with pytest.raises(ValueError): projection()(native)


def test_unselected_prelude_metadata_remains_protocol_valid_without_guessed_headings():
    source = raw_source(); source.update(heading_chain=[], article_path={'article': None})
    native = projection()(source)
    assert native['heading_chain'] == []
    assert native['article_path'] == {'article': None}


@pytest.mark.parametrize('field', ['page_start', 'page_end', 'article_path', 'heading_chain'])
def test_missing_required_locator_metadata_is_not_invented(field):
    source = raw_source(); del source[field]
    with pytest.raises(ValueError): projection()(source)


def creator():
    spec = importlib.util.find_spec('tools.eval.create_exploratory_revision_v2')
    assert spec is not None, 'safe child revision implementation is missing'
    return importlib.import_module(spec.name).create_exploratory_revision


def rewrite_corpus_fixture(root, transform):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    base = root/'revisions/r1'
    path = base/'source/corpus.jsonl'
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    transform(rows)
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows), encoding='utf8')
    pin = hashlib.sha256(path.read_bytes()).hexdigest()
    protocol = json.loads((base/'protocol.json').read_text())
    protocol['corpus_sha256'] = pin
    protocol['hashes']['protocol_sha256'] = trial._hash({k: v for k, v in protocol.items()
        if k != 'hashes'} | {'hashes': {k: v for k, v in protocol['hashes'].items() if k != 'protocol_sha256'}})
    (base/'protocol.json').write_text(json.dumps(protocol))
    for split in ('calibration', 'heldout'):
        side_path = base/f'sidecars/{split}.json'
        sidecars = json.loads(side_path.read_text())
        for sidecar in sidecars.values(): sidecar['corpus_sha256'] = pin
        side_path.write_text(json.dumps(sidecars))
    identity = json.loads((root/'campaign.json').read_text())
    identity.update(corpus_sha256=pin, protocol_sha256=hashlib.sha256((base/'protocol.json').read_bytes()).hexdigest())
    (root/'campaign.json').write_text(json.dumps(identity))
    manifest = json.loads((base/'manifest.json').read_text())
    manifest['campaign_identity_sha256'] = trial._hash(identity)
    manifest['file_sha256'] = {name: hashlib.sha256((base/name).read_bytes()).hexdigest()
                               for name in manifest['file_sha256']}
    manifest['manifest_sha256'] = trial._manifest_hash(manifest)
    (base/'manifest.json').write_text(json.dumps(manifest))


def test_unselected_table_without_symbol_does_not_block_required_source_map(campaign_v2):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    def append_table(rows):
        table = deepcopy(rows[0]); table.update(chunk_id='unselected-table', official_symbol=None,
                                               heading_chain=[], article_path={'article': None})
        rows.append(table)
    rewrite_corpus_fixture(campaign_v2, append_table)
    loaded = trial.load_revision(campaign_v2, 'r1', 'calibration')
    assert 'unselected-table' not in loaded['corpus_by_id']
    assert len(loaded['corpus_by_id']) == 48


def test_selected_source_without_symbol_is_rejected(campaign_v2):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    from traffic_rag.runtime.semantic_coverage import CoverageContractError
    rewrite_corpus_fixture(campaign_v2, lambda rows: rows[0].update(official_symbol=None))
    with pytest.raises(CoverageContractError, match='source_projection'):
        trial.load_revision(campaign_v2, 'r1', 'calibration')


@pytest.mark.parametrize('bad_row', ['duplicate', 'tampered'])
def test_unselected_corpus_identity_and_hash_are_still_checked(campaign_v2, bad_row):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    from traffic_rag.runtime.semantic_coverage import CoverageContractError
    def append_bad(rows):
        row = deepcopy(rows[-1])
        if bad_row == 'tampered': row.update(chunk_id='unselected-tampered', text='tampered')
        rows.append(row)
    rewrite_corpus_fixture(campaign_v2, append_bad)
    with pytest.raises(CoverageContractError, match='source_hash|corpus_identity'):
        trial.load_revision(campaign_v2, 'r1', 'calibration')


def test_child_preserves_artifact_bytes_and_existing_ledger(campaign_v2):
    from tools.eval import calibrated_evidence_trial_v2 as trial
    trial.load_revision(campaign_v2, 'r1', 'calibration')
    parent = campaign_v2/'revisions/r1'
    manifest = json.loads((parent/'manifest.json').read_text())
    original = {name: (parent/name).read_bytes() for name in manifest['file_sha256']}
    campaign_bytes = (campaign_v2/'campaign.json').read_bytes()
    ledger_bytes = (campaign_v2/'attempts-v2.sqlite3').read_bytes()
    child = creator()(campaign_v2, parent_revision_id='r1')
    assert child['revision_id'] == 'ai-only-native-v2'
    assert child['parent_revision_id'] == 'r1'
    assert child['file_sha256'] == manifest['file_sha256']
    assert child['campaign_id'] == manifest['campaign_id']
    assert child['config']['ai_only'] is True
    assert child['config']['dispatch_eligible'] is False
    assert child['config']['formal'] is False
    assert (campaign_v2/'campaign.json').read_bytes() == campaign_bytes
    assert (campaign_v2/'attempts-v2.sqlite3').read_bytes() == ledger_bytes
    for name, raw in original.items():
        assert (parent/name).read_bytes() == raw
        assert (campaign_v2/'revisions/ai-only-native-v2'/name).read_bytes() == raw
    assert trial.load_revision(campaign_v2, child['revision_id'], 'heldout')['cases']
    with pytest.raises(FileExistsError): creator()(campaign_v2, parent_revision_id='r1')


def test_child_requires_existing_bound_campaign_without_creating_ledger(campaign_v2):
    assert not (campaign_v2/'attempts-v2.sqlite3').exists()
    with pytest.raises(ValueError): creator()(campaign_v2, parent_revision_id='r1')
    assert not (campaign_v2/'attempts-v2.sqlite3').exists()
    assert not (campaign_v2/'revisions/ai-only-native-v2').exists()
