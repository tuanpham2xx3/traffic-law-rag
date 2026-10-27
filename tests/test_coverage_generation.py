import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tokenizers import Tokenizer

from tools.data.coverage_expansion import (
    extract_unique, merge_slot_manifest, validate_case, validate_judgment, validate_source_slot, author_packet,
)
from tools.data.repair_reranker_dataset import TOKENIZER
from tools.data import coverage_expansion as module


class GenerationContractTests(unittest.TestCase):
    def fixture(self):
        slot={'slot_id':'cov_1','atom_ids':['a1'],'source_id':'d::1','source_group':'g',
              'doc_id':'d','runtime_passage':'Kiểm định lại trong ngày thu 50% giá Biểu 1.',
              'style':'direct','topic':'fees','facts':[{'fact':'Trong ngày thu 50%.','quote':'thu 50%'}],
              'existing_neighbors':[]}
        case={'id':'cov_1','query':'Kiểm định lại trong ngày thu bao nhiêu?',
              'answer':'Thu 50% giá Biểu 1.',
              'required_facts':[{'fact':'Trong ngày thu 50% giá Biểu 1.','quote':'thu 50% giá Biểu 1.'}]}
        return slot,case

    def test_valid_case_and_unknown_number(self):
        slot,case=self.fixture();tok=Tokenizer.from_file(str(TOKENIZER))
        errors,audit=validate_case(slot,case,tok)
        self.assertEqual(errors,[]);self.assertTrue(audit['all_evidence_visible'])
        case['answer']='Thu 60% giá Biểu 1.'
        self.assertIn('answer_numbers_not_in_source',validate_case(slot,case,tok)[0])

    def test_quote_must_survive_actual_query_pair_limit(self):
        slot,case=self.fixture();slot['runtime_passage']=('Nội dung khác. '*600)+slot['runtime_passage']
        errors,_=validate_case(slot,case,Tokenizer.from_file(str(TOKENIZER)))
        self.assertIn('evidence_not_visible',errors)

    def test_multi_intent_needs_two_target_atoms_and_distinct_facts(self):
        slot,case=self.fixture();slot['style']='multi_intent'
        self.assertIn('multi_intent_requires_two_atoms',validate_case(slot,case,Tokenizer.from_file(str(TOKENIZER)))[0])

    def test_response_missing_or_duplicate_id_never_selected(self):
        _,case=self.fixture()
        self.assertEqual(extract_unique({'cases':[case]},'cases',{'cov_1'}),{'cov_1':case})
        self.assertEqual(extract_unique({'cases':[case,case]},'cases',{'cov_1'}),{})
        self.assertEqual(extract_unique({},'cases',{'cov_1'}),{})

    def test_judge_requires_real_booleans_every_fact_and_target(self):
        slot,case=self.fixture()
        verdict={'id':'cov_1','answerable':True,'answer_complete':True,'scope_correct':True,
                 'style_correct':True,'distinct_from_existing':True,'no_external_context':True,
                 'facts_supported':[True],'covered_atom_ids':['a1'],'reasons':['Explicit rate in source.']}
        self.assertEqual(validate_judgment(slot,case,verdict),[])
        for field,value in [('answerable',1),('facts_supported',[]),('covered_atom_ids',[]),('reasons',[])]:
            bad=copy.deepcopy(verdict);bad[field]=value
            self.assertTrue(validate_judgment(slot,case,bad))

    def test_resume_allows_new_slots_but_never_changed_or_deleted_old_slots(self):
        slot,_=self.fixture();first=merge_slot_manifest(None,{'model':'m'},[slot])
        added=dict(slot,slot_id='cov_2');second=merge_slot_manifest(first,{'model':'m'},[slot,added])
        self.assertEqual(len(second['slot_hashes']),2)
        changed=dict(slot,style='noisy')
        for fixed,slots in [({'model':'other'},[slot]),({'model':'m'},[changed]),({'model':'m'},[])]:
            with self.assertRaises(ValueError):merge_slot_manifest(first,fixed,slots)

    def test_heldout_or_rewritten_passage_cannot_reach_author(self):
        slot,_=self.fixture()
        source={'source_id':slot['source_id'],'source_group':'g','doc_id':'d','split':'train',
                'status':'structural_pending_semantic','runtime_passage':slot['runtime_passage']}
        self.assertEqual(validate_source_slot(slot,{slot['source_id']:source}),[])
        for field,value in [('split','test'),('runtime_passage','fabricated heading'),('source_group','other')]:
            bad=dict(source);bad[field]=value
            self.assertTrue(validate_source_slot(slot,{slot['source_id']:bad}))

    def test_pipeline_persists_accepted_revision_and_resume_sends_no_requests(self):
        slot,case=self.fixture()
        verdict={'id':'cov_1','answerable':True,'answer_complete':True,'scope_correct':True,
                 'style_correct':True,'distinct_from_existing':True,'no_external_context':True,
                 'facts_supported':[True],'covered_atom_ids':['a1'],'reasons':['Explicit rate.']}
        def fake_request(prompt,stage,attempt):
            body={'cases':[case]} if stage=='author' else {'reviews':[verdict]}
            return {'ok':True,'response':body},{'raw':stage+'.json','prompt_sha256':stage,'model_requested':'test'}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);base=root/'base';base.mkdir();corpus=root/'corpus.jsonl'
            corpus.write_text('{}\n',encoding='utf-8')
            (base/'frozen-draft.jsonl').write_text(json.dumps({'id':'old','query':'Quy định hồ sơ?','required_facts':[]})+'\n',encoding='utf-8')
            (root/'slots.json').write_text(json.dumps([slot]),encoding='utf-8')
            (root/'source-inventory.jsonl').write_text(json.dumps({'source_id':slot['source_id'],'source_group':'g','doc_id':'d','split':'train','status':'structural_pending_semantic','runtime_passage':slot['runtime_passage']})+'\n',encoding='utf-8')
            with patch.object(module,'ROOT',root),patch.object(module,'BASE',base),patch.object(module,'CORPUS',corpus),patch.object(module.campaign,'request',side_effect=fake_request) as request:
                summary=module.run('pilot')
                self.assertEqual(summary['accepted_positives'],1);self.assertEqual(request.call_count,2)
                row=json.loads((root/'positives-new.jsonl').read_text(encoding='utf-8'))
                self.assertEqual(row['fact_revision_sha256'],module.campaign.digest(case['required_facts']))
                self.assertFalse(row['train_admitted'])
            with patch.object(module,'ROOT',root),patch.object(module,'BASE',base),patch.object(module,'CORPUS',corpus),patch.object(module.campaign,'request',side_effect=AssertionError('resume called provider')):
                self.assertEqual(module.run('pilot')['accepted_positives'],1)

    def test_failed_judge_two_attempts_never_exports_positive(self):
        slot,case=self.fixture()
        def fake_request(prompt,stage,attempt):
            return {'ok':True,'response':{'cases':[case]} if stage=='author' else {'reviews':[]}}, {'raw':stage+'.json','prompt_sha256':stage}
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);base=root/'base';base.mkdir();corpus=root/'corpus.jsonl';corpus.write_text('{}\n',encoding='utf-8')
            (base/'frozen-draft.jsonl').write_text('',encoding='utf-8');(root/'slots.json').write_text(json.dumps([slot]),encoding='utf-8')
            (root/'source-inventory.jsonl').write_text(json.dumps({'source_id':slot['source_id'],'source_group':'g','doc_id':'d','split':'train','status':'structural_pending_semantic','runtime_passage':slot['runtime_passage']})+'\n',encoding='utf-8')
            with patch.object(module,'ROOT',root),patch.object(module,'BASE',base),patch.object(module,'CORPUS',corpus),patch.object(module.campaign,'request',side_effect=fake_request) as request:
                summary=module.run('pilot');self.assertEqual(summary['accepted_positives'],0)
                self.assertEqual(request.call_count,4)
                self.assertEqual((root/'positives-new.jsonl').read_text(encoding='utf-8'),'')


if __name__=='__main__':unittest.main()
