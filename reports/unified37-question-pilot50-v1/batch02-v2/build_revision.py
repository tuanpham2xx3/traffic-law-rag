import hashlib,json,re
from pathlib import Path
from tokenizers import Tokenizer
from tools.data.question_pilot50_gate import source_contains,validate_batch

base=Path('reports/unified37-question-pilot50-v1')
out=base/'batch02-v2'
sha=lambda b:hashlib.sha256(b).hexdigest()
old=base/'batch02/questions.jsonl'
questions=[json.loads(l) for l in old.read_text(encoding='utf-8').splitlines()]
poolpath=base/'source-pool.json'
pool=json.loads(poolpath.read_text(encoding='utf-8'))
byid={r['chunk_id']:r for r in pool['candidate_units']}
tokenizer=Tokenizer.from_file(pool['runtime_tokenizer_path'])
tokenizer.enable_truncation(max_length=384,strategy='longest_first')
bindings=[]
def sourcepath(pointer):
    path=Path(pointer)
    return path if path.is_file() else Path('data/laws/unified37/v1')/path
for q in questions:
    n=int(q['id'].rsplit('-',1)[1])
    if 29<=n<=34:
        positive=next(c for c in q['candidates'] if c['label']=='positive')
        source=byid[positive['chunk_id']]
        path=sourcepath(source['selected37_markdown_path'])
        raw=path.read_bytes();text=raw.decode('utf-8');lines=text.splitlines(keepends=True)
        start=1088 if n<=33 else 1400
        heading=''.join(lines[start:start+(2 if n<=33 else 3)]).rstrip('\r\n')
        assert ('Trung Quốc' if n<=33 else 'Lào') in heading
        proof=dict(heading_quote_exact=heading,source_mdpath=str(path),source_mdhash=sha(raw),heading_source_lines=[start+1,start+(2 if n<=33 else 3)],transformation='verified_heading_prefix')
        positive['runtime_context_binding']=proof
        positive['passage']=heading+'\n'+source['runtime_passage_proposed']
        positive['passage_sha256']=sha(positive['passage'].encode())
        if n<=33:
            q['query']=q['query'].replace('Nghị định 158/2024','Điều 44 Nghị định 158/2024 về vận tải giữa Việt Nam và Trung Quốc')
            q['required_facts'][0]['text']='Trong chế độ giấy phép vận tải giữa Việt Nam và Trung Quốc: '+q['required_facts'][0]['text']
        else:
            q['query']='Theo Điều 56 Nghị định 158/2024 về tuyến hành khách cố định Việt Nam–Lào, không đưa phương tiện vào khai thác sau bao lâu thì văn bản thông báo khai thác tuyến hết hiệu lực?'
            q['required_facts'][0]['text']='Đối với tuyến hành khách cố định Việt Nam–Lào: '+q['required_facts'][0]['text']
        q['required_facts'][0]['context_quote']=heading
    checks=[]
    for c in q['candidates']:
        enc=tokenizer.encode(q['query'],c['passage'])
        last=max(i for i,s in enumerate(enc.sequence_ids) if s==1)
        assert enc.offsets[last][1]==len(c['passage'])
        checks.append(dict(chunk_id=c['chunk_id'],pair_tokens=len(enc.ids),limit=384,token_ids_sha256=sha(json.dumps(enc.ids).encode()),positive_quote_visible=True))
    q['token_verification']=checks
    q['revision']='batch02-v2'
    positive=next(c for c in q['candidates'] if c['label']=='positive')
    r=byid[positive['chunk_id']];path=sourcepath(r['selected37_markdown_path'])
    text=path.read_bytes().decode('utf-8')
    assert source_contains(text,q['required_facts'][0]['source_quote'])
    if n in (38,41):
        clean=re.sub(r'<!--\s*tc_page:\s*\d+(?:\s+method:[^>]*?)?\s*-->',' ',text)
        binding=dict(id=q['id'],source_mdpath=str(path),source_mdhash=sha(path.read_bytes()),source_quote_sha256=sha(q['required_facts'][0]['source_quote'].encode()),transformation='remove_only_recognized_tc_page_comments_then_whitespace_normalization',legal_characters_changed=False,verified=True)
        bindings.append(binding);q['source_binding_transformation']=binding
gate=validate_batch(questions,byid,protected_families=set(pool['new_validation40_protected_families']),existing_queries=set())
dest=out/'questions.jsonl'
assert not dest.exists()
dest.write_text(''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in questions),encoding='utf-8')
receipt=dict(schema='unified37-batch02-v2-author-receipt',reviewer='Codex /root/inventory37_tables',provider_calls=0,questions=25,positive_labels=25,negative_labels=50,train_admitted=False,prior_revision_path=str(old),prior_revision_sha256=sha(old.read_bytes()),source_pool_sha256=sha(poolpath.read_bytes()),questions_sha256=sha(dest.read_bytes()),changed_scope_ids=[f'unified37-pilot50-{n:03}' for n in range(29,35)],page_comment_binding_receipts=bindings,tokenizer_sha256=sha(Path(pool['runtime_tokenizer_path']).read_bytes()),maximum_pair_tokens=max(c['pair_tokens'] for q in questions for c in q['token_verification']),gate=gate,independent_semantic_review_pending=True,test_contents_opened=False)
(out/'author-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'gate':gate,'max_pair':receipt['maximum_pair_tokens'],'questions_sha256':receipt['questions_sha256']}))
