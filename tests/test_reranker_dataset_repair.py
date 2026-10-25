import unittest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from tools.data.repair_reranker_dataset import audit_pair, duplicate_components


class DatasetRepairTests(unittest.TestCase):
    def tokenizer(self):
        t=Tokenizer(WordLevel({'[UNK]':0,'a':1,'b':2,'evidence':3,'query':4},unk_token='[UNK]'))
        t.pre_tokenizer=Whitespace()
        return t

    def test_quote_beyond_truncated_passage_rejected(self):
        t=self.tokenizer()
        result=audit_pair(t,'query',' '.join(['a']*20+['evidence']),['evidence'],8)
        self.assertFalse(result['all_evidence_visible'])

    def test_early_quote_survives(self):
        result=audit_pair(self.tokenizer(),'query','evidence '+'a '*20,['evidence'],8)
        self.assertTrue(result['all_evidence_visible'])

    def test_missing_quote_is_not_repaired_by_assumption(self):
        r=audit_pair(self.tokenizer(),'query','a b',['evidence'],8)
        self.assertFalse(r['all_evidence_visible'])
        self.assertEqual(r['quote_checks'][0]['reason'],'quote_absent_from_runtime_passage')

    def test_identical_unknown_tokens_do_not_fake_evidence_match(self):
        r=audit_pair(self.tokenizer(),'query','unknown '+'a '*20+' special',['special'],8)
        self.assertFalse(r['all_evidence_visible'])

    def test_near_duplicate_groups_connected_transitively(self):
        groups=duplicate_components(3,[(0,1,.9),(1,2,.9)])
        self.assertEqual(groups,[[0,1,2]])

    def test_isolated_row_is_retained(self):
        self.assertEqual(duplicate_components(3,[(0,1,.9)]),[[0,1],[2]])


if __name__=='__main__':unittest.main()
