#!/usr/bin/env python3
"""Host-side gate tests only; candidate executes exclusively in real Docker CI."""
from pathlib import Path
import unittest
from unittest.mock import patch

import adversarial_parser_probe as probe
from publication_gate import SECOND_HASH, THIRD_HASH, sha


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / 'nat.py').read_bytes()

    def test_exact_registered_bytes(self):
        base, candidate = probe.exact_sources(self.source)
        self.assertEqual(sha(base), SECOND_HASH)
        self.assertEqual(sha(candidate), THIRD_HASH)
        self.assertEqual(probe.exact_sources(base), (base, candidate))
        for unreviewed in (candidate, base+b'\n', b'', 'not bytes'):
            with self.assertRaises(ValueError):
                probe.exact_sources(unreviewed)

    def test_harnesses_compile_without_execution(self):
        before, after = probe.harnesses()
        for harness in (before, after):
            compile(harness, '<adversarial-harness>', 'exec')
            self.assertIn('prove_audit_corruption(action)', harness)
            self.assertIn('inherited guard regressed', harness)
            for name, *_ in probe.CASES:
                self.assertIn(name, harness)
        self.assertNotEqual(before, after)

    def test_requires_positive_container_exit_both(self):
        for result, calls in (([False],1), ([True,False],2), ([1],1), ([True,None],2)):
            with patch.object(probe,'test_source',side_effect=result) as docker:
                with self.assertRaisesRegex(ValueError,'positive assertion container did not pass'):
                    probe.prove(self.source)
                self.assertEqual(docker.call_count,calls)

    def test_proof_report_uses_exact_source_and_expectations(self):
        base, candidate = probe.exact_sources(self.source)
        before, after = probe.harnesses()
        with patch.object(probe,'test_source',side_effect=[True,True]) as docker:
            result = probe.prove(self.source)
        self.assertEqual(docker.call_args_list[0].args,(base.decode(),before))
        self.assertEqual(docker.call_args_list[1].args,(candidate.decode(),after))
        self.assertEqual(result['cases_each'],13)
        self.assertEqual(result['base_counterexamples'],13)
        self.assertEqual(result['candidate_counterexamples'],10)
        self.assertEqual(len(result['candidate_fixed']),3)
        self.assertEqual([len(result['candidate_remaining'][x]) for x in ('audit','envelope-guard','latent')],[2,4,4])


if __name__ == '__main__':
    unittest.main()
