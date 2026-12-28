"""Unit tests: no network, Docker or inference credentials required."""
import unittest
import run
from unittest import mock

class PolicyTests(unittest.TestCase):
    def test_no_change(self):
        self.assertIsNone(run.replacement("x=1\n", {"old":"","new":"","reason":"none"}))
    def test_proposal_schema_and_size(self):
        for proposal in [
            {"old":"1","new":"2","reason":"\x1b"},
            {"old":"1","new":"é"*1600,"reason":"large"},
            {"old":"1","new":"2","reason":"é"*260},
            {"old":"1","new":"2","reason":"bad","command":"x"},
            {"old":"1","new":"1","reason":"same"},
        ]:
            with self.subTest(proposal=proposal), self.assertRaises(ValueError):
                run.replacement("x=1\n",proposal)
        with self.assertRaises(ValueError):
            run.replacement("x=1\ny=1\n",{"old":"1","new":"2","reason":"ambiguous"})
    def test_invalid_response(self):
        for data in (None, [], {"proposal":[]}, {"response":"x"}, {"proposal":{},"raw":"x"}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                run.content_of(data)
    def test_bounded_credentialless_request(self):
        response=mock.MagicMock()
        response.__enter__.return_value.read.return_value=b'{"proposal":{"old":"1","new":"2","reason":"fixture"}}'
        opener=mock.MagicMock()
        opener.open.return_value=response
        with mock.patch.dict(run.os.environ,{"AUTONOMY_URL":"https://fixture.invalid/review","AUTONOMY_TOKEN":"f"*32},clear=True):
            with mock.patch.object(run.urllib.request,"build_opener",return_value=opener):
                self.assertEqual(run.request_review("x=1",True)["new"],"2")
                req=opener.open.call_args.args[0]
                self.assertEqual(req.get_method(),"POST")
                self.assertEqual(opener.open.call_args.kwargs["timeout"],90)
    def test_invalid_url_is_denied_before_network(self):
        for url in ("http://fixture.invalid/review","https://user:pass@fixture.invalid/review","https://fixture.invalid/review?x=1","https://fixture.invalid:81/review"):
            with mock.patch.dict(run.os.environ,{"AUTONOMY_URL":url,"AUTONOMY_TOKEN":"f"*32},clear=True), mock.patch.object(run.urllib.request,"build_opener") as opener:
                with self.assertRaises(ValueError):
                    run.request_review("x=1",True)
                opener.assert_not_called()

    def test_cycle_outcomes(self):
        for ai, smoke_results, proposal, expected in (
            (False, [True], None, 0),
            (False, [False], None, 1),
            (True, [True], {"old":"","new":"","reason":"none"}, 0),
            (True, [True, False], {"old":"1","new":"2","reason":"fixture"}, 1),
            (True, [True, True], {"old":"1","new":"2","reason":"fixture"}, 0),
            (True, [False, True], {"old":"1","new":"2","reason":"fixture"}, 1),
            (True, [True], {"command":"bad"}, 1),
        ):
            with self.subTest(ai=ai, expected=expected, smoke=smoke_results):
                with mock.patch.object(run.Path,"read_text",side_effect=["x=1\n","pass\n"]), \
                     mock.patch.object(run.shutil,"which",return_value="/fixture/docker"), \
                     mock.patch.object(run,"test_source",side_effect=smoke_results), \
                     mock.patch.object(run,"request_review",return_value=proposal) as reviewed, \
                     mock.patch.object(run,"report"), mock.patch("sys.argv",["run.py"]+["--ai"]*ai):
                    self.assertEqual(run.main(),expected)
                    self.assertEqual(reviewed.call_count,int(ai))

    def test_cycle_provider_error_returns_nonzero(self):
        with mock.patch.object(run.Path,"read_text",side_effect=["x=1\n","pass\n"]), \
             mock.patch.object(run.shutil,"which",return_value="/fixture/docker"), \
             mock.patch.object(run,"test_source",return_value=True), \
             mock.patch.object(run,"request_review",side_effect=OSError("fixture")), \
             mock.patch.object(run,"report"), mock.patch("sys.argv",["run.py","--ai"]):
            self.assertEqual(run.main(),1)

    def test_docker_policy(self):
        directory=mock.MagicMock()
        directory.__enter__.return_value="/fixture/input"
        with mock.patch.object(run.tempfile,"TemporaryDirectory",return_value=directory), \
             mock.patch.object(run.Path,"chmod"), mock.patch.object(run.Path,"write_text"), \
             mock.patch.object(run.subprocess,"run",return_value=mock.Mock(returncode=0)) as execute, \
             mock.patch.dict(run.os.environ,{"PATH":"/fixture","AUTONOMY_TOKEN":"fixture-secret","DOCKER_HOST":"tcp://fixture.invalid"},clear=True):
            self.assertTrue(run.test_source("x=1","pass"))
            self.assertEqual(execute.call_count,2)
            args=execute.call_args_list[0].args[0]
            self.assertIn("--host=unix:///var/run/docker.sock",args)
            for flag in ("--network=none","--pull=never","--read-only","--cap-drop=ALL","--security-opt=no-new-privileges","--user=65534:65534","--pids-limit=64","--memory=256m","--cpus=1","--log-driver=none"):
                self.assertIn(flag,args)
            self.assertEqual(execute.call_args_list[0].kwargs["env"],{"PATH":"/fixture"})
            self.assertEqual(args[args.index("-v")+1],"/fixture/input:/work:ro")
            self.assertEqual(execute.call_args_list[0].kwargs["timeout"],90)

if __name__ == "__main__":
    unittest.main()
