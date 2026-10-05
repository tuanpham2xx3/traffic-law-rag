"""Invented neutral probes only; no historical cases or labels."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import unittest

from tools.eval.frozen_legacy_v2 import evaluate_legacy_reference
from tools.eval.frozen_legacy_v2 import legal_candidate_verifier as verifier
from tools.eval.frozen_legacy_v2 import role_aware_numeric_guard_v2 as numeric
from tools.eval.frozen_legacy_v2 import conditional_contradiction_guard as condition


class FrozenLegacyTests(unittest.TestCase):
    def setUp(self):
        self.cid = 'LAW-SYNTH::dieu_1'
        self.chunks = [dict(chunk_id=self.cid, doc_id='LAW-SYNTH', content_hash='synthetic-body',
                            article_path={'article': '1'}, official_symbol='SYNTHETIC-ONLY',
                            text='Nguoi lai xe phai mang theo giay phep lai xe.')]
        self.query = 'Nguoi lai xe phai mang theo giay phep lai xe?'
        self.answer = self.chunks[0]['text']

    def evaluate(self, answer=None, citations=None, chunks=None):
        return evaluate_legacy_reference(self.query, answer or self.answer,
                                         [self.cid] if citations is None else citations,
                                         self.chunks if chunks is None else chunks)

    def test_native_positive_negative_and_chain(self):
        before = copy.deepcopy(self.chunks)
        for answer, expected in [(self.answer, True), (self.answer + ' Thoi han 987 ngay.', False)]:
            with self.subTest(answer=answer):
                result = self.evaluate(answer)
                native = verifier.verify_claim_aware_answer(query=self.query, answer=answer,
                            citations=[self.cid], admitted_chunks=self.chunks)
                native = numeric.apply_numeric_roles(native, answer=answer, citations=[self.cid],
                                                     admitted_chunks=self.chunks)
                native = condition.apply_contradiction_guard(native, answer=answer,
                            citations=[self.cid], admitted_chunks=self.chunks)
                self.assertEqual(result['report'], native)
                self.assertEqual(result['passed'], expected)
                self.assertFalse(result['historicalParity'])
                self.assertTrue(result['shadowOnly'])
                self.assertTrue(result['noOverride'])
                self.assertEqual(result, self.evaluate(answer))
        self.assertEqual(before, self.chunks)
        self.assertFalse(self.evaluate(citations=[])['passed'])

    def test_exact_condition_inversion(self):
        source = 'Nguoi lai xe dap ung dieu kien thi duoc tham gia.'
        chunks = copy.deepcopy(self.chunks)
        chunks[0]['text'] = source
        result = self.evaluate(answer='Nguoi lai xe dap ung dieu kien thi khong duoc tham gia.', chunks=chunks)
        self.assertFalse(result['passed'])
        self.assertEqual(len(result['report']['conditional_contradiction_guard']['clashes']), 1)

    def test_input_identity_rejections(self):
        for citations, chunks in [([self.cid, self.cid], self.chunks),
                                 (['outside'], self.chunks),
                                 ([self.cid], self.chunks * 2),
                                 ([self.cid], [{'chunk_id': self.cid}])]:
            with self.subTest(citations=citations, chunks=chunks):
                with self.assertRaises(ValueError):
                    self.evaluate(citations=citations, chunks=chunks)
        with self.assertRaises(ValueError):
            evaluate_legacy_reference('x' * 16385, self.answer, [self.cid], self.chunks)

    def test_exact_hashes_and_full_fields(self):
        result = self.evaluate()
        h = lambda value: hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        self.assertEqual(result['queryHash'], h(self.query))
        self.assertEqual(result['sourcePackHash'], h(self.chunks))
        self.assertEqual(result['draftHash'], h({'answer': self.answer, 'citations': [self.cid]}))
        self.assertEqual(result['citationHash'], h([self.cid]))
        changed = copy.deepcopy(self.chunks)
        changed[0]['unused_original_field'] = 'preserved'
        self.assertNotEqual(self.evaluate(chunks=changed)['sourcePackHash'], result['sourcePackHash'])

    def test_vendored_pins_and_import_isolation(self):
        root = Path(__file__).resolve().parents[1] / 'tools/eval/frozen_legacy_v2'
        manifest = json.loads((root / 'source_manifest.json').read_text())
        self.assertEqual(len(manifest['files']), 8)
        for entry in manifest['files']:
            body = (root / entry['file']).read_bytes()
            self.assertEqual(hashlib.sha256(body).hexdigest(), entry['vendored_sha256'])
            original = body.replace(b'from .', b'from traffic_rag.runtime.')
            self.assertEqual(hashlib.sha256(original).hexdigest(), entry['source_sha256'])
        # Other suite modules may already have imported the production runtime.
        # Measure this package's import closure in a fresh isolated interpreter.
        repo = Path(__file__).resolve().parents[1]
        probe = subprocess.run(
            [sys.executable, '-I', '-c',
             "import sys; sys.path.insert(0, sys.argv[1]); "
             "import tools.eval.frozen_legacy_v2; "
             "assert not any(n == 'traffic_rag.runtime' or "
             "n.startswith('traffic_rag.runtime.') for n in sys.modules)",
             str(repo)], cwd=repo, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(probe.returncode, 0, probe.stderr)


if __name__ == '__main__':
    unittest.main()
