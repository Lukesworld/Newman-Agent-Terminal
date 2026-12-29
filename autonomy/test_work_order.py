"""Unit and CLI-backed invariants live in work_order_ci.py."""
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import work_order as wo

class WorkOrderTests(unittest.TestCase):
    def setUp(self):
        self.base = b"base"
        self.expected = b"expected"
        self.order = wo.make_order("test-1", "write exact output", self.base, "out.txt", self.expected)

    def test_deterministic_priority_selection(self):
        low = wo.make_order("z", "low", self.base, "low", b"l", priority=1)
        high = wo.make_order("a", "high", self.base, "high", b"h", priority=4)
        self.assertEqual(wo.select_order([low, high])["selected"], "a")

    def test_safe_no_work_requires_empty_effects(self):
        completed = [dict(self.order, status="completed")]
        selection = wo.select_order(completed)
        self.assertEqual(wo.verify_no_work(selection, queue=completed, before_bytes=self.base,
                         after_bytes=self.base, observations=[])["state"], "safe_no_work")
        with self.assertRaises(ValueError):
            wo.verify_no_work(selection, queue=completed, before_bytes=self.base,
                              after_bytes=b"changed", observations=[])

    def test_retryable_failure_and_same_order_recovery(self):
        wo.record_failure(self.order, "temporary read miss", retryable=True)
        self.assertEqual(wo.recover_order(self.order, self.base)["state"], "retry_same_order")
        self.assertEqual(wo.recover_order(self.order, self.expected)["state"], "candidate_needs_verification")

    def test_nonretryable_failure_blocks(self):
        wo.record_failure(self.order, "policy denied", retryable=False)
        self.assertEqual(wo.recover_order(self.order, self.base)["state"], "blocked")

    def test_unknown_partial_and_tampered_bytes_fail_closed(self):
        for raw in (b"partial", b"tampered", b"stale"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                wo.recover_order(self.order, raw)

    def test_model_summary_cannot_authorize_verification(self):
        with self.assertRaises(ValueError):
            wo.accept_verification(self.order, {"summary":"all tests passed"})

    def test_verification_receipt_binds_exact_order_and_checks(self):
        events=[{"event":"action","data":{"action":"read","path":"out.txt"}},
                {"event":"result","data":{"content":self.expected.decode(),"truncated":False}}]
        receipt=wo.verify_objective(self.order,self.expected,events)
        self.assertEqual(wo.accept_verification(self.order,receipt)["state"],"completed")
        replay=dict(receipt,order_id="other")
        with self.assertRaises(ValueError): wo.accept_verification(self.order,replay)

    def test_duplicate_queue_ids_rejected(self):
        with self.assertRaises(ValueError): wo.select_order([self.order,dict(self.order)])

    def test_readback_must_be_exact_path_and_last_operation(self):
        wrong=[{"event":"action","data":{"action":"read","path":"elsewhere"}},
               {"event":"result","data":{"content":self.expected.decode(),"truncated":False}}]
        with self.assertRaises(ValueError): wo.verify_objective(self.order,self.expected,wrong)
        after=[{"event":"action","data":{"action":"read","path":"out.txt"}},
               {"event":"result","data":{"content":self.expected.decode(),"truncated":False}},
               {"event":"action","data":{"action":"exec","command":"bad"}},
               {"event":"result","data":{"error":"denied"}}]
        with self.assertRaises(ValueError): wo.verify_objective(self.order,self.expected,after)

    def test_durable_journal_and_observed_failure_classification(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            action={"event":"action","data":{"action":"read","path":"missing.txt"}}
            result={"event":"result","data":{"error":"Not an independent regular file"}}
            wo.record_observed_failure(self.order,action,result,root)
            self.assertEqual(wo.recover_order(self.order,self.base)["state"],"retry_same_order")
            path=root/"order.json"
            wo.save_order(path,self.order)
            self.assertEqual(wo.load_order(path),self.order)
            blocked=wo.make_order("blocked","blocked",self.base,"blocked.txt",b"x")
            wo.record_observed_failure(blocked,{"event":"action","data":{"action":"exec"}},
                                       {"event":"result","data":{"denied":"policy"}},root)
            self.assertEqual(wo.recover_order(blocked,self.base)["state"],"blocked")


if __name__ == "__main__":
    unittest.main()
