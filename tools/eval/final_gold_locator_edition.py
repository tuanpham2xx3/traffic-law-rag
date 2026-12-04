"""Create-only single-case Gold locator edition; never mutate original scores."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re

import yaml

CASE='gqv2_val_040_rental_driver_license_requirements'
TARGETS={
    'ND-168-2024::dieu_50::khoan_2::diem_d::0935':'ND-168-2024::dieu_50::khoan_1::diem_d::1044',
    'ND-168-2024::dieu_50::khoan_2::diem_dd::0936':'ND-168-2024::dieu_50::khoan_1::diem_dd::1045',
}
PINS={
    'evals/gold/dev.yaml':'881fa38cdbb55bbd3c7a45e1d3c9ac44b1ee1bfdbc31781c10641b2f55a82cea',
    'evals/gold/validation.yaml':'b90b91c48b3206313dca432e8f1b9c180899632b1991696454671eff6df2f528',
    'frontend/e2e/fixtures/live-gold-cases.expanded-v83.json':'edf5ee7722d1ec14accf4197b689961ee53cc2adff288f542a2898fa4e3465c9',
    'reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl':'f32e3c3adb2ae04fbc9654bfcc18ca7d952cde4a0054d99b00e4ab34aed63a9e',
    'reports/final-acceptance/E2/source-identity-gap-audit-v1.md':'9e2647f9b5bbfeec1ce5d4d458fcef6d213965a01bf0c912e0131371d5f6d15c',
    'data/laws/raw/LAW-TTATGTDB-2024_bundle/ND-168-2024.pdf':'7bb11b939d162499ab404aa41a940cce05dbf071d9cbae7a8898b00d4b4a48bd',
}
TEXT_PINS={
    list(TARGETS.values())[0]:'01598c94e7004aec9b35faf7cc96f4767426a72bf4ebc526b0407d6a2f4ebba8',
    list(TARGETS.values())[1]:'c27cafb08c658cb21c948df9f8f29a08364173fdbd09dca3a57c1aaecd98716a',
}


def sha(data):return hashlib.sha256(data).hexdigest()


def cases(document):
    return document['questions'] if 'questions' in document else document['cases']


def correction(validation_bytes):
    text=validation_bytes.decode('utf-8')
    pattern=r'(?m)^- id: '+re.escape(CASE)+r'\r?\n[\s\S]*?(?=^- id: |\Z)'
    matches=list(re.finditer(pattern,text))
    if len(matches)!=1:raise ValueError('unique_target_case_required')
    match=matches[0];block=match.group()
    for old,new in TARGETS.items():
        if block.count(old)!=3:raise ValueError('expected_three_references_per_locator')
        block=block.replace(old,new)
    result=(text[:match.start()]+block+text[match.end():]).encode('utf-8')
    original=yaml.safe_load(validation_bytes);candidate=yaml.safe_load(result)
    expected=copy.deepcopy(original)
    target=next(c for c in cases(expected) if c['id']==CASE)
    target['relevant_chunk_ids']=[TARGETS[x] for x in target['relevant_chunk_ids']]
    target['expected_citations']=[TARGETS[x] for x in target['expected_citations']]
    for fact in target['required_facts']:
        fact['supported_by']=[TARGETS[x] for x in fact['supported_by']]
    if candidate!=expected:raise ValueError('non_locator_change')
    return result


def generate(root,destination):
    if destination.exists():raise ValueError('immutable_edition_exists')
    inputs={}
    for name,pin in PINS.items():
        p=root/name
        if p.is_symlink() or sha(p.read_bytes())!=pin:raise ValueError('input_hash_drift:'+name)
        inputs[name]=p.read_bytes()
    validation=correction(inputs['evals/gold/validation.yaml'])
    corpus={r['chunk_id']:r for r in (json.loads(line) for line in inputs['reports/v83-quality-improvement/production-corpus/corpus_v1_chunks.jsonl'].decode('utf-8').splitlines())}
    records=[]
    for cid,pin in TEXT_PINS.items():
        r=corpus[cid]
        if sha(r['text'].encode('utf-8'))!=pin or (r['page_start'],r['page_end'])!=(103,104):
            raise ValueError('source_attestation_drift')
        records.append({'chunk_id':cid,'record_sha256':sha(json.dumps(r,ensure_ascii=False,sort_keys=True).encode()),
            'text_sha256':pin,'page_start':103,'page_end':104,'article_path':r['article_path'],
            'heading_chain':r['heading_chain'],'exact_source_text':r['text']})
    outputs={'dev.yaml':inputs['evals/gold/dev.yaml'],'validation.yaml':validation,
        'live-gold-cases.expanded-v83.locator-edition-v1.json':inputs['frontend/e2e/fixtures/live-gold-cases.expanded-v83.json']}
    manifest={'version':'gold-single-locator-edition-v1','candidate_only':True,'promoted':False,
        'original_fresh_scores_unchanged':True,'global_alias_created':False,'case_id':CASE,
        'target_changes':[{'old':a,'new':b} for a,b in TARGETS.items()],
        'changed_fields':['validation:'+CASE+':relevant_chunk_ids','validation:'+CASE+':expected_citations','validation:'+CASE+':required_facts[].supported_by'],
        'question_facts_answers_ids_splits_unchanged':True,
        'fixture_policy':'Original90 fixture contains only questions/context metadata, no citation targets; copied byte-identically into this edition.',
        'source_attestations':records,'input_pins':PINS,
        'generator_sha256':sha(Path(__file__).read_bytes()),
        'output_pins':{n:sha(b) for n,b in outputs.items()},
        'evidence':'Pinned prior source audit visually checked original111-page PDF physical pages103/104, placing points d/dd in article50 clause1, before clause2 authority.',
        'reviewer_limitations':['This generator verifies pinned source identity and only-six-reference byte edits; it is not a new independent PDF visual review.',
            'Inherited source_provenance, review, case_version and draft_checksum fields are historical original metadata, not new approval or a fresh candidate checksum; this edition manifest is authoritative for new hashes and pending status.',
            'Prior visual attestation is reused explicitly. Current validity at the question as-of date and corpus-wide OCR accuracy are not certified.',
            'Retain misleading historical case ID to preserve provenance. No clause2-to-clause1 canonical alias is installed.',
            'New benchmark edition must be reported separately; never rewrite frozen historical metrics.']}
    destination.mkdir(parents=True)
    for name,data in outputs.items():
        with (destination/name).open('xb') as f:f.write(data)
    with (destination/'manifest.json').open('x',encoding='utf-8') as f:json.dump(manifest,f,ensure_ascii=False,indent=2)
    return {'destination':str(destination),'file_count':4,'manifest_sha256':sha((destination/'manifest.json').read_bytes()),'output_pins':manifest['output_pins']}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path.cwd())
    p.add_argument('--destination',type=Path,default=Path('reports/final-acceptance-next-v1/gold'))
    args=p.parse_args()
    print(json.dumps(generate(args.root,args.destination),ensure_ascii=False))
