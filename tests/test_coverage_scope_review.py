import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.data import coverage_scope_review as stage


class ScopeReviewTests(unittest.TestCase):
    def test_booleans_and_defect_required(self):
        good={'id':'q','supported':True,'complete_scope':True,'reason':'Source matches narrow query','defect':'none'}
        self.assertTrue(stage.valid_verdict(good,'q'))
        self.assertFalse(stage.valid_verdict(dict(good,supported='false'),'q'))
        self.assertFalse(stage.valid_verdict(dict(good,defect=''),'q'))
        self.assertFalse(stage.valid_verdict(dict(good,id='other'),'q'))

    def test_changed_positive_cannot_reuse_judgment(self):
        with self.assertRaises(ValueError):stage.validate_inputs({'fixed':{},'positive_hashes':{'q':'old'}},{},{'q':'new'})
        stage.validate_inputs({'fixed':{},'positive_hashes':{'q':'old'}},{},{'q':'old','r':'new'})

    def test_mock_scope_reject_and_raw_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);root.mkdir(exist_ok=True)
            positive={'id':'q','query':'Những loại đường nào thu phí?','answer':'Đường đầu tư công.',
                'required_facts':[{'fact':'Đường đầu tư công thu phí.','quote':'Đường đầu tư công thu phí.'}],
                'passage':'Đường đầu tư công thu phí.','positive_chunk_id':'D::dieu_1::diem_a::1','source_group':'D::dieu_1'}
            corpus=[{'chunk_id':positive['positive_chunk_id'],'text':positive['passage']},
                {'chunk_id':'D::dieu_1::diem_b::2','text':'Đường đầu tư khác chuyển giao cho Nhà nước cũng thu phí.'}]
            cp=root/'corpus.jsonl';cp.write_text(''.join(json.dumps(c)+'\n' for c in corpus))
            (root/'positives-new.jsonl').write_text(json.dumps(positive)+'\n')
            def request(prompt,*args):
                packets=json.loads(prompt[len(stage.PROMPT):]);self.assertIn('sibling_context',packets[0])
                raw=root/'raw'/'scope.json';raw.parent.mkdir(exist_ok=True)
                verdict={'id':'q','supported':True,'complete_scope':False,'reason':'Other sibling road types omitted','defect':'enumeration_incomplete'}
                raw.write_text(json.dumps({'ok':True,'model':stage.MODEL,'response':{'reviews':[verdict]}}))
                raw.with_suffix('.request.json').write_text(json.dumps({'model':stage.MODEL,'prompt':prompt,'prompt_sha256':stage.textsha(prompt)}))
                return json.loads(raw.read_text()),{'raw':'raw/scope.json','prompt_sha256':stage.textsha(prompt),'model_requested':stage.MODEL}
            with patch.object(stage,'CORPUS',cp),patch.object(stage.campaign,'request',side_effect=request),patch.object(stage,'runtime_text_function',return_value=lambda c:c['text']):
                result=stage.run(root)
                self.assertEqual(result['excluded'],1)
                errors,reviews=stage.verify_scope(root);self.assertEqual(errors,[]);self.assertFalse(reviews['q']['admitted'])
                with patch.object(stage.campaign,'request',side_effect=AssertionError('No API replay on resume')):
                    self.assertEqual(stage.run(root)['excluded'],1)
                raw=root/'raw/scope.json';raw.write_text(raw.read_text().replace('enumeration_incomplete','changed'))
                self.assertTrue(stage.verify_scope(root)[0])
