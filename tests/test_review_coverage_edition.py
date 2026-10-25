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

    def test_first_hard_candidate_is_verified_prefers_hard_then_score(self):
        candidates=[{'id':'unverified','query_id':'q','verified_negative':False,'mining_kind':'hard_diagnostic','lexical_score':1},
                    {'id':'easy','query_id':'q','verified_negative':True,'mining_kind':'easy_diagnostic','lexical_score':.9},
                    {'id':'hard-low','query_id':'q','verified_negative':True,'mining_kind':'hard_diagnostic','lexical_score':.1},
                    {'id':'hard-high','query_id':'q','verified_negative':True,'mining_kind':'hard_diagnostic','lexical_score':.3}]
        self.assertEqual([r['id'] for r in module.initial_hard_candidates(candidates)],['hard-high'])

    def test_lazy_hard_proof_stops_or_expands_on_absence_or_dispute(self):
        p={'id':'q'};candidates=[{'id':'n','query_id':'q','verified_negative':True}]
        j=module.job('hard',{'query_id':'q','negative_id':'n'})
        jobs={j['id']:j}
        state={'records':{j['id']:{'attempts':{'0':{'valid':True,'verdict':{'confusable':True,'none_support_confirmed':True}}}}}}
        self.assertFalse(module.needs_full_hard_review(p,candidates,jobs,state))
        state['records'][j['id']]['attempts']['0']['verdict']['confusable']=False
        self.assertTrue(module.needs_full_hard_review(p,candidates,jobs,state))
        state['records'][j['id']]['attempts']['0']['verdict']={'confusable':True,'none_support_confirmed':False}
        self.assertTrue(module.needs_full_hard_review(p,candidates,jobs,state))

    def test_existing_hard_job_packets_never_replaced(self):
        original=module.job('hard',{'query_id':'q','negative_id':'n'})
        merged=module.merge_jobs({original['id']:original},{})
        self.assertEqual(merged[original['id']],original)
        with self.assertRaises(ValueError):module.merge_jobs({original['id']:original},{original['id']:{'changed':True}})

    def test_no_proof_expands_entire_finite_pool_but_proof_keeps_one(self):
        p={'id':'q','query':'question','required_facts':[{'fact':'actual rule'}]}
        candidates=[{'id':'n'+str(i),'query_id':'q','query':p['query'],'fact_revision_sha256':module.campaign.digest(p['required_facts']),
                     'verified_negative':i==0,'candidate_passage_visible':'source '+str(i)} for i in range(3)]
        first=module.hard_job(p,candidates[0]);jobs={first['id']:first}
        state={'records':{first['id']:{'attempts':{'0':{'valid':True,'verdict':{'confusable':False,'none_support_confirmed':True}}}}}}
        expanded=module.expand_hard_jobs([p],candidates,jobs,state)
        self.assertEqual({j['packet']['negative_id'] for j in expanded.values()},{'n0','n1','n2'})
        state['records'][first['id']]['attempts']['0']['verdict']['confusable']=True
        self.assertEqual(module.expand_hard_jobs([p],candidates,jobs,state),jobs)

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
