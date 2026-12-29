"""Offline artifact verifier: fixtures only, no Docker, provider or network."""
import hashlib
import io
import json
import stat
import unittest
from unittest.mock import patch
import warnings
import zipfile

import acceptance_gate
import publication_gate as gate
import verify_publication_artifact as v


class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = (acceptance_gate.ROOT / "nat.py").read_bytes()
        cls.controller = "a" * 40
        cls.run_id = "98765"
        cls.expected = dict(expected_controller=cls.controller,
                            expected_run_id=cls.run_id,
                            actual_development=gate.FIRST_DEVELOPMENT,
                            actual_main=gate.PROTECTED_MAIN)
        # No Docker: construct the documented receipt using the real policy
        # and mocked successful harnesses, then verify it independently.
        with patch.object(gate, "test_source", return_value=True):
            cls.receipt = gate.verify(
                cls.base, base_commit=gate.FIRST_DEVELOPMENT,
                main_commit=gate.PROTECTED_MAIN,
                controller_commit=cls.controller, run_id=cls.run_id,
            )
        cls.receipt_raw = gate.canonical(cls.receipt) + b"\n"

    def handoff(self, receipt_raw=None, **overrides):
        if receipt_raw is None:
            receipt_raw = self.receipt_raw
        result = {
            "schema": "nat-engineering-handoff-v1",
            "repository": gate.REPOSITORY, "ref": gate.LAB_REF,
            "commit": self.controller, "run_id": self.run_id, "run_attempt": "1",
            "operator_label": "owner",
            "run_url": f"https://github.com/{gate.REPOSITORY}/actions/runs/{self.run_id}",
            "outcomes": {key: "success" for key in v.OUTCOME_KEYS},
            "verified": True, "next_operator": v.NEXT_OPERATOR,
            "policy": v.POLICY,
            "publication_receipt_sha256": hashlib.sha256(receipt_raw).hexdigest(),
        }
        result.update(overrides)
        return result

    def archive(self, *, receipt_raw=None, handoff_raw=None, extras=(),
                handoff_changes=None):
        if receipt_raw is None:
            receipt_raw = self.receipt_raw
        if handoff_raw is None:
            handoff_raw = (json.dumps(self.handoff(receipt_raw, **(handoff_changes or {})), indent=2)
                           + "\n").encode()
        stream = io.BytesIO()
        with warnings.catch_warnings(), zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
            warnings.simplefilter("ignore", UserWarning)
            z.writestr("handoff.json", handoff_raw)
            z.writestr("publication.json", receipt_raw)
            for name, content in extras:
                z.writestr(name, content)
        return stream.getvalue()

    def verify(self, archive=None, base=None, **changes):
        if archive is None:
            archive = self.archive()
        if base is None:
            base = self.base
        expected = dict(self.expected, expected_archive_sha256=hashlib.sha256(archive).hexdigest())
        expected.update(changes)
        return v.verify_artifact(archive, base, **expected)

    def test_valid_artifact_uses_real_receipt_policy_without_execution(self):
        with patch.object(gate, "validate_receipt", wraps=gate.validate_receipt) as validate, \
             patch.object(gate, "test_source", side_effect=AssertionError("no execution")) as execute:
            self.assertEqual(self.verify(), gate.derive(self.base))
            validate.assert_called_once_with(
                self.receipt, self.base, actual_development=gate.FIRST_DEVELOPMENT,
                actual_main=gate.PROTECTED_MAIN, expected_controller=self.controller,
                expected_run_id=self.run_id,
            )
            execute.assert_not_called()

    def test_digest_and_external_identifiers_are_mandatory(self):
        for change in ({"expected_archive_sha256": "0" * 64},
                       {"expected_controller": "b" * 40},
                       {"expected_run_id": "98766"},
                       {"actual_development": "c" * 40},
                       {"actual_main": "d" * 40},
                       {"expected_run_id": 98765}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify(**change)
        with self.assertRaises(ValueError):
            self.verify(base=self.base + b"\n")

    def test_handoff_scope_and_attempt_and_digest(self):
        for change in ({"repository": "other/repo"}, {"ref": gate.TARGET_REF},
                       {"schema": "unknown"}, {"run_attempt": "2"},
                       {"run_attempt": 1}, {"run_id": "98766"},
                       {"run_url": "https://example.invalid/"},
                       {"publication_receipt_sha256": "0" * 64},
                       {"verified": 1}, {"verified": False},
                       {"operator_label": "arbitrary"}, {"extra": "value"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify(self.archive(handoff_changes=change))

    def test_all_seven_outcomes_required(self):
        outcomes = {key: "success" for key in v.OUTCOME_KEYS}
        for bad in ({**outcomes, "compile_result": "failure"},
                    {**outcomes, "extra_result": "success"},
                    {key: value for key, value in outcomes.items() if key != "publication_result"},
                    {**outcomes, "report_result": 1}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.verify(self.archive(handoff_changes={"outcomes": bad}))

    def test_duplicate_json_keys_and_noncanonical_encoding(self):
        handoff = (json.dumps(self.handoff(), indent=2) + "\n").encode()
        duplicate_handoff = handoff.replace(b'"policy_result": "success"',
            b'"policy_result": "success", "policy_result": "success"', 1)
        duplicate_receipt = self.receipt_raw.replace(b'"status":"candidate"',
            b'"status":"candidate","status":"candidate"', 1)
        for kwargs in ({"handoff_raw": duplicate_handoff},
                       {"handoff_raw": json.dumps(self.handoff()).encode()},
                       {"handoff_raw": handoff + b"\n"},
                       {"receipt_raw": duplicate_receipt},
                       {"receipt_raw": json.dumps(self.receipt, indent=2).encode()},
                       {"receipt_raw": self.receipt_raw[:-1]}):
            with self.subTest(kwargs=list(kwargs)), self.assertRaises(ValueError):
                self.verify(self.archive(**kwargs))

    def test_recomputed_receipt_and_non_candidate_fail_policy(self):
        for change in ({"candidate_sha256": "0" * 64}, {"status": "no-candidate"},
                       {"recipe_id": "unknown"}, {"base_commit": "e" * 40},
                       {"remote_write_authorized": True}, {"unrecognized": "data"}):
            bad = {**self.receipt, **change}
            bad.pop("receipt_sha256")
            bad["receipt_sha256"] = hashlib.sha256(gate.canonical(bad)).hexdigest()
            archive = self.archive(receipt_raw=gate.canonical(bad) + b"\n")
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.verify(archive)

    def test_no_extra_duplicate_missing_or_oversized_zip_members(self):
        bad_zips = (
            self.archive(extras=(("extra.json", b"{}"),)),
            self.archive(extras=(("handoff.json", b"{}"),)),
            self.archive(extras=(("../escape", b"x"),)),
            self.archive(receipt_raw=b"x" * (v.MAX_MEMBER + 1)),
            self.archive() + b"junk",
            b"x" * (v.MAX_ARCHIVE + 1),
        )
        for bad in bad_zips:
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                self.verify(bad)
        missing = io.BytesIO()
        with zipfile.ZipFile(missing, "w") as z:
            z.writestr("publication.json", self.receipt_raw)
        with self.assertRaises(ValueError):
            self.verify(missing.getvalue())

    def test_symlink_member_rejected(self):
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w") as z:
            link = zipfile.ZipInfo("handoff.json")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(link, b"publication.json")
            z.writestr("publication.json", self.receipt_raw)
        with self.assertRaises(ValueError):
            self.verify(zbuf.getvalue())

    def test_wrong_candidate_from_policy_is_not_returned(self):
        with patch.object(gate, "validate_receipt", return_value=b"not-reviewed"):
            with self.assertRaises(ValueError):
                self.verify()


if __name__ == "__main__":
    unittest.main()
