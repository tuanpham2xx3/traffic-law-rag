import unittest

from tools.data.improve_synthetic_pilot import choose_source, family, normalize, source_packet, topic


class SyntheticPilotV2Tests(unittest.TestCase):
    def chunk(self, cid='ND-168-2024::dieu_6::khoan_1::0001'):
        return {'doc_id':'ND-168-2024','chunk_id':cid,'text':'Quy tắc kiểm thử. '*30,
                'heading_chain':['Điều 6. Xử phạt người điều khiển xe ô tô'],
                'article_path':{'clause':'1'},'page_start':2,'page_end':2}

    def test_split_parts_share_same_family(self):
        self.assertEqual(family('LAW-ABC-2024-P1::dieu_1::x'),
                         family('LAW-ABC-2024-P2::dieu_1::y'))

    def test_question_normalization_does_not_depend_on_document_id(self):
        self.assertEqual(normalize('Theo ND-168-2024, phạt mấy?'),normalize('Theo ND-238-2026: phạt mấy!'))

    def test_source_packet_preserves_scope_and_body_hash(self):
        packet=source_packet(self.chunk())
        self.assertIn('xe ô tô',packet['text'])
        self.assertIn(self.chunk()['text'],packet['text'])
        self.assertNotEqual(packet['body_sha256'],packet['source_sha256'])

    def test_heldout_article_never_selected_for_repair(self):
        c=self.chunk()
        self.assertIsNone(choose_source(c['doc_id'],[c],set(),{family(c['chunk_id'])}))

    def test_boilerplate_not_selected(self):
        c=self.chunk();c['text']+=' Các cơ quan chịu trách nhiệm thi hành.'
        self.assertIsNone(choose_source(c['doc_id'],[c],set(),set()))

    def test_used_source_not_selected(self):
        c=self.chunk()
        self.assertIsNone(choose_source(c['doc_id'],[c],{c['chunk_id']},set()))

    def test_other_document_never_substituted(self):
        self.assertIsNone(choose_source('ND-238-2026',[self.chunk()],set(),set()))

    def test_topic_keeps_amendment_with_sanctions(self):
        self.assertEqual(topic('ND-238-2026'),'sanctions')


if __name__=='__main__':unittest.main()
