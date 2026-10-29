"""Materialize source-bound drafts; independent semantic review remains required."""
import hashlib
import json
from pathlib import Path

from tools.data.amendment_question_worker import validate_case

H=Path('reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1')


def run(root,output):
    if output.exists():raise FileExistsError(output)
    from tokenizers import Tokenizer
    from tools.data.amendment_train_promotion import _verify_manifest
    load=lambda p:[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines() if x.strip()]
    plan=root/H/'source-relative-question-wave-plan-v3'
    scope=root/H/'source-relative-authoring-eligibility-v2'
    for p in (plan,scope):
        if errors:=_verify_manifest(root,p):raise ValueError(errors)
    packets=load(plan/'packets.jsonl')
    eligibility={r['canonical_family']:r for r in load(scope/'eligible-authoring-families.jsonl')}
    chunks=load(root/H/'train-chunk-revision-v2/chunks.jsonl')
    c=next(c for c in chunks if c['chunk_id']=='ND-67-2023::dieu_8::khoan_2::0056')
    p=packets[9]
    p.update(canonical_family='ND-67-2023::dieu_8',doc_id='ND-67-2023',topic='fees_finance',
             answer_unit_id=None,eligibility=eligibility['ND-67-2023::dieu_8'],
             selection_revision='reject_drug_quantity_replace_motor_premium_v1')
    p['source']={k:c.get(k) for k in ('chunk_id','source_revision_sha256','source_edition','source_md','page_start','page_end','article_path')}
    p['source'].update(passage=c['text'],passage_sha256=hashlib.sha256(c['text'].encode()).hexdigest())
    specs_path=root/'tools/data/fixtures/amendment_wave24_questions_v1.json'
    specs=json.loads(specs_path.read_text(encoding='utf-8'))
    tok_path=Path('C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json')
    tok=Tokenizer.from_file(str(tok_path));tok.enable_truncation(max_length=384,strategy='longest_first')
    result=[]
    for packet,(query,quote) in zip(packets,specs,strict=True):
        case={'id':packet['packet_id'],'query':query,'answer':None,
              'required_facts':[{'fact':quote,'quote':quote}]}
        errors,visible=validate_case(packet,case,tok)
        if errors:raise ValueError((case['id'],errors))
        bindings=eligibility[packet['canonical_family']]['accepted_source_files']
        matched=[b for b in bindings if b['sha256']==packet['source']['source_revision_sha256']]
        sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        if not matched or not any(sha(root/b['path'])==b['sha256'] and
           ' '.join(packet['source']['passage'].split()) in ' '.join((root/b['path']).read_text(encoding='utf-8').split()) for b in matched):
            raise ValueError('source_binding_failed:'+case['id'])
        result.append({'packet':packet,'case':case,'source_visible':visible,'deterministic_errors':[],
            'author':'Codex','authoring_method':'manual_source_relative_question_authoring',
            'semantic_review':'pending_independent_review','train_admitted':False})
    if len(result)!=24 or len({r['packet']['canonical_family'] for r in result})!=24:
        raise ValueError('wave_scope_failed')
    output.mkdir(parents=True)
    (output/'questions.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in result),encoding='utf-8')
    (output/'QUESTIONS.md').write_text('# Source-relative questions — independent review pending\n\n'+'\n\n'.join(
        f"{i}. {r['case']['query']}\n\nĐáp án trích nguồn: {r['case']['required_facts'][0]['quote']}" for i,r in enumerate(result,1)),encoding='utf-8')
    summary={'gate':'PASS_DETERMINISTIC_WAVE24_DRAFT','questions':24,'exact_quotes_visible':24,
        'independent_semantic_review_complete':False,'negative_review_complete':False,'train_admitted':False,
        'selection_rejected_packet':'amendment-wave-010 ND-184-2025::dieu_8 outside road-traffic domain',
        'replacement_family':'ND-67-2023::dieu_8'}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    inputs=[plan/'manifest.json',plan/'packets.jsonl',scope/'manifest.json',scope/'eligible-authoring-families.jsonl',specs_path,tok_path]
    manifest={'inputs':{str(p.resolve()):sha(p) for p in inputs},'outputs':{p.name:sha(p) for p in output.iterdir() if p.is_file()}}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__=='__main__':
    print(json.dumps(run(Path(__file__).resolve().parents[2],Path(__file__).resolve().parents[2]/H/'source-relative-question-wave24-draft-v1')))
