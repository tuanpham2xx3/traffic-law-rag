import unittest
from tools.data.pilot_synthetic_questions import deterministic


class SyntheticPilotValidationTests(unittest.TestCase):
    def setUp(self):
        self.source = {'text': 'Người điều khiển xe máy phải nộp 100 đồng.'}
        self.case = {'question': 'Theo nguồn, phải nộp bao nhiêu?',
                     'answer': 'Người điều khiển xe máy phải nộp 100 đồng.',
                     'required_facts': [{'fact': 'Nộp 100 đồng',
                                         'quote': 'xe máy phải nộp 100 đồng'}]}

    def test_accepts_exact_supported_quote(self):
        self.assertEqual(deterministic(self.case, self.source), [])

    def test_rejects_invented_quote(self):
        self.case['required_facts'][0]['quote'] = 'ô tô nộp 100 đồng'
        self.assertIn('quote_not_exact', deterministic(self.case, self.source))

    def test_rejects_invented_amount(self):
        self.case['answer'] = 'Phải nộp 200 đồng.'
        self.assertIn('answer_numbers_not_in_source', deterministic(self.case, self.source))

    def test_requires_facts(self):
        self.case['required_facts'] = []
        self.assertIn('invalid_required_facts', deterministic(self.case, self.source))

    def test_document_identifier_is_not_an_invented_penalty(self):
        self.case['answer'] = 'Theo ND-168-2024, phải nộp 100 đồng.'
        self.assertEqual(deterministic(self.case, self.source), [])

    def test_zero_padded_integer_is_equivalent(self):
        source = {'text':'Xe từ 08 chỗ.'}
        case = {'question':'Xe từ 8 chỗ?', 'answer':'Xe từ 8 chỗ.',
                'required_facts':[{'fact':'Từ 8 chỗ','quote':'Xe từ 08 chỗ.'}]}
        self.assertEqual(deterministic(case, source), [])

    def test_number_match_does_not_prove_subject_correctness(self):
        # Deliberately documents why a semantic judge is also mandatory.
        self.case['answer'] = 'Người lái ô tô phải nộp 100 đồng.'
        self.assertEqual(deterministic(self.case, self.source), [])

    def test_rejects_invented_article_in_fact(self):
        self.case['required_facts'][0]['fact'] = 'Theo Điều 9, nộp 100 đồng'
        self.assertIn('fact_numbers_not_in_source', deterministic(self.case, self.source))

    def test_penalty_without_vehicle_scope_is_quarantined(self):
        source = {'text': 'Phạt tiền 100 đồng đối với người điều khiển xe lùi xe.'}
        case = {'question': 'Lùi xe bị phạt bao nhiêu?', 'answer': '100 đồng',
                'required_facts':[{'fact':'Phạt 100 đồng','quote':'Phạt tiền 100 đồng'}]}
        self.assertIn('penalty_subject_scope_missing_in_source', deterministic(case, source))


if __name__ == '__main__':
    unittest.main()
