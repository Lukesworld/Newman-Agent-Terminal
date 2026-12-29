"""Deterministic policy tests for source and bytecode export; Docker remains CI gate."""
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import os

import build_reviewed_candidate as b
import publication_gate as g


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The lab's historical root fixture is deliberately pinned.
        first = Path(g.__file__).resolve().parent.parent.joinpath("nat.py").read_bytes()
        assert g.sha(first) == g.FIRST_HASH
        cls.base = g.derive(g.derive(first))
        cls.candidate = g.derive(cls.base)
        cls.context = dict(base_commit=g.STRICT_DEVELOPMENT, main_commit=g.PROTECTED_MAIN,
                           controller_commit="a"*40, run_id="12345")
        with patch.object(g,"test_source",return_value=True):
            cls.receipt = g.verify(cls.base,**cls.context)

    def test_build_actual_bytes_checked_hash_and_manifest(self):
        with tempfile.TemporaryDirectory() as td, patch.object(b,"test_source",return_value=True) as verify:
            root=Path(td); out=root/"built"
            result=b.build(self.base,self.receipt,runner_temp=root,output=out,**self.context)
            self.assertEqual(sorted(x.name for x in out.iterdir()),["build.json","nat.py","nat.pyc"])
            self.assertEqual((out/"nat.py").read_bytes(),self.candidate)
            self.assertEqual(result["candidate_sha256"],g.AUDIT_HASH)
            self.assertEqual(result["artifacts"]["nat.pyc"]["sha256"],g.sha((out/"nat.pyc").read_bytes()))
            self.assertEqual(json.loads((out/"build.json").read_bytes()),result)
            packet={**result}; digest=packet.pop("manifest_sha256")
            self.assertEqual(g.sha(g.canonical(packet)),digest)
            verify.assert_called_once_with(self.candidate.decode(),g.harnesses(g.select_recipe(self.base))[1])
            self.assertFalse(result["remote_write_authorized"])
            self.assertTrue(result["reproducible_bytecode"])
            self.assertEqual(result["live_inference_calls"],0)

    def test_no_output_on_runtime_failure(self):
        for value in (False,None,1):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as td,patch.object(b,"test_source",return_value=value):
                root=Path(td);out=root/"built"
                with self.assertRaisesRegex(ValueError,"runtime verification failed"):
                    b.build(self.base,self.receipt,runner_temp=root,output=out,**self.context)
                self.assertFalse(out.exists())

    def test_stale_or_forged_receipt_rejected_before_build(self):
        for changes in ({"candidate_sha256":"0"*64},{"receipt_sha256":"0"*64},{"remote_write_authorized":True}):
            with self.subTest(changes=changes),tempfile.TemporaryDirectory() as td,patch.object(b,"test_source") as verify:
                root=Path(td);out=root/"built"
                with self.assertRaises(ValueError):
                    b.build(self.base,{**self.receipt,**changes},runner_temp=root,output=out,**self.context)
                self.assertFalse(out.exists());verify.assert_not_called()
        with tempfile.TemporaryDirectory() as td,patch.object(b,"test_source") as verify:
            with self.assertRaises(ValueError):
                b.build(self.base,self.receipt,runner_temp=Path(td),output=Path(td)/"built",
                        **{**self.context,"base_commit":"b"*40})
            verify.assert_not_called()

    def test_refuse_existing_or_outside_output(self):
        with tempfile.TemporaryDirectory() as td,patch.object(b,"test_source") as verify:
            root=Path(td); existing=root/"existing";existing.mkdir()
            link=root/"link";link.symlink_to(existing,target_is_directory=True)
            for output in (existing,link,root.parent/"outside-build"):
                with self.subTest(output=output),self.assertRaises(ValueError):
                    b.build(self.base,self.receipt,runner_temp=root,output=output,**self.context)
            verify.assert_not_called()

    def test_cli_requires_actual_checkout_and_base_match(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            base=root/"base.py";base.write_bytes(self.base)
            receipt=root/"receipt.json";receipt.write_bytes(g.canonical(self.receipt))
            out=root/"built"
            args=["--base-file",str(base),"--receipt",str(receipt),"--output-dir",str(out)]
            env={"GITHUB_REPOSITORY":g.REPOSITORY,"GITHUB_REF":g.LAB_REF,"GITHUB_RUN_ATTEMPT":"1",
                 "GITHUB_SHA":self.context["controller_commit"],"GITHUB_RUN_ID":"12345","RUNNER_TEMP":td}
            refs={"HEAD":self.context["controller_commit"],"refs/nat-proof/development":g.STRICT_DEVELOPMENT,
                  "refs/nat-proof/main":g.PROTECTED_MAIN}
            with patch.dict(os.environ,env,clear=True),patch.object(b,"_ref",side_effect=lambda k:refs[k]), \
                 patch.object(b,"_verified_base",return_value=self.base+b"\n"), patch.object(b,"test_source") as verify, \
                 redirect_stderr(io.StringIO()):
                self.assertEqual(b.main(args),1);self.assertFalse(out.exists());verify.assert_not_called()
            with patch.dict(os.environ,env,clear=True),patch.object(b,"_ref",return_value="b"*40), \
                 patch.object(b,"_verified_base") as source,patch.object(b,"test_source") as verify,redirect_stderr(io.StringIO()):
                self.assertEqual(b.main(args),1);source.assert_not_called();verify.assert_not_called()
            with patch.dict(os.environ,env,clear=True),patch.object(b,"_ref",side_effect=lambda k:refs[k]), \
                 patch.object(b,"_verified_base",return_value=self.base),patch.object(b,"test_source",return_value=True), \
                 redirect_stdout(io.StringIO()):
                self.assertEqual(b.main(args),0)
                self.assertEqual((out/"nat.py").read_bytes(),self.candidate)
            # Existing build cannot be overwritten on retry.
            with patch.dict(os.environ,env,clear=True),patch.object(b,"_ref",side_effect=lambda k:refs[k]), \
                 patch.object(b,"_verified_base",return_value=self.base),patch.object(b,"test_source") as verify, \
                 redirect_stderr(io.StringIO()):
                self.assertEqual(b.main(args),1);verify.assert_not_called()


if __name__=="__main__":
    unittest.main()
