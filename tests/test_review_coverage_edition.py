import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from tools.data import review_coverage_edition as module
from tools.data.review_coverage_edition import validate_verdict, duplicate_disposition, hard_gate, lock_inputs


class EditionReviewTests(unittest.TestCase):
    def test_strict_verdict_never_accepts_string_boolean(self):
        job={'kind':'hard','id':'p'}
        good={'id':'p','confusable':True,'none_support_confirmed':True,'reason':'Different vehicle, same act.'}
        self.assertTrue(validate_verdict(job,good))
        self.assertFalse(validate_verdict(job,{**good,'confusable':'false'}))
        self.assertFalse(validate_verdict(job,{**good,'reason':''}))

    def test_duplicate_keeps_baseline_then_lower_new(self):
        pairs=[({'left':{'id':'new:b','kind':'new'},'right':{'id':'base:a','kind':'baseline'}},'duplicate'),
               ({'left':{'id':'new:c','kind':'new'},'right':{'id':'new:a','kind':'new'}},'duplicate'),
               ({'left':{'id':'new:d','kind':'new'},'right':{'id':'new:a','kind':'new'}},'distinct')]
        self.assertEqual(duplicate_disposition(pairs),{'new:b','new:c'})

    def test_uncertain_is_not_distinct_or_hard_pass(self):
        self.assertFalse(validate_verdict({'kind':'dedup','id':'x'},{'id':'x','relation':'maybe','reason':'r'}))
        result=hard_gate(['n1','n2'],{'n1':{'confusable':False,'none_support_confirmed':True}},None)
        self.assertEqual(result,'incomplete')
        self.assertEqual(hard_gate(['n1'],{'n1':{'confusable':True,'none_support_confirmed':True}},None),'verified_hard')

    def test_exemption_requires_every_candidate_reviewed(self):
        exemption={'no_hard_exemption':True,'reason':'All mining candidates compared.'}
        self.assertEqual(hard_gate(['n1','n2'],{'n1':{'confusable':False,'none_support_confirmed':True}},exemption),'incomplete')
        self.assertEqual(hard_gate(['n1'],{'n1':{'confusable':False,'none_support_confirmed':True}},exemption),'documented_exemption')

    def test_input_revision_changed_rejected_append_allowed(self):
        previous={'fixed':{'m':'1'},'positive_hashes':{'q':'a'},'negative_hashes':{'n':'b'}}
        lock_inputs(previous,{'m':'1'},{'q':'a','r':'new'},{'n':'b'})
        with self.assertRaises(ValueError):lock_inputs(previous,{'m':'1'},{'q':'changed'},{'n':'b'})

    def test_mock_api_receipts_replay_and_export(self):
        dedup=module.job('dedup',{'left':{'id':'new:q','kind':'new'},'right':{'id':'baseline:a','kind':'baseline'}})
        hard=module.job('hard',{'query_id':'q','negative_id':'n','candidate':{'verified_negative':True}})
        jobs={j['id']:j for j in (dedup,hard)}
        def fake(prompt,stage,attempt):
            kind=stage.removeprefix('edition-');prefix=module.PREFIXES[kind]
            packets=json.loads(prompt[len(prefix):]);values=[]
            for p in packets:
                values.append({'id':p['id'],'reason':'Concrete source comparison.',**({'relation':'duplicate'} if kind=='dedup' else {'confusable':True,'none_support_confirmed':True})})
            raw={'ok':True,'model':module.MODEL,'response':{'reviews':values}}
            name='raw/'+module.textsha(prompt)+'.json';path=module.ROOT/name
            module.campaign.write(path,raw)
            module.campaign.write(path.with_suffix('.request.json'),{'model':module.MODEL,'prompt':prompt,'prompt_sha256':module.textsha(prompt)})
            return raw,{'raw':name,'prompt_sha256':module.textsha(prompt),'model_requested':module.MODEL}
        with tempfile.TemporaryDirectory() as d,patch.object(module,'ROOT',Path(d)),patch.object(module.campaign,'request',side_effect=fake),patch.object(module.campaign,'usage',return_value={'reserved_or_sent_requests':2}):
            state={'records':{}};module.execute(jobs,state)
            module.campaign.write(Path(d)/'edition-semantic-jobs.json',jobs)
            module.campaign.write(Path(d)/'edition-semantic-reused.json',{})
            result=module.export([{'id':'q'}],[{'id':'n','query_id':'q','verified_negative':True}],jobs,{},state,{})
            q=result['query_reviews'][0]
            self.assertIs(q['semantic_novelty'],False)
            self.assertEqual(q['hard_negative_ids'],['n'])
            entry=state['records'][dedup['id']]
            module.verify_cached(dedup,entry)
            rawpath=Path(d)/next(iter(entry['attempts'].values()))['provenance']['raw']
            rawpath.write_text('{}',encoding='utf-8')
            with self.assertRaises(ValueError):module.verify_cached(dedup,entry)
