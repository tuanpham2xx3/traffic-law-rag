import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "extract_tvpl_markers.py"
SPEC = importlib.util.spec_from_file_location("extract_tvpl_markers", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class MarkerExtractorTests(unittest.TestCase):
    def test_supplied_amend_guidance_anchor(self):
        source = (
            '<a name="dieu_7" class="clsBookmark clsopentGiaHan" '
            'data-action="use" data-type="amend-guidance"><b>Điều 7. '
            'Trách nhiệm của Bộ Giáo dục và Đào tạo</b></a>'
        )
        parser = MODULE.MarkerParser()
        parser.feed(source)
        self.assertEqual(len(parser.markers), 1)
        marker = parser.markers[0]
        self.assertEqual(marker["anchor"], "dieu_7")
        self.assertEqual(marker["data_type"], "amend-guidance")
        self.assertIn("Bộ Giáo dục", marker["text"])
        self.assertEqual(marker["outer_html"], source)

    def test_meta_charset_and_non_target_marker_inventory(self):
        raw = ('<meta charset="windows-1258"><a data-type="reference">x</a>').encode("ascii")
        text, encoding, replacements = MODULE.decode_html(raw)
        self.assertIn("reference", text)
        self.assertEqual(encoding, "windows-1258")
        self.assertEqual(replacements, 0)


if __name__ == "__main__":
    unittest.main()
