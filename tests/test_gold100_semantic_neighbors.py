import hashlib
import json
import sys

import pytest

from tools.eval.prepare_gold100_semantic_neighbors import main


def save(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


def test_prepare_and_collect_bounded_neighbor_review(tmp_path, monkeypatch):
    ids=[f'pg100_{i:03}' for i in range(1,9)]
    save(tmp_path/'draft-manifest.json', {'pending_case_ids':ids+['pg100_072']})
    save(tmp_path/'question-lexical-novelty.json', {'rows':[{'id':i,'question':'New '+i,'nearest_historical_question':'Prior'} for i in ids]})
    monkeypatch.setattr(sys,'argv',['prepare','--draft-dir',str(tmp_path)])
    main()
    work=tmp_path/'semantic-neighbor-review'
    job=json.loads((work/'author-jobs.json').read_text())[0]
    save(work/'author-local-pro-low-results.json', {'provider':'test','model':'test','results':[{'id':job['id'],'ok':True,'prompt_sha256':hashlib.sha256(job['prompt'].encode()).hexdigest(),'response':{'reviews':[{'id':i,'verdict':'distinct','reasons':['Different request scope.']} for i in ids]}}]})
    monkeypatch.setattr(sys,'argv',['prepare','--draft-dir',str(tmp_path),'--collect'])
    main()
    output=json.loads((tmp_path/'question-semantic-review.json').read_text())
    assert output['comparison_count']==8
    assert output['global_semantic_novelty_certified'] is False
    assert output['scope']=='8new_queries_vs_lexical_nearest_only'
    with pytest.raises(FileExistsError):main()


def test_lexical_audit_rejects_changed_historical_input(tmp_path, monkeypatch):
    from tools.eval.production_gold100_question_novelty import main as lexical_main
    old=tmp_path/'history.yaml';old.write_text('question: changed',encoding='utf-8')
    save(tmp_path/'draft-manifest.json',{'exclusion_inputs':{str(old):'0'*64}})
    monkeypatch.setattr(sys,'argv',['audit','--draft-dir',str(tmp_path)])
    with pytest.raises(ValueError,match='historical_input_hash_mismatch'):lexical_main()
