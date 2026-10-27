import copy
import unittest
from tools.data.coverage_review_html import render_review


class CoverageReviewHtmlTests(unittest.TestCase):
    def test_source_hold_never_shows_historical_queries_as_approved(self):
        queries,atoms,inventory=self.fixture()
        html=render_review({'dataset_admission':'BLOCKED_BY_SOURCE_INTEGRITY'},queries,atoms,inventory,{'q1'},{'a1'},[])
        self.assertIn('ĐANG KHÓA DỮ LIỆU',html)
        self.assertNotIn('data-status="accepted"',html)
    def fixture(self):
        source={'doc_id':'TT-47','pdf_url':'https://pdf.example/law.pdf#page=99','page_start':43,'canonical_pdf_id':'law.pdf'}
        queries=[{'id':'q1','query':'<script>alert(1)</script>','answer':'A & B','positive_chunk_id':'s',
                  'topic':'inspection','required_facts':[{'fact':'Nội dung <b>','quote':'"quote" & exact'}]},
                 {'id':'q2','query':'Hỏi thêm','positive_chunk_id':'missing','required_facts':[]}]
        atoms=[{'atom_id':'a1','source_id':'s','fact':'Đã phủ','quote':'Q','qualified':True,'coverage':'new','topic':'inspection'},
               {'atom_id':'a2','source_id':'s','fact':'Còn thiếu','quote':'Q','qualified':True,'coverage':'new','topic':'fees'},
               {'atom_id':'a3','source_id':'s','fact':'Chưa đạt','quote':'Q','qualified':False,'coverage':'uncertain','qualification_reason':'thiếu ngữ cảnh'}]
        return queries,atoms,{'s':source}

    def test_model_and_source_text_are_escaped_and_source_page_is_physical(self):
        queries,atoms,inventory=self.fixture()
        html=render_review({'gate':'<unsafe>'},queries,atoms,inventory,{'q1'},{'a1'},[{'id':'q2','reasons':['<defect>']}])
        self.assertNotIn('<script>alert(1)</script>',html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',html)
        self.assertIn('https://pdf.example/law.pdf#page=43',html)
        self.assertNotIn('#page=99',html)
        self.assertIn('target="_blank" rel="noopener noreferrer"',html)
        self.assertIn('&lt;defect&gt;',html)

    def test_unsafe_pdf_url_is_not_linked(self):
        queries,atoms,inventory=self.fixture();inventory['s']['pdf_url']='javascript:alert(1)'
        html=render_review({},queries,atoms,inventory,{'q1'},set(),[])
        self.assertNotIn('href="javascript:',html)
        self.assertIn('Chưa có URL PDF đã xác minh',html)
        self.assertIn('Trang PDF chưa xác minh',html)

    def test_status_counts_filters_and_no_input_mutation(self):
        queries,atoms,inventory=self.fixture();inputs=(queries,atoms,inventory)
        before=copy.deepcopy(inputs)
        html=render_review({},queries,atoms,inventory,{'q1'},{'a1'},[])
        self.assertEqual(inputs,before)
        self.assertEqual(html.count('data-status="accepted"'),1)
        self.assertEqual(html.count('data-status="quarantine"'),1)
        for status in ('covered','missing','excluded'):
            self.assertEqual(html.count('data-status="'+status+'"'),1)
        for control in ('search','doc','pdf','topic','status','page','atom','mode'):
            self.assertIn('id="'+control+'"',html)
        self.assertIn("normalize('NFD')",html)
        self.assertIn('lang="vi"',html)
