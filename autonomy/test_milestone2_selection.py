"""Independent attacks on Todd's newest-evidence gate; no real API calls."""
import unittest
from unittest.mock import patch
import review_contract as r

PARENT = "a"*40
OLDER = "b"*40

def run(commit, run_id, number, **extra):
    return {"id": run_id, "run_number": number, "workflow_id": r.WORKFLOW_ID,
            "repository":{"full_name":r.REPO}, "head_repository":{"full_name":r.REPO},
            "status":"completed", "conclusion":"success", "head_sha":commit,
            "head_branch":r.BRANCH, "run_attempt":1, **extra}

def listing(*rows):
    return {"total_count":len(rows), "workflow_runs":list(rows)}

def record(commit, run_id, recovery=False):
    proof = {"commit":commit, "run_id":str(run_id)}
    if not recovery:
        proof.update(artifact_id="21", archive_sha256="c"*64)
    return {"schema": r.RECOVERY_SCHEMA if recovery else r.SCHEMA,
            "parent_commit": PARENT, "previous_verified": proof}

class IndependentSelection(unittest.TestCase):
    def test_nearest_parent_beats_later_number_on_older_commit(self):
        # A late workflow dispatch on an older commit must not beat ancestry.
        rows = {r.RUN_LIST.format(PARENT):listing(run(PARENT,11,5)),
                r.RUN_LIST.format(OLDER):listing(run(OLDER,99,100))}
        for recovery in (False,True):
            with self.subTest(recovery=recovery), patch.object(r,"get",side_effect=rows.__getitem__):
                with self.assertRaisesRegex(ValueError,"newest eligible"):
                    r.select_latest_run(record(OLDER,99,recovery), [PARENT,OLDER])
                self.assertEqual(r.select_latest_run(record(PARENT,11,recovery), [PARENT,OLDER])["id"],11)

    def test_pending_or_rerun_cannot_disappear_into_older_success(self):
        for invalid in (run(PARENT,12,6,status="in_progress",conclusion=None),
                        run(PARENT,12,6,run_attempt=2)):
            rows = {r.RUN_LIST.format(PARENT):listing(run(PARENT,11,5),invalid)}
            with patch.object(r,"get",side_effect=rows.__getitem__), self.assertRaises(ValueError):
                r.select_latest_run(record(PARENT,11), [PARENT,OLDER])

    def test_expired_identity_drift_is_not_observed_by_recovery_result(self):
        # The current recovery packet deliberately claims no archive identity.
        # Show the remaining non-atomic observation limitation, not write authority.
        rec = record(PARENT,11,True)
        row = run(PARENT,11,5)
        def artifacts(id):
            return {"total_count":1,"artifacts":[{
                "id":id, "name":"nat-engineering-handoff-11-1", "expired":True,
                "workflow_run":{"id":11,"head_sha":PARENT,"head_branch":r.BRANCH}
            }]}
        with patch.object(r,"verify_ancestry",return_value=[PARENT,OLDER]), \
             patch.object(r,"get",side_effect=[listing(row),row,artifacts(100),listing(row),artifacts(101)]):
            evidence = r.verify_remote(rec)
        self.assertEqual(evidence["archive_state"],"expired")
        self.assertIs(evidence["artifact_metadata_verified"],False)
        self.assertIs(evidence["archive_bytes_verified"],False)

class Rebaseline(unittest.TestCase):
    def setUp(self):
        self.rec = {"schema":r.REBASELINE_SCHEMA,"parent_commit":PARENT,"previous_verified":{"commit":PARENT,"run_id":"11","latest_attempt":2}}
        self.latest = run(PARENT,11,5,run_attempt=2,conclusion="failure")
        self.original = run(PARENT,11,5)
    def run_check(self, latest=None, original=None, artifacts=None, more=()):
        latest = self.latest if latest is None else latest
        original = self.original if original is None else original
        artifacts = {"total_count":0,"artifacts":[]} if artifacts is None else artifacts
        rows = {r.RUN_LIST.format(PARENT):listing(latest,*more),"/actions/runs/11":latest,"/actions/runs/11/attempts/1":original,"/actions/runs/11/artifacts?per_page=100":artifacts}
        with patch.object(r,"verify_ancestry",return_value=[PARENT,OLDER]), patch.object(r,"get",side_effect=rows.__getitem__):
            return r.verify_remote(self.rec)
    def test_exact_original_success_rebaseline(self):
        e=self.run_check()
        self.assertEqual(e["archive_state"],"missing-not-proven-expired")
        self.assertIs(e["archive_bytes_verified"],False)
        self.assertEqual(e["failed_latest_attempt"],2)
    def test_pending_rerun_rejected(self):
        with self.assertRaises(ValueError):self.run_check(latest=run(PARENT,11,5,run_attempt=2,status="in_progress",conclusion=None))
    def test_failed_first_attempt_rejected(self):
        with self.assertRaises(ValueError):self.run_check(original=run(PARENT,11,5,conclusion="failure"))
    def test_newer_run_cannot_be_ignored(self):
        with self.assertRaises(ValueError):self.run_check(more=(run(PARENT,12,6),))
    def test_live_first_attempt_artifact_blocks_missing_recovery(self):
        item={"id":21,"name":"nat-engineering-handoff-11-1","expired":False,"workflow_run":{"id":11,"head_sha":PARENT,"head_branch":r.BRANCH}}
        with self.assertRaises(ValueError):self.run_check(artifacts={"total_count":1,"artifacts":[item]})
    def test_older_ancestor_forbidden(self):
        self.rec["previous_verified"]["commit"]=OLDER
        with self.assertRaises(ValueError):self.run_check()

if __name__ == "__main__":
    unittest.main()
