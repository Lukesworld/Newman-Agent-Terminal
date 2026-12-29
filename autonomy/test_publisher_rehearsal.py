"""Actual disposable file-protocol pre-receive policy tests."""
import unittest
import publisher_rehearsal as p

class PublisherRehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result=p.rehearse()

    def test_actual_server_ref_boundary(self):
        d=self.result["denied"]
        self.assertEqual(d["main"],"fixed-ref-only")
        self.assertEqual(d["other_branch"],"fixed-ref-only")
        self.assertEqual(d["multi_ref"],"one-ref-only")
        self.assertEqual(d["delete"],"no-create-delete-noop")

    def test_actual_server_scope_and_exact_bytes(self):
        d=self.result["denied"]
        self.assertEqual(d["trusted_workflow"],"nat-only")
        self.assertEqual(d["extra_file"],"nat-only")
        self.assertEqual(d["wrong_bytes"],"source-bytes")
        self.assertEqual(d["symlink_mode"],"regular-file")
        self.assertEqual(d["executable_mode"],"regular-file")

    def test_actual_server_stale_and_stop_boundary(self):
        d=self.result["denied"]
        self.assertEqual(d["wrong_parent"],"one-parent-fast-forward")
        self.assertEqual(d["merge_parent"],"one-parent-fast-forward")
        self.assertEqual(d["stale_expected_base"],"stale-lease")
        self.assertEqual(d["replay_after_accept"],"stale-lease")
        self.assertEqual(d["main_mismatch"],"protected-main")
        self.assertEqual(d["stop"],"stop-or-unknown")
        self.assertEqual(d["unknown_stop"],"stop-or-unknown")

    def test_one_accepted_fast_forward_only(self):
        r=self.result
        self.assertEqual(r["denied_count"],16)
        self.assertEqual(r["accepted_count"],1)
        self.assertTrue(r["main_unchanged"])
        self.assertTrue(r["only_development_ref_advanced"])
        self.assertTrue(r["only_nat_py_changed"])
        self.assertEqual(r["candidate_sha256"],p.sha(p.CANDIDATE))

    def test_disposable_and_inert(self):
        r=self.result
        self.assertEqual(r["transport"],"file:// receive-pack")
        self.assertEqual(r["configured_remotes"],0)
        self.assertFalse(r["candidate_executed"])
        self.assertEqual(r["inference_calls"],0)
        self.assertFalse(r["production_write_authorized"])

if __name__=="__main__":
    unittest.main()
