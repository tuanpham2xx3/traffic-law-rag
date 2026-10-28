import hashlib
import json

import fitz
import pytest

from tools.ops.run_remaining_source_ocr_wave import build_tasks, provider_failure


def setup_sources(tmp_path):
    ledger=tmp_path/'discovery'/'source-ledger.json'; ledger.parent.mkdir()
    runs=tmp_path/'runs'; sources=[]
    for index in range(13):
        pdf=ledger.parent/'raw'/f'{index}.pdf'; pdf.parent.mkdir(exist_ok=True)
        doc=fitz.open(); doc.new_page(); doc.save(pdf); doc.close()
        sha=hashlib.sha256(pdf.read_bytes()).hexdigest()
        sources.append({'attachments':[{'relative_path':f'raw/{index}.pdf','sha256':sha}]})
        run=runs/f'run{index}'; raw=run/'raw_candidates'/f'doc{index}'; raw.mkdir(parents=True)
        (raw/'0001.json').write_text(json.dumps(dict(doc_id=f'doc{index}',page=1,text='OCR')))
        (run/'run_manifest.json').write_text(json.dumps(dict(status='complete',documents=[dict(doc_id=f'doc{index}',source_sha256=sha,pages=1,reviewed_pages=0)])))
    ledger.write_text(json.dumps(dict(physical_pdf_count=13,sources=sources)))
    unrelated=runs/'unrelated'; unrelated.mkdir(); (unrelated/'run_manifest.json').write_text(json.dumps(dict(status='complete',documents=[dict(source_sha256='unrelated')])))
    return ledger,runs


def test_exact_ledger_selection(tmp_path):
    ledger,runs=setup_sources(tmp_path)
    tasks=build_tasks(ledger,runs)
    assert len(tasks)==13
    assert {t['doc_id'] for t in tasks}=={f'doc{i}' for i in range(13)}
    assert all(t['raw_sha256'] and t['manifest_sha256'] and t['ledger_sha256'] for t in tasks)


@pytest.mark.parametrize('change',['pdf','doc','bool','missing','duplicate','escape'])
def test_bad_source_binding(tmp_path,change):
    ledger,runs=setup_sources(tmp_path); raw=runs/'run0/raw_candidates/doc0/0001.json'
    if change=='pdf': (ledger.parent/'raw/0.pdf').write_bytes(b'changed')
    elif change=='missing': raw.unlink()
    elif change=='duplicate': raw.with_name('duplicate.json').write_bytes(raw.read_bytes())
    elif change=='escape':
        data=json.loads(ledger.read_text()); data['sources'][0]['attachments'][0]['relative_path']='../outside.pdf'; ledger.write_text(json.dumps(data))
    else:
        data=json.loads(raw.read_text()); data['doc_id' if change=='doc' else 'page']='wrong' if change=='doc' else True; raw.write_text(json.dumps(data))
    with pytest.raises(ValueError): build_tasks(ledger,runs)


def test_provider_circuit_classification():
    import urllib.error
    assert provider_failure(TimeoutError())
    assert provider_failure(urllib.error.HTTPError('local',429,'',{},None))
    assert not provider_failure(ValueError('invalid protocol'))
