import unittest

from tools.eval.calibrated_evidence_report_v2 import score_detection_v2, score_assertions_v2, wilson


class ReporterTests(unittest.TestCase):
    def test_unknown_duplicate_and_missing_keep_full_denominators(self):
        row = {'label_intents': [{'label_intent_id': 'l1'}, {'label_intent_id': 'l2'}],
               'detected_intents': [{'detected_intent_id': 'i1'}, {'detected_intent_id': 'i2'}, {'detected_intent_id': 'i3'}],
               'correspondence': [{'label_intent_id': 'l1', 'detected_intent_id': 'i1', 'relation': 'correspondence', 'decision': 'match'},
                                  {'label_intent_id': 'l1', 'detected_intent_id': 'i2', 'relation': 'duplicate', 'decision': 'nonmatch'},
                                  {'label_intent_id': 'l2', 'detected_intent_id': 'i3', 'relation': 'unknown', 'decision': 'unknown'}]}
        result = score_detection_v2(row)
        self.assertEqual((result['tp'], result['fp'], result['fn']), (1, 2, 1))
        self.assertEqual(result['recall'], .5)

    def test_known_bad_fragment_survives_unmapped_output(self):
        label = {'assertions': [{'start': 0, 'end': 5, 'status': 'contradicted'}]}
        result = score_assertions_v2('bad!!', 'ba?', [{'original_start': 0, 'original_end': 2,
            'rendered_start': 0, 'rendered_end': 2}], label)
        self.assertTrue(result['wrong_accept'])
        self.assertFalse(result['complete'])

    def test_unicode_partial_supported_is_unresolved(self):
        label = {'assertions': [{'start': 0, 'end': 3, 'status': 'supported'}]}
        result = score_assertions_v2('ệ😀x', 'ệ😀', [{'original_start': 0, 'original_end': 2,
            'rendered_start': 0, 'rendered_end': 2}], label)
        self.assertEqual(result['supported_assertions'], 0)
        self.assertFalse(result['all_rendered_claims_supported'])

    def test_zero_and_small_risk_interval(self):
        self.assertIsNone(wilson(0, 0))
        self.assertGreater(wilson(0, 16)[1], .19)
