"""Policy/adapter tests only; live Docker proof is a separate CLI gate."""
import json
import io
from contextlib import redirect_stdout
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import acceptance_gate as first
import publication_gate as g

class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = (first.ROOT / "nat.py").read_bytes()
        # The lab keeps the exact first repaired source pinned independently.
        cls.original = first.baseline_fixture(cls.first)
        cls.controller = "a"*40

    def args(self, base_commit=g.FIRST_DEVELOPMENT, **kwargs):
        return dict(base_commit=base_commit, main_commit=g.PROTECTED_MAIN,
            controller_commit=self.controller, run_id="12345", **kwargs)

    def test_two_reviewed_transitions(self):
        self.assertEqual(g.derive(self.original),self.first)
        next_source=g.derive(self.first)
        self.assertEqual(g.sha(next_source),g.SECOND_HASH)
        self.assertEqual(next_source,self.first.replace(g.DUP_OLD,g.DUP_NEW,1))
        third = g.derive(next_source,"reject-json-constants-v1")
        self.assertEqual(g.sha(third),g.THIRD_HASH)
        self.assertEqual(third,next_source.replace(g.CONSTANT_OLD,g.CONSTANT_NEW,1))
        with self.assertRaises(ValueError):
            g.derive(third)  # incomplete historical source remains unreviewed
        strict = g.derive(next_source)
        self.assertEqual(g.sha(strict),g.STRICT_HASH)
        self.assertNotEqual(strict,third)
        audit = g.derive(strict)
        self.assertEqual(g.sha(audit),g.AUDIT_HASH)
        self.assertEqual(g.select_recipe(strict).recipe_id,"audit-structural-redaction-v1")
        with self.assertRaises(ValueError):
            g.derive(audit)

    def test_nonunique_or_unreviewed_input_rejected(self):
        for source in (self.first+b"\n", self.first+g.DUP_OLD, b"x"*20001, self.original+b"\n", "text"):
            with self.subTest(source_type=type(source).__name__), self.assertRaises(ValueError):
                g.derive(source)
        with self.assertRaises(ValueError):
            g.derive(self.first,"inference-completion-v1")

    def test_two_positive_exits_required(self):
        for results in ([False], [True, False], [None], [1]):
            with self.subTest(results=results),patch.object(g,"test_source",side_effect=results):
                with self.assertRaises(ValueError):
                    g.verify(self.first,**self.args())
        with patch.object(g,"test_source",side_effect=TimeoutError("fixture")):
            with self.assertRaises(TimeoutError):
                g.verify(self.first,**self.args())

    def test_harness_different_expected_outcomes(self):
        with patch.object(g,"test_source",side_effect=[True,True]) as test:
            r=g.verify(self.first,**self.args())
            a,b=[c.args for c in test.call_args_list]
            self.assertEqual(a[0],self.first.decode())
            self.assertEqual(b[0],g.derive(self.first).decode())
            self.assertIn("baseline defect not reproduced",a[1])
            self.assertIn("invalid inference was accepted",b[1])
            self.assertIn("synthetic-not-a-secret",a[1])
            self.assertIn("inherited inference guard regressed",b[1])
            self.assertEqual(r["proof"]["inherited_invalid_rejected_each"],2)
            self.assertTrue(r["proof"]["baseline_positive_exit"])
            self.assertTrue(r["proof"]["candidate_positive_exit"])
            self.assertFalse(r["remote_write_authorized"])

    def test_context_rejects_wrong_scope_and_stale_heads(self):
        changes=(
            {"base_commit":"f"*40}, {"main_commit":"f"*40}, {"target_ref":"refs/heads/main"},
            {"repository":"another/repo"}, {"changed_paths":["nat.py","autonomy/run.py"]},
            {"run_attempt":"2"}, {"controller_commit":"no"}, {"run_id":"0"},
        )
        with patch.object(g,"test_source") as test:
            for change in changes:
                args=self.args();args.update(change)
                with self.subTest(change=change),self.assertRaises(ValueError):
                    g.verify(self.first,**args)
            test.assert_not_called()

    def valid_receipt(self,base,commit):
        with patch.object(g,"test_source",return_value=True):
            return g.verify(base,**self.args(commit))

    def test_receipt_binds_all_fields_and_types(self):
        r=self.valid_receipt(self.first,g.FIRST_DEVELOPMENT)
        kwargs=dict(actual_development=g.FIRST_DEVELOPMENT,actual_main=g.PROTECTED_MAIN,
                    expected_controller=self.controller,expected_run_id="12345")
        self.assertEqual(g.validate_receipt(r,self.first,**kwargs),g.derive(self.first))
        for key,value in (("base_commit","f"*40),("candidate_sha256","0"*64),
                          ("target_ref","refs/heads/main"),("main_commit","f"*40),
                          ("controller_commit","f"*40),("run_id","999"),("recipe_id","unknown"),
                          ("changed_paths",["nat.py","worker.js"]),("remote_write_authorized",0)):
            bad={**r,key:value}
            bad.pop("receipt_sha256")
            bad["receipt_sha256"]=g.sha(g.canonical(bad))
            with self.subTest(key=key),self.assertRaises(ValueError):
                g.validate_receipt(bad,self.first,**kwargs)
        with self.assertRaises(ValueError):
            g.validate_receipt(r,self.first,**{**kwargs,"expected_run_id":"999"})

    def test_fake_two_cycle_compare_and_swap_and_main_isolation(self):
        refs={g.TARGET_REF:g.PROTECTED_MAIN,"refs/heads/main":g.PROTECTED_MAIN}
        source=self.original
        published=[]
        for base_commit,new_commit in ((g.PROTECTED_MAIN,g.FIRST_DEVELOPMENT),
                                       (g.FIRST_DEVELOPMENT,"d"*40)):
            receipt=self.valid_receipt(source,base_commit)
            candidate=g.validate_receipt(receipt,source,actual_development=refs[g.TARGET_REF],
                actual_main=refs["refs/heads/main"],expected_controller=self.controller,expected_run_id="12345")
            self.assertEqual(receipt["target_ref"],g.TARGET_REF)
            self.assertEqual(refs[g.TARGET_REF],receipt["base_commit"])
            refs[g.TARGET_REF]=new_commit  # fake fixed-ref CAS, no real writes
            published.append(candidate)
            self.assertEqual(refs["refs/heads/main"],g.PROTECTED_MAIN)
            with self.assertRaises(ValueError):
                g.validate_receipt(receipt,source,actual_development=refs[g.TARGET_REF],
                    actual_main=refs["refs/heads/main"],expected_controller=self.controller,expected_run_id="12345")
            source=candidate
        self.assertEqual(published,[self.first,g.derive(self.first)])

    def test_third_recipe_binds_live_second_commit_and_preserves_guards(self):
        base=g.derive(self.first)
        with patch.object(g,"test_source",side_effect=[True,True]) as test:
            receipt=g.verify(base,**self.args(g.SECOND_DEVELOPMENT))
            self.assertEqual(receipt["recipe_id"],"strict-json-envelope-v1")
            self.assertEqual(receipt["proof"]["inherited_invalid_rejected_each"],4)
            self.assertEqual(receipt["candidate_sha256"],g.STRICT_HASH)
            self.assertEqual(receipt["proof"]["candidate_invalid_rejected"],15)
            self.assertEqual(receipt["proof"]["baseline_valid_controls"],3)
            self.assertIn("nat.main()",test.call_args_list[0].args[1])
            self.assertIn("Infinity",test.call_args_list[0].args[1])
            self.assertFalse(receipt["remote_write_authorized"])
        with patch.object(g,"test_source") as test:
            with self.assertRaises(ValueError):
                g.verify(base,**self.args(g.FIRST_DEVELOPMENT))
            test.assert_not_called()

    def test_partial_receipt_is_superseded(self):
        base=g.derive(self.first)
        old=g.select_recipe(base,"reject-json-constants-v1")
        with patch.object(g,"test_source") as execute:
            with self.assertRaisesRegex(ValueError,"superseded"):
                g.verify(base,**self.args(g.SECOND_DEVELOPMENT),recipe_id=old.recipe_id)
            execute.assert_not_called()
        historical=g._packet(old,base_commit=g.SECOND_DEVELOPMENT,main_commit=g.PROTECTED_MAIN,
                             controller_commit=self.controller,run_id="12345",run_attempt="1")
        historical["receipt_sha256"]=g.sha(g.canonical(historical))
        with self.assertRaisesRegex(ValueError,"superseded"):
            g.validate_receipt(historical,base,actual_development=g.SECOND_DEVELOPMENT,
                actual_main=g.PROTECTED_MAIN,expected_controller=self.controller,expected_run_id="12345")
        with self.assertRaises(ValueError):
            g.verify(g.derive(base,old.recipe_id),**self.args("d"*40))

    def test_audit_recipe_binds_installed_strict_commit(self):
        strict = g.derive(g.derive(self.first))
        with patch.object(g,"test_source",side_effect=[True,True]) as test:
            receipt=g.verify(strict,**self.args(g.STRICT_DEVELOPMENT))
            self.assertEqual(receipt["recipe_id"],"audit-structural-redaction-v1")
            self.assertEqual(receipt["base_sha256"],g.STRICT_HASH)
            self.assertEqual(receipt["candidate_sha256"],g.AUDIT_HASH)
            proof=receipt["proof"]
            self.assertEqual((proof["baseline_valid_controls"],proof["candidate_valid_controls"]),(7,7))
            self.assertEqual(proof["baseline_defects_reproduced"],10)
            self.assertEqual(proof["candidate_audit_defects_resolved"],10)
            self.assertEqual(proof["inherited_invalid_rejected_each"],19)
            self.assertEqual((proof["baseline_invalid_json"],proof["baseline_credential_exposures"],proof["baseline_silent_payload_changes"]),(6,2,2))
            self.assertEqual((proof["candidate_invalid_json"],proof["candidate_credential_exposures"],proof["candidate_silent_payload_changes"]),(0,0,0))
            self.assertEqual(proof["candidate_invalid_rejected"],0)
            self.assertIn("EXPECT_FULL = True",test.call_args_list[0].args[1])
            self.assertIn("FIXED = False",test.call_args_list[0].args[1])
            self.assertIn("FIXED = True",test.call_args_list[1].args[1])
            self.assertFalse(receipt["remote_write_authorized"])
            self.assertEqual(test.call_args_list[0].args[0].encode(),strict)
            self.assertEqual(test.call_args_list[1].args[0].encode(),g.derive(strict))
        with patch.object(g,"test_source") as test:
            for stale in (g.PROTECTED_MAIN,g.FIRST_DEVELOPMENT,g.SECOND_DEVELOPMENT,"d"*40):
                with self.subTest(stale=stale),self.assertRaises(ValueError):
                    g.verify(strict,**self.args(stale))
            test.assert_not_called()

    def test_historical_strict_receipt_is_auditable_not_replayable(self):
        second = g.derive(self.first)
        strict = g.derive(second)
        receipt=self.valid_receipt(second,g.SECOND_DEVELOPMENT)
        common=dict(actual_main=g.PROTECTED_MAIN,expected_controller=self.controller,expected_run_id="12345")
        self.assertEqual(g.validate_receipt(receipt,second,actual_development=g.SECOND_DEVELOPMENT,**common),strict)
        with self.assertRaises(ValueError):
            g.validate_receipt(receipt,second,actual_development=g.STRICT_DEVELOPMENT,**common)
        with self.assertRaises(ValueError):
            g.validate_receipt(receipt,strict,actual_development=g.STRICT_DEVELOPMENT,**common)

    def test_audit_receipt_exact_binding_and_no_replay(self):
        strict=g.derive(g.derive(self.first))
        audit=g.derive(strict)
        receipt=self.valid_receipt(strict,g.STRICT_DEVELOPMENT)
        common=dict(actual_main=g.PROTECTED_MAIN,expected_controller=self.controller,expected_run_id="12345")
        self.assertEqual(g.validate_receipt(receipt,strict,actual_development=g.STRICT_DEVELOPMENT,**common),audit)
        with self.assertRaises(ValueError):
            g.validate_receipt(receipt,audit,actual_development="d"*40,**common)
        with self.assertRaises(ValueError):
            g.validate_receipt(receipt,strict,actual_development="d"*40,**common)
        forged={**receipt,"proof":{**receipt["proof"],"candidate_credential_exposures":1}}
        forged.pop("receipt_sha256")
        forged["receipt_sha256"]=g.sha(g.canonical(forged))
        with self.assertRaises(ValueError):
            g.validate_receipt(forged,strict,actual_development=g.STRICT_DEVELOPMENT,**common)

    def test_known_terminal_is_distinct_no_candidate(self):
        terminal=g.derive(g.derive(g.derive(self.first)))
        with patch.object(g,"test_source") as test:
            r=g.verify(terminal,**self.args("d"*40))
            self.assertEqual(r["status"],"no-candidate")
            self.assertIsNone(r["recipe_id"])
            self.assertIsNone(r["candidate_sha256"])
            self.assertEqual(r["changed_paths"],[])
            self.assertEqual(r["base_sha256"],g.AUDIT_HASH)
            self.assertEqual(r["proof"]["mode"],"not-applicable")
            self.assertFalse(r["remote_write_authorized"])
            test.assert_not_called()
            with self.assertRaises(ValueError):
                g.validate_receipt(r,terminal,actual_development="d"*40,
                    actual_main=g.PROTECTED_MAIN,expected_controller=self.controller,expected_run_id="12345")
            for base,commit,recipe in (
                (terminal+b"\n","d"*40,None),
                (terminal,g.FIRST_DEVELOPMENT,None),
                (terminal,g.STRICT_DEVELOPMENT,None),
                (terminal,"d"*40,"reject-duplicate-json-v1"),
            ):
                with self.subTest(commit=commit,recipe=recipe),self.assertRaises(ValueError):
                    g.verify(base,**self.args(commit,recipe_id=recipe))
            test.assert_not_called()

    def test_cli_requires_ci_context_and_bounded_paths(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            base=root/"base.py";base.write_bytes(self.first)
            output=root/"out"/"receipt.json"
            args=["publication_gate.py","--verify","--base-file",str(base),
                  "--base-commit",g.FIRST_DEVELOPMENT,"--main-commit",g.PROTECTED_MAIN,
                  "--output",str(output)]
            env={"RUNNER_TEMP":td,"GITHUB_REPOSITORY":g.REPOSITORY,"GITHUB_REF":g.LAB_REF,
                 "GITHUB_RUN_ATTEMPT":"1","GITHUB_SHA":self.controller,"GITHUB_RUN_ID":"12345"}
            with redirect_stdout(io.StringIO()),patch("sys.argv",args),patch.dict(os.environ,env,clear=True),patch.object(g,"test_source",return_value=True):
                self.assertEqual(g.main(),0)
                packet=json.loads(output.read_text())
                self.assertEqual(packet["controller_commit"],self.controller)
                self.assertEqual(packet["run_id"],"12345")
                self.assertEqual(g.main(),1)  # exclusive receipt, no overwrite
            with redirect_stdout(io.StringIO()),patch("sys.argv",args),patch.dict(os.environ,{**env,"GITHUB_SHA":""},clear=True),patch.object(g,"test_source") as test:
                self.assertEqual(g.main(),1)
                test.assert_not_called()
            with self.assertRaises(ValueError):
                g._write_receipt(root.parent/"escape.json",root,packet)

if __name__=="__main__":
    unittest.main()
