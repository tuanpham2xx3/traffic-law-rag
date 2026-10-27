import unittest
import tempfile
import json
from pathlib import Path

from tools.data.rebuild_corrected_source_edition import map_rows, audit_mapping


class CorrectedSourceMappingTests(unittest.TestCase):
    def row(self, cid, text, article='42'):
        return {'chunk_id': cid, 'doc_id': 'D', 'text': text,
                'article_path': {'article': article}, 'page_start': 2, 'page_end': 2}

    def test_same_id_different_body_is_not_exact(self):
        old = self.row('a', 'old body')
        new = self.row('a', 'new body')
        self.assertEqual(map_rows([old], [new])[0]['status'], 'unmatched')

    def test_body_maps_across_article_correction(self):
        old = self.row('a', 'same body')
        new = self.row('b', 'same body', '45')
        result = map_rows([old], [new])[0]
        self.assertEqual(result['new_ids'], ['b'])
        self.assertEqual(result['status'], 'exact_body_metadata_changed')

    def test_duplicate_body_is_quarantined(self):
        result = map_rows([self.row('a', 'body')], [self.row('b', 'body'), self.row('c', 'body')])[0]
        self.assertEqual(result['status'], 'ambiguous')

    def test_merged_fragment_is_not_claimed_exact(self):
        result = map_rows([self.row('a', 'fragment body')], [self.row('b', 'prefix fragment body suffix', '45')])[0]
        self.assertEqual(result['status'], 'contained_requires_review')

    def audit_fixture(self, old, new):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'old.jsonl'
            source.write_text(json.dumps(old) + '\n', encoding='utf-8')
            (root / 'source-corpus.candidate.jsonl').write_text(json.dumps(new) + '\n', encoding='utf-8')
            (root / 'chunk-mapping.json').write_text(json.dumps(map_rows([old], [new])), encoding='utf-8')
            return audit_mapping(source, root)

    def test_actual_missing_legal_tokens_block_conservation_gate(self):
        report = self.audit_fixture(self.row('a', 'fine amount 100'), self.row('b', 'fine amount'))
        self.assertEqual(report['gate'], 'STOP_CONTENT_LOSS_UNRESOLVED')
        self.assertEqual(report['findings'][0]['unmatched_token_spans'], ['100'])

    def test_chapter_marker_move_requires_matching_metadata(self):
        old = self.row('a', 'legal body Chương III')
        new = self.row('b', 'legal body')
        self.assertEqual(self.audit_fixture(old, new)['gate'], 'STOP_CONTENT_LOSS_UNRESOLVED')
        new['article_path']['chapter'] = 'Chương III'
        self.assertEqual(self.audit_fixture(old, new)['gate'], 'PASS_CONTENT_CONSERVATION_DIAGNOSTIC')


if __name__ == '__main__':
    unittest.main()
