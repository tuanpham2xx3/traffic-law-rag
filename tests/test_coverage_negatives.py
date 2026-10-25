import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
from tools.data import coverage_negatives as stage
from tools.data.coverage_negatives import candidate_pool, select_candidates, accept_verdict, validate_resume


def source(sid, text, **extra):
    return dict(source_id=sid, runtime_passage=text, status='structural_pending_semantic',
                split='train', source_group='train-group', doc_id='doc', **extra)


class CoverageNegativeTests(unittest.TestCase):
    def test_pool_excludes_heldout_and_deduplicates_content(self):
        rows=[source('a','same'),source('b','same'),source('c','other')]
        rows.append({**source('d','heldout'),'split':'test'})
        self.assertEqual([r['source_id'] for r in candidate_pool(rows)],['a','c'])

    def test_positive_alias_content_never_selected(self):
        pool=candidate_pool([source('a','positive'),source('b','different'),source('c','else')])
        positive={'positive_chunk_id':'alias','passage':'positive'}
        chosen=select_candidates(positive,pool,[1,.5,.1])
        self.assertNotIn('a',[pool[i]['source_id'] for i,kind in chosen])

    def test_partial_full_uncertain_never_label_zero(self):
        good={'id':'x','support':'none','supported_fact_indices':[], 'uncertain':False,
              'needs_external_context':False,'reason':'Different unrelated duty.'}
        self.assertTrue(accept_verdict(good,'x',1))
        for support in ('partial','full','uncertain'):
            self.assertFalse(accept_verdict({**good,'support':support},'x',1))
        self.assertFalse(accept_verdict({**good,'supported_fact_indices':[False]},'x',1))
        self.assertFalse(accept_verdict({**good,'id':'other'},'x',1))

    def test_changed_revision_rejected_but_append_allowed(self):
        old={'fixed':{'model':'m'},'positive_hashes':{'q':'hash'}}
        validate_resume(old,{'model':'m'},{'q':'hash','q2':'new'})
        with self.assertRaises(ValueError):validate_resume(old,{'model':'m'},{'q':'changed'})
        with self.assertRaises(ValueError):validate_resume(old,{'model':'n'},{'q':'hash'})

    def test_replacement_bounded_and_excludes_attempted(self):
        pool=candidate_pool([source(str(i),'text'+str(i)) for i in range(12)])
        positive={'positive_chunk_id':'outside','passage':'outside'}
        selected=select_candidates(positive,pool,list(range(12)),attempted={'11','10'},replacement=True)
        self.assertLessEqual(len(selected),4)
        self.assertFalse({'11','10'} & {pool[i]['source_id'] for i,k in selected})

    def test_replacement_keeps_one_easy_when_closest_passages_may_support_answer(self):
        pool=candidate_pool([source(str(i),'different text'+str(i)) for i in range(8)])
        chosen=select_candidates({'positive_chunk_id':'outside','passage':'outside'},pool,list(range(8)),replacement=True)
        self.assertEqual(sum(kind=='easy_replacement_diagnostic' for i,kind in chosen),1)
        self.assertEqual(len(chosen),4)

    def test_mock_judge_exports_only_distinct_verified_none(self):
        jobs=[]
        for index in range(4):
            text='same' if index in (0,1) else 'text'+str(index)
            jobs.append({'id':str(index),'query_id':'q','query':'question','required_facts':['fact'],
                         'candidate_doc_id':'doc','candidate_passage_visible':text,
                         'visible_sha256':stage.text_hash(text),'mining_kind':'hard_diagnostic'})
        def fake_request(prompt,stage_name,attempt):
            packets=json.loads(prompt[len(stage.PROMPT):]);rows=[]
            for packet in packets:
                support='partial' if packet['id']=='2' else 'none'
                rows.append({'id':packet['id'],'support':support,'supported_fact_indices':[0] if support=='partial' else [],
                             'uncertain':False,'needs_external_context':False,'reason':'Specific distinct duty.'})
            raw={'ok':True,'model':stage.MODEL,'response':{'verdicts':rows}}
            path=stage.ROOT/'raw'/'mock.json'
            stage.campaign.write(path,raw)
            stage.campaign.write(path.with_suffix('.request.json'),{'model':stage.MODEL,'prompt':prompt,'prompt_sha256':stage.text_hash(prompt)})
            return raw,{'raw':'raw/mock.json','prompt_sha256':stage.text_hash(prompt),'model_requested':stage.MODEL}
        with tempfile.TemporaryDirectory() as d,patch.object(stage,'ROOT',Path(d)),patch.object(stage.campaign,'request',side_effect=fake_request),patch.object(stage.campaign,'usage',return_value={'reserved_or_sent_requests':1}):
            state={'rows':{}};stage._execute(jobs,state)
            summary,counts=stage.export(state,[{'id':'q'}])
            self.assertEqual(counts['q'],2)
            self.assertEqual(summary['gate'],'PASS_LOCAL_NEGATIVES')
            rows=stage.readlines(Path(d)/'negative-new.jsonl')
            self.assertEqual({r['id'] for r in rows},{'0','3'})
            self.assertTrue(all(r['label']==0 for r in rows))
            raw_path=Path(d)/'raw/mock.json'
            raw_path.write_text('{}',encoding='utf-8')
            with self.assertRaises(ValueError):stage.export(state,[{'id':'q'}])
