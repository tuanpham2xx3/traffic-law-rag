import unittest
from pathlib import Path

from tools.data.discover_road_law_sources import discover, extract_pdf_links, normalized_identity, visible_text


class RoadLawSourceDiscoveryTests(unittest.TestCase):
    def test_extracts_only_official_pdf_links_and_deduplicates(self):
        html = '''<a href="https://datafiles.chinhphu.vn/a.pdf">A</a>
                  <a href="https://datafiles.chinhphu.vn/a.pdf">A2</a>
                  <a href="https://evil.example/b.pdf">B</a>
                  <a href="/page.html">C</a>'''
        self.assertEqual(extract_pdf_links(html, "https://vanban.chinhphu.vn/doc"),
                         ["https://datafiles.chinhphu.vn/a.pdf"])

    def test_relative_official_pdf_is_supported(self):
        self.assertEqual(extract_pdf_links('<a href="/files/x.pdf">x</a>',
                                           "https://vanban.chinhphu.vn/doc"),
                         ["https://vanban.chinhphu.vn/files/x.pdf"])

    def test_visible_text_removes_script_and_decodes_entities(self):
        self.assertEqual(visible_text('<script>bad</script><b>12/2025/TT-BCA&nbsp;</b>'),
                         "12/2025/TT-BCA")

    def test_cyrillic_lookalike_in_official_symbol_matches(self):
        self.assertEqual(normalized_identity("236/2026/NĐ-CР"),
                         normalized_identity("236/2026/NĐ-CP"))

    def test_discovery_rejects_missing_pinned_artifact_before_network(self):
        config = {
            "sources": [{"source_id": "x"}],
            "parent_gate_path": "missing-gate.json",
            "parent_gate_sha256": "0" * 64,
            "gold_registry_path": "missing-gold.json",
            "gold_registry_sha256": "0" * 64,
        }
        with self.assertRaisesRegex(ValueError, "pinned artifact identity mismatch"):
            discover(config, Path(self._testMethodName))


if __name__ == "__main__":
    unittest.main()
