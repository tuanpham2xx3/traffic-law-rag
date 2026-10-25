import copy
import unittest
from tools.data.coverage_scope_flags import scope_risk_flags,build_report


class ScopeRiskFlagTests(unittest.TestCase):
    def test_own_source_qualifier_tail_requires_manual_review(self):
        packet={'id':'bridge','query':'Đối với cầu, cống, rãnh thì phần đất bảo trì được xác định từ đâu?',
            'answer':'Từ mép ngoài bộ phận kết cấu ngoài cùng trở ra.',
            'full_source':'Đối với cầu, cống, rãnh thì đất từ mép kết cấu; đối với cầu cạn, cầu vượt thì từ mép ngoài móng mố, trụ.',
            'source_visible':'Đối với cầu, cống, rãnh thì đất từ mép kết cấu; đối với cầu cạn, cầu vượt thì từ mép ngoài móng mố, trụ.'}
        flags=scope_risk_flags(packet)
        self.assertIn('broad_predicate_with_multiple_qualifiers',{f['code'] for f in flags})
        self.assertTrue(all(f['mandatory_manual_review'] for f in flags))

    def test_pull_when_question_with_own_exception_and_requirements_flagged(self):
        packet={'id':'pull','query':'Khi nào xe ô tô được kéo xe khác?', 'answer':'Khi xe không tự chạy được và còn hệ thống lái.',
            'full_source':'Xe ô tô chỉ được kéo xe khác khi xe đó không tự chạy được, trừ trường hợp khoản 3 Điều 53 và phải bảo đảm các quy định sau đây: a) Xe phải có người điều khiển;'}
        codes={f['code'] for f in scope_risk_flags(packet)}
        self.assertIn('source_exception_requires_scope_check',codes)
        self.assertIn('broad_condition_with_multiple_requirements',codes)

    def test_broad_types_with_sibling_enumeration_flags_not_rejects(self):
        packet={'id':'road','query':'Loại đường nào thuộc diện thu phí?', 'answer':'Đường đầu tư công.',
            'full_source':'Bao gồm: a) Đường đầu tư công;', 'sibling_context':[{'chunk_id':'b','runtime_text':'b) Đường đầu tư khác chuyển giao Nhà nước;'}]}
        report=build_report({'road':packet},{'reviewed':{'admitted':True}})
        self.assertEqual(report['mandatory_manual_review_ids'],['road'])
        self.assertEqual(report['automatic_rejections'],0)
        self.assertIn('broad_enumeration_with_sibling_items',{f['code'] for f in report['queries']['road']['flags']})

    def test_narrow_yes_no_not_automatically_treated_as_broad_enumeration(self):
        packet={'id':'q','query':'Đường đầu tư công có bị thu phí không?', 'answer':'Có.', 'full_source':'Đường đầu tư công thu phí.'}
        before=copy.deepcopy(packet)
        self.assertEqual(scope_risk_flags(packet),[])
        self.assertEqual(packet,before)

    def test_flagging_independent_of_ai_pass_and_captures_context_limit(self):
        packet={'id':'q','query':'Gồm những gì?', 'answer':'Mục a.', 'full_source':'a) Mục a;',
            'context_truncated':True,'omitted_article_sibling_count':5,'sibling_context':[]}
        result=build_report({'q':packet},{'q':{'admitted':True}})
        self.assertTrue(result['queries']['q']['ai_scope_admitted'])
        self.assertIn('q',result['mandatory_manual_review_ids'])
        self.assertFalse(result['unflagged_implies_supported'])
