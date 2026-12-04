"""Safety boundaries for the source-only demo exporter."""
import importlib.util
from pathlib import Path
import tempfile
import json
import unittest

spec = importlib.util.spec_from_file_location("export_final_demo", Path(__file__).parents[1] / "tools/ops/export_final_demo.py")
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


class ExportSafetyTests(unittest.TestCase):
    def test_archive_paths_reject_escape_and_windows_paths(self):
        for value in ("../escape", "/escape", "traffic_rag/../../escape", "C:/escape", "traffic_rag\\escape"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                exporter.safe_member(value)
        self.assertEqual(str(exporter.safe_member("traffic_rag/api/main.py")), "traffic_rag/api/main.py")

    def test_secret_and_generated_files_excluded(self):
        for value in ((".env.local",), ("node_modules", "x.js"), (".vercel", "project.json"), ("api.py.prehotfix",), ("secrets", "config.json")):
            self.assertTrue(exporter.excluded(value))
        self.assertFalse(exporter.excluded(("src", "api.ts")))

    def test_existing_destination_refused_before_reading_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            with self.assertRaises(FileExistsError):
                exporter.export(destination / "missing-repo", destination / "missing-thesis", destination)

    def test_private_key_content_refused(self):
        with self.assertRaises(ValueError):
            exporter.checked_bytes(b"-----BEGIN PRIVATE KEY-----", "fixture")

    def test_finalize_refuses_changed_existing_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            original = b"original"
            (destination / "README.md").write_bytes(b"user modified")
            (destination / "PACKAGE_MANIFEST.json").write_text(json.dumps({"files": {"README.md": exporter.pins(original)}}))
            with self.assertRaisesRegex(ValueError, "Existing package file changed"):
                exporter.finalize_package(destination / "missing-repo", destination)
            self.assertEqual((destination / "README.md").read_bytes(), b"user modified")


if __name__ == "__main__":
    unittest.main()
