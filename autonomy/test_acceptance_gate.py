"""Independent policy tests of the inert fixed-branch gate."""
import unittest
from unittest.mock import patch
import acceptance_gate as g

class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.candidate = (g.ROOT / "nat.py").read_bytes()
        cls.base = g.baseline_fixture(cls.candidate)

    def args(self, **overrides):
        params = dict(repository=g.REPOSITORY, target_ref=g.TARGET,
            target_head=g.BASE_COMMIT, main_head=g.BASE_COMMIT,
            base=self.base, candidate=self.candidate, changed_paths=["nat.py"],
            stop_requested=False)
        params.update(overrides)
        return params

    def test_exact_reviewed_plan_is_inert(self):
        result = g.plan_fixed_branch(**self.args())
        self.assertEqual(result["target_ref"], "refs/heads/autonomous-development")
        self.assertEqual(result["expected_head"], g.BASE_COMMIT)
        self.assertFalse(result["remote_write_authorized"])
        self.assertEqual(result["regression"], {"baseline_defects_reproduced":2, "valid_responses":2, "invalid_rejected":13})

    def test_default_and_ambiguous_stop_fail_closed(self):
        params = self.args()
        del params["stop_requested"]
        with self.assertRaises(ValueError):
            g.plan_fixed_branch(**params)
        for stop in (True, None, 0, "false"):
            with self.subTest(stop=stop), self.assertRaises(ValueError):
                g.plan_fixed_branch(**self.args(stop_requested=stop))

    def test_no_protected_or_arbitrary_ref(self):
        for ref in (g.MAIN, "refs/heads/nat-controller-lab-v2", "autonomous-development", "refs/tags/prod", g.TARGET+"/evil"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                g.plan_fixed_branch(**self.args(target_ref=ref))

    def test_wrong_repository_and_stale_heads(self):
        for kwargs in ({"repository":"other/repo"}, {"main_head":"a"*40},
                       {"target_head":"b"*40}, {"target_head":None}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                g.plan_fixed_branch(**self.args(**kwargs))

    def test_only_nat_py_diff(self):
        for paths in ([], ["./nat.py"], ["nat.py","autonomy/test_policy.py"], ["nat.py","nat.py"],
                      [".github/workflows/controller-lab.yml"]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                g.plan_fixed_branch(**self.args(changed_paths=paths))

    def test_unreviewed_bytes_never_execute(self):
        with patch.object(g, "_infer_callable", side_effect=AssertionError("must not execute")) as probe:
            for kwargs in ({"base":self.base+b"\n"}, {"candidate":self.candidate+b"\n"},
                           {"candidate":self.base}, {"candidate":"not bytes"}):
                with self.subTest(kwargs=tuple(kwargs)), self.assertRaises(ValueError):
                    g.plan_fixed_branch(**self.args(**kwargs))
            probe.assert_not_called()

    def test_inverse_fixture_exact_pins(self):
        self.assertEqual(g.sha(self.base), g.BASE_HASH)
        self.assertEqual(g.sha(self.candidate), g.CANDIDATE_HASH)
        with self.assertRaises(ValueError):
            g.baseline_fixture(self.candidate+b"\n")

    def test_real_branch_rehearsal(self):
        result = g.rehearse(self.candidate)
        self.assertTrue(result["main_unchanged"])
        self.assertTrue(result["development_fast_forward"])
        self.assertTrue(result["stale_lease_rejected"])
        self.assertEqual(result["remote_count"], 0)
        self.assertEqual(result["changed_paths"], ["nat.py"])
        self.assertFalse(result["remote_write_authorized"])

    def test_docker_rehearsal_uses_same_fixed_harness(self):
        with patch("run.test_source", side_effect=[True, True, True]) as run:
            result = g.docker_proof(self.candidate)
            self.assertEqual(result["baseline_control"], "pass")
            self.assertEqual(result["baseline_regression"], "reproduced-both")
            self.assertEqual(result["candidate_regression"], "pass")
            self.assertEqual(run.call_count, 3)
            a, b, c = [call.args for call in run.call_args_list]
            self.assertEqual(a[0], self.base.decode())
            self.assertEqual(b[0], self.base.decode())
            self.assertEqual(c[0], self.candidate.decode())
            self.assertTrue(b[1].startswith(a[1]))
            self.assertTrue(c[1].startswith(a[1]))
            self.assertIn("assert invoke(bad) == EXPECTED", b[1])
            self.assertIn("except ValueError", c[1])

    def test_docker_proof_fails_closed_on_any_failed_run(self):
        for sequence in ([False], [True, False], [True, True, False]):
            with self.subTest(sequence=sequence), patch("run.test_source", side_effect=sequence) as run:
                with self.assertRaises(ValueError):
                    g.docker_proof(self.candidate)
                self.assertEqual(run.call_count, len(sequence))

if __name__ == "__main__":
    unittest.main()
