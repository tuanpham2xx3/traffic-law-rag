import unittest

from tools.data.verify_reranker_negatives import accepts_negative


class VerifiedNegativesTests(unittest.TestCase):
    def good(self):
        return {'support':'none','supported_fact_indices':[], 'uncertain':False,
                'needs_external_context':False,'reason':'Passage concerns a different requirement.'}

    def test_accepts_explicit_no_support(self):
        self.assertTrue(accepts_negative(self.good()))

    def test_partial_is_never_negative(self):
        row=self.good();row['support']='partial'
        self.assertFalse(accepts_negative(row))

    def test_supported_fact_blocks_negative(self):
        row=self.good();row['supported_fact_indices']=[0]
        self.assertFalse(accepts_negative(row))

    def test_uncertain_or_external_context_blocks_negative(self):
        for field in ['uncertain','needs_external_context']:
            row=self.good();row[field]=True
            self.assertFalse(accepts_negative(row))

    def test_missing_empty_or_malformed_cannot_pass(self):
        for row in [{},None,[],{**self.good(),'reason':''},{**self.good(),'uncertain':0}]:
            self.assertFalse(accepts_negative(row))

    def test_reason_admits_missing_context_cannot_pass(self):
        row=self.good();row['reason']='Đoạn trích bị cắt phần nội dung chi tiết, chỉ có mở đầu.'
        self.assertFalse(accepts_negative(row))


if __name__=='__main__':unittest.main()
