"""Adversarial tests for the reciprocal review schema and metadata binding."""
import copy
import json
import unittest
import urllib.error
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
                    "head_sha": "b" * 40, "head_branch": r.BRANCH, "run_attempt": 1, "run_number": 5}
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

    @staticmethod
    def runs(rows):
        return {"total_count": len(rows), "workflow_runs": rows}

    def mock_remote(self, obj=None, run=None, artifact=None, listing=None,
                    listings=None, history=None, change=None):
        obj = self.verify(obj)
        run = self.run if run is None else run
        artifact = self.artifact if artifact is None else artifact
        history = history or [self.parent, "b" * 40]
        paths = {r.RUN_LIST.format(self.parent): self.runs([]),
                 r.RUN_LIST.format("b" * 40): self.runs([self.run]),
                 "/actions/runs/12": run, "/actions/artifacts/23": artifact,
                 "/actions/runs/12/artifacts?per_page=100": listing}
        paths.update(listings or {})
        calls = []
        def api(path):
            calls.append(path)
            if change and path == change[0] and calls.count(path) >= 2:
                value = change[1]
            else:
                value = paths[path]
            if isinstance(value, Exception):
                raise value
            return value
        with patch.object(r.subprocess, "run") as command, patch.object(r, "get", side_effect=api):
            command.return_value.stdout = ("\n".join(history) + "\n").encode()
            return r.verify_remote(obj), calls

    def remote(self, run=None, artifact=None):
        result, calls = self.mock_remote(run=run, artifact=artifact)
        expected = [r.RUN_LIST.format(self.parent), r.RUN_LIST.format("b" * 40)]
        self.assertEqual(calls, expected + ["/actions/runs/12", "/actions/artifacts/23"]
                         + expected + ["/actions/artifacts/23"])
        return result

    def test_public_get_refuses_wrong_path(self):
        with self.assertRaises(ValueError): r.get("/contents/nat.py")
        with self.assertRaises(ValueError): r.get("/actions/runs/0")
        valid = r.RUN_LIST.format(self.parent)
        for wrong in (valid.replace(r.BRANCH, "main"), valid.replace(str(r.WORKFLOW_ID), "1"),
                      valid.replace(self.parent, "main"), valid + "&page=2"):
            with self.subTest(path=wrong), self.assertRaises(ValueError):
                r.get(wrong)

    def test_public_get_rejects_link_pagination(self):
        with patch.object(r.urllib.request, "build_opener") as builder:
            response = builder.return_value.open.return_value.__enter__.return_value
            response.headers = {"Link": '<https://api.github.com/?page=2>; rel="next"'}
            with self.assertRaisesRegex(ValueError, "Paginated"):
                r.get(r.RUN_LIST.format(self.parent))
            response.read.assert_not_called()
            response.headers = {}
            response.read.return_value = b'{"total_count":0,"workflow_runs":[]}'
            self.assertEqual(r.get(r.RUN_LIST.format(self.parent)), self.runs([]))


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

    def recovery_record(self):
        obj = copy.deepcopy(self.record)
        obj["schema"] = r.RECOVERY_SCHEMA
        obj["previous_verified"].pop("artifact_id")
        obj["previous_verified"].pop("archive_sha256")
        return obj

    def recovery(self, listing, **kwargs):
        result, calls = self.mock_remote(obj=self.recovery_record(), listing=listing, **kwargs)
        self.assertEqual(calls[-1], "/actions/runs/12/artifacts?per_page=100")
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

    def test_newer_ancestor_forces_fresh_evidence_in_both_schemas(self):
        newest = dict(self.run, id=22, run_number=6, head_sha=self.parent)
        for obj in (self.record, self.recovery_record()):
            with self.subTest(schema=obj["schema"]), self.assertRaisesRegex(ValueError, "newest"):
                self.mock_remote(obj=obj, listing={"total_count": 0, "artifacts": []},
                                 listings={r.RUN_LIST.format(self.parent): self.runs([newest])})

    def test_same_commit_order_is_run_number_not_api_order_or_id(self):
        # IDs are intentionally not chronological; first list item is not newest.
        newer = dict(self.run, id=11, run_number=6)
        for rows in ([self.run, newer], [newer, self.run]):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "newest"):
                self.mock_remote(listings={r.RUN_LIST.format("b" * 40): self.runs(rows)})
        older = dict(self.run, id=99, run_number=4)
        result, _ = self.mock_remote(listings={r.RUN_LIST.format("b" * 40): self.runs([self.run, older])})
        self.assertTrue(result["metadata_verified"])

    def test_first_parent_priority_even_when_run_number_is_older(self):
        nearest = dict(self.run, id=9, run_number=1, head_sha=self.parent)
        with self.assertRaisesRegex(ValueError, "newest"):
            self.mock_remote(listings={r.RUN_LIST.format(self.parent): self.runs([nearest])})

    def test_newer_rerun_or_pending_run_blocks_selection(self):
        for changes in ({"run_attempt": 2}, {"status": "in_progress", "conclusion": None},
                        {"status": "queued", "conclusion": None}):
            row = dict(self.run, id=22, run_number=6, head_sha=self.parent, **changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "provenance"):
                self.recovery({"total_count": 0, "artifacts": []},
                              listings={r.RUN_LIST.format(self.parent): self.runs([row])})

    def test_newer_terminal_first_attempt_failure_can_be_skipped(self):
        failed = dict(self.run, id=22, run_number=6, conclusion="failure", head_sha=self.parent)
        result = self.recovery({"total_count": 0, "artifacts": []},
                               listings={r.RUN_LIST.format(self.parent): self.runs([failed])})
        self.assertEqual(result["archive_state"], "missing-not-proven-expired")
        with self.assertRaisesRegex(ValueError, "No eligible"):
            self.mock_remote(listings={r.RUN_LIST.format("b" * 40): self.runs([dict(self.run, conclusion="failure")])})

    def test_list_fail_closed_on_ambiguous_or_malformed_records(self):
        path = r.RUN_LIST.format("b" * 40)
        for value in (
            self.runs([self.run, dict(self.run)]),
            self.runs([self.run, dict(self.run, id=13)]),
            self.runs([self.run, dict(self.run, run_number=7)]),
            self.runs([dict(self.run, workflow_id=9)]),
            self.runs([dict(self.run, head_branch="main")]),
            self.runs([dict(self.run, head_sha=self.parent)]),
            self.runs([dict(self.run, repository={"full_name":"fork/repo"})]),
            self.runs([dict(self.run, head_repository=None)]),
            self.runs([dict(self.run, run_attempt=True)]),
            self.runs([dict(self.run, run_number=None)]),
            self.runs([dict(self.run, status="in_progress")]),
            self.runs([dict(self.run, conclusion="unknown")]),
            self.runs([dict(self.run, conclusion=[])]),
            {"total_count": 101, "workflow_runs": [self.run]},
            {"total_count": 2, "workflow_runs": [self.run]},
            {"total_count": True, "workflow_runs": [self.run]},
            {"workflow_runs": []}, None,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.mock_remote(listings={path: value})

    def test_rate_limit_or_missing_metadata_is_not_empty_list(self):
        for status in (403, 404, 429, 503):
            err = urllib.error.HTTPError("https://api.github.com/", status, "test", None, None)
            with self.subTest(status=status), self.assertRaises(OSError):
                self.mock_remote(listings={r.RUN_LIST.format(self.parent): err})

    def test_concurrent_new_success_or_archive_reappearance_blocks_recovery(self):
        empty = {"total_count": 0, "artifacts": []}
        newest = dict(self.run, id=22, run_number=6, head_sha=self.parent)
        with self.assertRaisesRegex(ValueError, "newest"):
            self.recovery(empty, change=(r.RUN_LIST.format(self.parent), self.runs([newest])))
        with self.assertRaisesRegex(ValueError, "Live"):
            self.recovery(empty, change=("/actions/runs/12/artifacts?per_page=100",
                                        {"total_count":1, "artifacts":[self.artifact]}))

    def test_selected_detail_must_agree_with_list(self):
        with self.assertRaisesRegex(ValueError, "provenance mismatch"):
            self.mock_remote(run=dict(self.run, run_number=6))

    def test_ancestry_requires_actual_first_parent_history(self):
        with patch.object(r.subprocess, "run") as command:
            command.return_value.stdout = (self.parent + "\n" + "b" * 40 + "\n").encode()
            r.verify_ancestry(self.verify(), self.parent)
            command.return_value.stdout = (self.parent + "\n").encode()
            with self.assertRaises(ValueError):
                r.verify_ancestry(self.verify(), self.parent)


if __name__ == "__main__":
    unittest.main()
