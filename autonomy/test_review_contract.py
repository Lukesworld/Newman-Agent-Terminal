"""Adversarial tests for the reciprocal review schema and metadata binding."""
import copy
import json
import unittest
from unittest.mock import patch
import review_contract as r


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.parent = "a" * 40
        self.record = {"schema": r.SCHEMA, "parent_commit": self.parent, "reviewer": "dot",
                       "counterpart": "chatgpt", "verdict": "qualified",
                       "previous_verified": {"commit": "b" * 40, "run_id": "12", "artifact_id": "23",
                                             "archive_sha256": "c" * 64},
                       **{field: "Concrete bounded evidence for " + field for field in r.TEXT_FIELDS}}
        self.run = {"id": 12, "workflow_id": r.WORKFLOW_ID, "repository": {"full_name": r.REPO},
                    "head_repository": {"full_name": r.REPO}, "status": "completed", "conclusion": "success",
                    "head_sha": "b" * 40, "head_branch": r.BRANCH, "run_attempt": 1}
        self.artifact = {"id": 23, "name": "nat-engineering-handoff-12-1", "digest": "sha256:" + "c" * 64,
                         "expired": False, "workflow_run": {"id": 12, "head_sha": "b" * 40, "head_branch": r.BRANCH}}

    def verify(self, obj=None):
        return r.validate(json.dumps(self.record if obj is None else obj).encode(), self.parent)

    def test_valid(self):
        self.assertEqual(self.verify(), self.record)

    def test_stale_parent(self):
        obj = dict(self.record, parent_commit="d" * 40)
        with self.assertRaises(ValueError): self.verify(obj)

    def test_missing_or_extra_field(self):
        for field in r.FIELDS:
            obj = dict(self.record); obj.pop(field)
            with self.assertRaises(ValueError): self.verify(obj)
        with self.assertRaises(ValueError): self.verify(dict(self.record, remote_write_authorized=True))

    def test_forged_labels_and_verdict(self):
        for changes in ({"reviewer": "chatgpt"}, {"counterpart": "owner"}, {"verdict": "approved"}):
            with self.assertRaises(ValueError): self.verify(dict(self.record, **changes))

    def test_bounded_text(self):
        for value in (" ", "x" * (r.MAX_TEXT + 1), "bad\x00text", [], None):
            with self.assertRaises(ValueError): self.verify(dict(self.record, evidence=value))

    def test_nested_duplicate(self):
        raw = json.dumps(self.record).replace('"run_id": "12"', '"run_id": "12", "run_id": "12"').encode()
        with self.assertRaises(ValueError): r.validate(raw, self.parent)

    def test_nonstandard_json(self):
        raw = json.dumps(self.record).replace('"verdict": "qualified"', '"verdict": NaN').encode()
        with self.assertRaises(ValueError): r.validate(raw, self.parent)

    def test_invalid_prior_ids(self):
        for field, value in (("run_id", True), ("artifact_id", "0"), ("commit", "wrong"), ("archive_sha256", "D" * 64)):
            obj = copy.deepcopy(self.record); obj["previous_verified"][field] = value
            with self.assertRaises(ValueError): self.verify(obj)

    def remote(self, run=None, artifact=None):
        with patch.object(r, "get", side_effect=[self.run if run is None else run,
                                                self.artifact if artifact is None else artifact]) as get:
            result = r.verify_remote(self.verify())
            self.assertEqual([c.args[0] for c in get.call_args_list], ["/actions/runs/12", "/actions/artifacts/23"])
            return result

    def test_public_get_refuses_wrong_path(self):
        with self.assertRaises(ValueError): r.get("/contents/nat.py")
        with self.assertRaises(ValueError): r.get("/actions/runs/0")

    def test_remote_valid(self):
        result = self.remote()
        self.assertIs(result["metadata_verified"], True)
        self.assertIs(result["archive_bytes_verified"], False)

    def test_remote_bad_run(self):
        for changes in ({"id": 13}, {"workflow_id": 1}, {"repository": {"full_name": "other/repo"}},
                        {"head_repository": None}, {"status": "in_progress"}, {"conclusion": "failure"},
                        {"head_sha": "e" * 40}, {"head_branch": "main"}, {"run_attempt": 2}, {"run_attempt": True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError): self.remote(run=dict(self.run, **changes))

    def test_remote_bad_artifact(self):
        for changes in ({"id": 24}, {"name": "nat-engineering-handoff-13-1"}, {"digest": "sha256:" + "d" * 64},
                        {"expired": True}, {"expired": None}, {"workflow_run": None},
                        {"workflow_run": {"id": 13, "head_sha": "b" * 40, "head_branch": r.BRANCH}},
                        {"workflow_run": {"id": 12, "head_sha": "e" * 40, "head_branch": r.BRANCH}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError): self.remote(artifact=dict(self.artifact, **changes))


    def test_boilerplate_original_counterexample(self):
        with self.assertRaises(ValueError):
            self.verify(dict(self.record, **{f: "Concrete bounded evidence" for f in r.TEXT_FIELDS}))

    def recovery(self, listing):
        obj = copy.deepcopy(self.record)
        obj["schema"] = r.RECOVERY_SCHEMA
        obj["previous_verified"].pop("artifact_id")
        obj["previous_verified"].pop("archive_sha256")
        with patch.object(r, "get", side_effect=[self.run, listing]) as get:
            result = r.verify_remote(self.verify(obj))
            self.assertEqual(get.call_args_list[-1].args[0], "/actions/runs/12/artifacts?per_page=100")
            return result

    def test_recovery_expired_and_purged(self):
        for listing, state in [
            ({"total_count": 1, "artifacts": [dict(self.artifact, expired=True)]}, "expired"),
            ({"total_count": 0, "artifacts": []}, "missing-not-proven-expired"),
        ]:
            result = self.recovery(listing)
            self.assertEqual(result["archive_state"], state)
            self.assertEqual(result["evidence_mode"], "fresh-revalidation-required")
            self.assertIs(result["archive_bytes_verified"], False)
            self.assertIs(result["artifact_metadata_verified"], False)

    def test_recovery_denies_live_ambiguous_incomplete(self):
        for listing in [
            {"total_count": 1, "artifacts": [self.artifact]},
            {"total_count": 2, "artifacts": [dict(self.artifact, expired=True)] * 2},
            {"total_count": 101, "artifacts": []},
            {"total_count": False, "artifacts": []},
            {"total_count": 1, "artifacts": [dict(self.artifact, expired=True, workflow_run=None)]},
            {"total_count": 1, "artifacts": [dict(self.artifact, expired=True, workflow_run={"id": 99})]},
        ]:
            with self.subTest(listing=listing), self.assertRaises(ValueError):
                self.recovery(listing)

    def test_recovery_does_not_claim_prior_archive(self):
        with self.assertRaises(ValueError):
            self.verify(dict(self.record, schema=r.RECOVERY_SCHEMA))

    def test_ancestry_requires_actual_first_parent_history(self):
        with patch.object(r.subprocess, "run") as command:
            command.return_value.stdout = (self.parent + "\n" + "b" * 40 + "\n").encode()
            r.verify_ancestry(self.verify(), self.parent)
            command.return_value.stdout = (self.parent + "\n").encode()
            with self.assertRaises(ValueError):
                r.verify_ancestry(self.verify(), self.parent)


if __name__ == "__main__":
    unittest.main()
