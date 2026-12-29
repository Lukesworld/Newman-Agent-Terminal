"""Regression tests for NAT audit integrity and finish-claim gating."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nat


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


class AuditIntegrityTests(unittest.TestCase):
    def test_distinct_unicode_keys_survive_audit_serialization(self):
        secret = "fixture-token-7f3a"
        record = {"event": "action", "data": {"metadata": {"key": 1, "key\u200b": 2}, "token": secret}}
        line = nat.audit_json(record, secret)
        parsed = json.loads(line, object_pairs_hook=unique_pairs)
        self.assertEqual(parsed["data"]["metadata"], {"key": 1, "key\u200b": 2})
        self.assertNotIn(secret, line)
        self.assertIn(r"\u200b", line)

    def test_control_characters_are_json_escaped_not_removed(self):
        record = {"data": {"left\x00right": "value\x1b"}}
        line = nat.audit_json(record)
        parsed = json.loads(line, object_pairs_hook=unique_pairs)
        self.assertEqual(parsed, record)

    def test_token_redaction_with_json_escaped_unicode(self):
        secret = "fixture-\u2603-token"
        line = nat.audit_json({"token": secret}, secret)
        self.assertNotIn("fixture-", line)
        self.assertEqual(json.loads(line), {"token": "[REDACTED]"})


class FinishClaimTests(unittest.TestCase):
    def test_rejects_missing_wrong_type_and_unbounded_summary(self):
        history = [{"action": {"action": "read"}, "result": {"content": "source"}}]
        for summary in (None, 0, [], {}, "", "   ", "x" * 2001, "bad\x00summary"):
            with self.subTest(summary=type(summary).__name__):
                self.assertIsNotNone(nat.finish_blocker(summary, history))

    def test_rejects_finish_after_denied_or_failed_action(self):
        cases = (
            {"denied": "No interactive approval terminal"},
            {"error": "path blocked"},
            {"exit_code": 1, "timeout": False},
            {"exit_code": 0, "timeout": True},
        )
        for result in cases:
            with self.subTest(result=result):
                history = [{"action": {"action": "exec"}, "result": result}]
                self.assertIsNotNone(nat.finish_blocker("claim complete", history))

    def test_requires_observed_action_and_accepts_clean_results(self):
        self.assertIsNotNone(nat.finish_blocker("done", []))
        self.assertIsNone(nat.finish_blocker("source inspected", [
            {"action": {"action": "read"}, "result": {"content": "source"}}
        ]))
        self.assertIsNone(nat.finish_blocker("tests passed", [
            {"action": {"action": "exec"}, "result": {"exit_code": 0, "timeout": False}}
        ]))

    def test_prior_denial_cannot_be_hidden_by_later_success(self):
        history = [
            {"action": {"action": "write"}, "result": {"denied": "outside workspace"}},
            {"action": {"action": "read"}, "result": {"content": "other file"}},
        ]
        self.assertIsNotNone(nat.finish_blocker("all done", history))


if __name__ == "__main__":
    unittest.main()
