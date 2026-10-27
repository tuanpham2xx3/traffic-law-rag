import unittest
from tools.data.coverage_campaign import digest
from tools.data.integrate_coverage_review import compose_review


class ReviewIntegrationTests(unittest.TestCase):
    def fixture(self):
        positives=[{'id':'q','query':'A concrete query'}];negatives=[{'query_id':'q'},{'query_id':'q'}]
        packet={'scope_sha256':'scope','scope':{'positives_sha256':digest(positives),'negatives_sha256':digest(negatives)}}
        scope={'q':{'admitted':True}}
        semantic={'gate':'REVIEW_DISPOSITIONS_COMPLETE','scope':{'positive_hashes':{'q':digest(positives[0])}},'query_reviews':[{'id':'q','hard_gate':'verified_hard','hard_negative_ids':['negative1'],'hard_exemption_reason':None,'disputed_negative_ids':[],'semantic_novelty':True}]}
        manuals={'real.json':{'reviewer_type':'Codex_manual','decisions':[{'id':'q','positive_sha256':digest(positives[0]),'positive_supported':True,'verdict':'PASS_SOURCE_RELATIVE','reason':'Quote and complete scope actually reviewed.'}]}}
        return positives,negatives,packet,scope,semantic,manuals,{}

    def test_needs_review_is_not_approval_even_when_fact_is_supported(self):
        args=self.fixture();args[5]['real.json']['decisions'][0]['verdict']='NEEDS_REVIEW_OR_REPAIR'
        self.assertFalse(compose_review(*args)['judgments'][0]['positive_supported'])

    def test_no_same_revision_manual_review_fails_closed(self):
        args=self.fixture();args[5]['real.json']['decisions'][0]['positive_sha256']='old'
        with self.assertRaises(ValueError):compose_review(*args)

    def test_actual_approval_keeps_exact_hard_proof(self):
        result=compose_review(*self.fixture())
        self.assertTrue(result['judgments'][0]['positive_supported'])
        self.assertEqual(result['judgments'][0]['hard_negative_ids'],['negative1'])
