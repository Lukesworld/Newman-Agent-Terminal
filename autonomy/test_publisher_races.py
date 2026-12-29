"""Falsification of the local stop claim, and real concurrent Git CAS proof."""
import json
import unittest
import publisher_rehearsal as p

class RaceTests(unittest.TestCase):
    def test_stop_after_admission_does_not_revoke_inflight(self):
        result = p.rehearse("stop")
        print("STOP_RACE_EVIDENCE", json.dumps(result, sort_keys=True))
        self.assertTrue(result["stop_set_before_ref_update"])
        self.assertTrue(result["stop_race_counterexample"])
        self.assertEqual(result["successful_ref_updates"], 1)
        self.assertFalse(result["remote_write_authorized"])

    def test_concurrent_same_base_exactly_one_wins(self):
        result = p.rehearse("concurrent")
        print("CAS_RACE_EVIDENCE", json.dumps(result, sort_keys=True))
        self.assertEqual(result["admitted_before_ref_update"], 2)
        self.assertEqual(result["successful_ref_updates"], 1)
        self.assertTrue(result["concurrent_stale_ref_rejected"])
        self.assertTrue(result["main_unchanged"])

if __name__ == "__main__":
    unittest.main()
