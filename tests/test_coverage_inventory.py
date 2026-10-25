import unittest

from tools.data.coverage_inventory import classify_content, classify_unit


class CoverageInventoryTests(unittest.TestCase):
    def chunk(self,text,cid='D::dieu_1::khoan_1::0001'):
        return {'chunk_id':cid,'doc_id':'D','text':text,'page_start':1}

    def test_placeholder_table_without_cells_is_not_price_source(self):
        kind,reason,flags=classify_content('1. Biểu 1:\nĐơn vị tính: 1.000 đồng/xe\n[Bảng tại PDF trang 3 đã được chuyển thành dữ kiện semantic đã kiểm chứng.]')
        self.assertEqual(kind,'table_placeholder')
        self.assertTrue(flags['has_table_placeholder'])

    def test_real_table_notes_are_preserved_but_prices_not_invented(self):
        text='[Bảng tại PDF trang 3 đã được chuyển thành dữ kiện semantic đã kiểm chứng.]\nNếu chỉ kiểm định phần nâng thì giá thu bằng 60% mức giá Biểu 2.'
        self.assertEqual(classify_content(text)[0],'normative_table_notes')

    def test_reference_to_form_is_not_a_blank_form(self):
        self.assertEqual(classify_content('Hồ sơ gồm văn bản đề nghị theo Mẫu số 01 kèm theo Nghị định này.')[0],'normative_procedure')
        self.assertEqual(classify_content('Mẫu số 01\nĐƠN ĐỀ NGHỊ\nHọ tên: [Cần điền thông tin]\nĐịa chỉ: ..............')[0],'blank_form')

    def test_holdout_and_unassigned_never_become_candidates(self):
        c=self.chunk('Người lái xe phải dừng phương tiện trước đèn đỏ.')
        for groups in ({},{'D::dieu_1':{'id':'g','split':'test'}}):
            row=classify_unit(c,c['text'],groups,{},set(),{},None)
            self.assertNotEqual(row['qualification'],'structural_pending_semantic')

    def test_missing_actor_stays_pending_semantic_never_qualified(self):
        c=self.chunk('2. Xây dựng, thống nhất quản lý cơ sở dữ liệu đăng kiểm.')
        row=classify_unit(c,c['text'],{'D::dieu_1':{'id':'g','split':'train'}},{},set(),{},None)
        self.assertEqual(row['qualification'],'structural_pending_semantic')
        self.assertFalse(row['semantic_qualified'])

    def test_exact_heldout_duplicate_blocks_source(self):
        import hashlib
        c=self.chunk('Người lái xe phải dừng phương tiện trước đèn đỏ.')
        digest=hashlib.sha256(c['text'].encode()).hexdigest()
        row=classify_unit(c,c['text'],{'D::dieu_1':{'id':'g','split':'train'}},{},{digest},{},None)
        self.assertEqual(row['qualification'],'blocked_cross_split_exact_duplicate')

    def test_empty_heading_and_implementation_are_not_sources(self):
        for text,kind in [('## Điều 4. Tổ chức thực hiện','heading_only'),('Thông tư này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2025.','implementation_boilerplate')]:
            self.assertEqual(classify_content(text)[0],kind)


if __name__=='__main__':unittest.main()
