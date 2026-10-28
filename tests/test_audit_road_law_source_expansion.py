import unittest

from tools.data.audit_road_law_source_expansion import extract_symbol_witnesses


class RoadLawExpansionAuditTests(unittest.TestCase):
    def test_extracts_symbol_and_context(self):
        rows = extract_symbol_witnesses("Căn cứ Luật số 36/2024/QH15 để thực hiện quy định này.", 2)
        self.assertEqual(rows[0]["normalized_symbol"], "362024qh15")
        self.assertEqual(rows[0]["page"], 2)
        self.assertIn("Căn cứ", rows[0]["context"])

    def test_cyrillic_cp_normalizes_in_witness(self):
        rows = extract_symbol_witnesses("Sửa đổi Nghị định 236/2026/NĐ-CР.", 1)
        self.assertEqual(rows[0]["normalized_symbol"], "2362026nđcp")


if __name__ == "__main__":
    unittest.main()
