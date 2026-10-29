"""Materialize a Codex-authored fallback pilot with truthful reviewer provenance."""
import argparse
import hashlib
import json
from pathlib import Path

from tools.data.amendment_question_worker import validate_case

H = Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(p):
    return [json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]


def build(root, output, tokenizer_path):
    if output.exists():
        raise FileExistsError(output)
    from tokenizers import Tokenizer
    from tools.data.amendment_train_promotion import _verify_manifest
    scope = root/H/'source-relative-authoring-eligibility-v2'
    issues = _verify_manifest(root, scope)
    if issues:
        raise ValueError(issues)
    parent = root/H/'source-relative-question-pilot-v2'
    packets = rows(parent/'packets.jsonl')
    eligibility = {r['canonical_family']: r for r in rows(scope/'eligible-authoring-families.jsonl')}
    # The initial document-diversity selector picked construction insurance.
    # Replace it with the independently bound motor-insurance provision.
    chunk = next(r for r in rows(root/H/'train-chunk-revision-v2/chunks.jsonl')
                 if r['chunk_id'] == 'ND-67-2023::dieu_6::khoan_1::0040')
    packet = packets[5]
    packet.update(canonical_family='ND-67-2023::dieu_6',
                  answer_unit_id=None, topic='insurance_motor_liability',
                  selection_revision='motor_insurance_scope_repair_v1',
                  eligibility=eligibility['ND-67-2023::dieu_6'])
    packet['source'] = {key: chunk.get(key) for key in
                        ('chunk_id','source_revision_sha256','source_edition','source_md',
                         'page_start','page_end','article_path')}
    packet['source'].update(passage=chunk['text'], passage_sha256=hashlib.sha256(chunk['text'].encode()).hexdigest())
    fixture = root/'tools/data/fixtures/amendment_source_relative_questions_v1.json'
    cases = json.loads(fixture.read_text(encoding='utf-8'))
    by_id = {r['id']: r for r in cases}
    if len(by_id) != 12 or set(by_id) != {r['packet_id'] for r in packets}:
        raise ValueError('case_set_mismatch')
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.enable_truncation(max_length=384, strategy='longest_first')
    out_rows, errors = [], []
    for p in packets:
        if p['canonical_family'] not in eligibility:
            raise ValueError('family_not_eligible')
        source = p['source']
        bindings = eligibility[p['canonical_family']]['accepted_source_files']
        matched = [b for b in bindings if b['sha256'] == source['source_revision_sha256']]
        if not matched or any(sha(root/b['path']) != b['sha256'] for b in matched):
            raise ValueError('source_binding_mismatch')
        text = ' '.join(source['passage'].split())
        if not any(text in ' '.join((root/b['path']).read_text(encoding='utf-8').split()) for b in matched):
            raise ValueError('source_passage_not_contiguous')
        case = by_id[p['packet_id']]
        row_errors, visible = validate_case(p, case, tokenizer)
        if row_errors:
            errors.append({'id': case['id'], 'errors': row_errors})
        out_rows.append({'packet': p, 'case': case, 'source_visible': visible,
                         'deterministic_errors': row_errors,
                         'author_provenance': {'author':'Codex','method':'source_reading_and_manual_authoring',
                                               'fixture_sha256':sha(fixture)},
                         'semantic_review':'pending_independent_codex_review',
                         'train_admitted':False})
    if errors:
        raise ValueError(json.dumps(errors))
    output.mkdir(parents=True)
    dest = output/'questions.jsonl'
    dest.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in out_rows),encoding='utf-8')
    summary = {'gate':'PASS_DETERMINISTIC_QUESTION_DRAFT','questions':len(out_rows),
               'visible_quote_pass':len(out_rows),'semantic_review_complete':False,
               'negative_review_complete':False,'train_admitted':False,
               'author':'Codex','provider_generation_succeeded':False}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    (output/'QUESTIONS.md').write_text('# Source-relative question pilot\n\n'+'\n\n'.join(
        f"{i}. {r['case']['query']}\n\n"+'\n'.join('- '+f['fact'] for f in r['case']['required_facts'])
        for i,r in enumerate(out_rows,1)),encoding='utf-8')
    inputs=[fixture,parent/'packets.jsonl',scope/'manifest.json',tokenizer_path,
            root/H/'train-chunk-revision-v2/chunks.jsonl']
    manifest={'inputs':{str(p.resolve()):sha(p) for p in inputs},
              'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()},'train_admitted':False}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument('--output',type=Path,required=True);p.add_argument('--tokenizer',type=Path,required=True)
    a=p.parse_args();print(json.dumps(build(a.root.resolve(),a.output.resolve(),a.tokenizer.resolve())))
