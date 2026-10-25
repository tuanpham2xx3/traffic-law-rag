import copy
import unittest
from tools.data.full_semantic_audit import adjudicate, review_matches, valid_duplicate_decision, duplicate_components


class AuditContractTests(unittest.TestCase):
    def fixture(self):
        job={'id':'q','facts':[{'fact':'F','quote':'Q'}],'negatives':[{'id':'n'}]}
        result={'id':'q','answerable':True,'complete':True,'facts_supported':[True],
                'scope_correct':True,'conditions_correct':True,'no_external_context':True,
                'reason':'The quote explicitly supports F.',
                'negatives':[{'id':'n','support':'none','supported_fact_indices':[],
                              'uncertain':False,'needs_external_context':False,'reason':'Different obligation.'}]}
        return job,result

    def test_complete_evidence_can_pass(self):
        job,result=self.fixture();self.assertTrue(adjudicate(job,result)['positive_pass'])
        self.assertEqual(adjudicate(job,result)['negative_ids'],['n'])

    def test_missing_fact_or_negative_never_passes_schema(self):
        job,result=self.fixture()
        for field,value in [('facts_supported',[]),('negatives',[]),('reason','')]:
            bad=copy.deepcopy(result);bad[field]=value
            self.assertFalse(adjudicate(job,bad)['schema_valid'])

    def test_partial_and_duplicate_verdict_do_not_become_negative(self):
        job,result=self.fixture();result['negatives'][0]['support']='partial'
        self.assertEqual(adjudicate(job,result)['negative_ids'],[])
        result['negatives']*=2
        self.assertFalse(adjudicate(job,result)['schema_valid'])

    def test_numeric_truthy_and_wrong_query_id_fail_closed(self):
        job,result=self.fixture();result['answerable']=1
        self.assertFalse(adjudicate(job,result)['schema_valid'])
        result['id']='other';self.assertFalse(adjudicate(job,result)['schema_valid'])

    def test_cached_review_cannot_follow_changed_packet_or_raw_verdict(self):
        job,result=self.fixture();entry={'packet':job,'verdict':result}
        raw={'ok':True,'model':'m','response':{'reviews':[result]}}
        self.assertTrue(review_matches(job,entry,raw,'m'))
        changed=copy.deepcopy(job);changed['query']='different question'
        self.assertFalse(review_matches(changed,entry,raw,'m'))
        bad=copy.deepcopy(raw);bad['response']['reviews'][0]['complete']=False
        self.assertFalse(review_matches(job,entry,bad,'m'))

    def test_duplicate_decisions_cannot_remove_unrelated_id_or_skip_enum(self):
        d={'a':'a','b':'b','remove':'b','keep':'a','decision':'duplicate','reason':'same intent'}
        self.assertTrue(valid_duplicate_decision(d,{'a','b','c'}))
        for field,value in [('remove','c'),('decision','maybe'),('keep','b'),('reason','')]:
            bad=dict(d);bad[field]=value
            self.assertFalse(valid_duplicate_decision(bad,{'a','b','c'}))

    def test_duplicate_graph_resolves_transitive_edges_without_losing_member(self):
        ds=[{'a':'b','b':'c','decision':'duplicate'}, {'a':'a','b':'c','decision':'duplicate'},
            {'a':'d','b':'a','decision':'distinct'}]
        self.assertEqual(duplicate_components(ds),[['a','b','c']])


if __name__=='__main__':unittest.main()
