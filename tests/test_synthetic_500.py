import unittest
from collections import Counter

from tools.data.synthetic_500 import STYLES, TARGETS, schema_errors, select_source, safe_packet, tt13_roots


class Synthetic500Tests(unittest.TestCase):
    def test_quotas_and_style_design(self):
        self.assertEqual(sum(TARGETS.values()),500)
        self.assertEqual(Counter(STYLES*50),{'natural_language':250,'direct':150,'noisy':50,'multi_intent':50})

    def test_schema_rejects_wrong_types_without_crashing(self):
        for case in [None,[],{'question':3,'answer':[]},{'question':'a','answer':'b','required_facts':['bad']}]:
            self.assertTrue(schema_errors(case,{'text':'source','kind':'direct'}))

    def test_source_reuse_cap(self):
        source={'topic':'fees','family':'f','chunk_id':'c','text':'x'*900}
        self.assertIsNone(select_source('fees',[source],Counter(c=3),Counter(),'direct'))

    def test_family_reuse_cap(self):
        source={'topic':'fees','family':'f','chunk_id':'c','text':'x'*900}
        self.assertIsNone(select_source('fees',[source],Counter(),Counter(f=8),'direct'))

    def test_multi_intent_prefers_richer_source(self):
        sources=[{'topic':'fees','family':'f','chunk_id':'short','text':'x'*400},
                 {'topic':'fees','family':'g','chunk_id':'long','text':'x'*900}]
        self.assertEqual(select_source('fees',sources,Counter(),Counter(),'multi_intent')['chunk_id'],'long')

    def test_rescue_vehicle_role_cannot_be_swapped(self):
        source={'text':'Người lái xe cứu hộ kéo theo xe được cứu hộ vượt mức bị phạt 100 đồng.','kind':'natural_language'}
        case={'question':'Tôi kéo theo xe cứu hộ vượt mức phạt sao?', 'answer':'100 đồng',
              'required_facts':[{'fact':'Phạt 100 đồng','quote':'bị phạt 100 đồng'}]}
        self.assertIn('rescue_towed_subject_swapped',schema_errors(case,source))
        case['question']='Tôi kéo theo xe được cứu hộ vượt mức phạt sao?'
        self.assertNotIn('rescue_towed_subject_swapped',schema_errors(case,source))

    def test_garbage_heading_cannot_be_used_as_evidence(self):
        chunk={'doc_id':'ND-241-2026','chunk_id':'ND-241-2026::dieu_20::1','page_start':5,
               'heading_chain':['Một đoạn luật khác bị parser gắn nhầm vào heading','Điều 20. Dự án đường bộ'],
               'text':'Chủ đầu tư lập báo cáo dự án.'}
        packet=safe_packet(chunk)
        self.assertNotIn('Một đoạn luật khác',packet['text'])
        packet['kind']='direct'
        case={'question':'Ai lập báo cáo?', 'answer':'Chủ đầu tư.',
              'required_facts':[{'fact':'Chủ đầu tư lập báo cáo','quote':'Chủ đầu tư lập báo cáo dự án.'}]}
        self.assertEqual(schema_errors(case,packet),[])
        case['required_facts'][0]['quote']='Điều 20. Dự án đường bộ'
        self.assertIn('operative_quote_not_in_body',schema_errors(case,packet))

    def test_rescue_role_guard_handles_pdf_linebreak(self):
        source={'text':'Xe cứu hộ kéo theo xe được cứu\nhộ vượt mức bị phạt 100 đồng.','kind':'direct'}
        case={'question':'Kéo theo xe cứu hộ vượt mức phạt sao?','answer':'100 đồng',
              'required_facts':[{'fact':'100 đồng','quote':'100 đồng'}]}
        self.assertIn('rescue_towed_subject_swapped',schema_errors(case,source))

    def test_tt13_domain_inherits_real_root_not_phantom_chunk_id(self):
        chunks=[{'doc_id':'TT-13-2025-BCA-P1','chunk_id':'TT-13-2025-BCA-P1::dieu_1::0002','text':'## Điều 1. Sửa đường sắt'},
                {'doc_id':'TT-13-2025-BCA-P1','chunk_id':'TT-13-2025-BCA-P1::dieu_5::0033','text':'điều 5, 6 bị parser coi nhầm thành heading'},
                {'doc_id':'TT-13-2025-BCA-P1','chunk_id':'TT-13-2025-BCA-P1::dieu_6::0120','text':'## Điều 6. Phục hồi điểm'}]
        roots=tt13_roots(chunks)
        self.assertEqual(roots[chunks[1]['chunk_id']],1)
        self.assertEqual(roots[chunks[2]['chunk_id']],6)
        table={'doc_id':'TT-13-2025-BCA-P1','chunk_id':'table::tt13::schema','text':'table schema'}
        self.assertEqual(tt13_roots(chunks+[table]),roots)

    def test_answer_list_ordinals_are_not_invented_legal_numbers(self):
        source={'text':'Sửa chữa hư hỏng. Khắc phục nguy cơ sập đổ.','kind':'multi_intent'}
        case={'question':'Phải sửa chữa và khắc phục gì?',
              'answer':'1. Sửa chữa hư hỏng.\n2. Khắc phục nguy cơ sập đổ.',
              'required_facts':[{'fact':'Sửa chữa hư hỏng','quote':'Sửa chữa hư hỏng.'},
                                {'fact':'Khắc phục nguy cơ sập đổ','quote':'Khắc phục nguy cơ sập đổ.'}]}
        self.assertEqual(schema_errors(case,source),[])
        case['answer']='1. Phải nộp 200 đồng.'
        self.assertIn('answer_numbers_not_in_source',schema_errors(case,source))


if __name__=='__main__':unittest.main()
