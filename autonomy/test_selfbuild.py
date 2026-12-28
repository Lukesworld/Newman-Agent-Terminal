import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import selfbuild as s

class SelfBuildTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.addCleanup(patch.stopall)
        self.source = "def infer():\n    return 1\n"
        self.fp = s.digest(self.source)
        self.commit = "a"*40
        patch.object(s,"STATE",Path(self.t.name)/"state.json").start()
        patch.object(s,"source_now",return_value=self.source).start()
        patch.object(s,"local_sha",return_value=self.commit).start()
        patch.object(s,"main_sha",return_value=self.commit).start()

    def issue(self,state="open",author=s.BOT):
        return {"number":7,"title":s.title_for(self.fp),"body":s.MARKER,
                "user":{"login":author},"state":state}

    def test_static_task(self):
        self.assertIn("completion validation",s.task_for(self.source))
        self.assertNotEqual(s.digest("x"),s.digest("y"))

    def test_human_issue_not_trusted(self):
        self.assertFalse(s.trusted_issue(self.issue(author="human"),self.fp))
        self.assertTrue(s.trusted_issue(self.issue(),self.fp))

    def test_pending_pr_skips(self):
        pr={"head":{"repo":{"full_name":s.REPO},"ref":s.PREFIX+"abc"}}
        with patch.object(s,"pages",return_value=[pr]),patch.object(s,"api") as api:
            s.plan()
            self.assertEqual(s.load()["status"],"skip")
            api.assert_not_called()

    def test_closed_task_skips_unchanged_source(self):
        with patch.object(s,"pages",side_effect=[[],[self.issue("closed")]]),patch.object(s,"api") as api:
            s.plan()
            self.assertEqual(s.load()["status"],"skip")
            api.assert_not_called()

    def test_creates_own_task(self):
        with patch.object(s,"pages",side_effect=[[],[]]),patch.object(s,"api",return_value=self.issue()) as api:
            s.plan()
            self.assertEqual(s.load()["issue"],7)
            self.assertEqual(s.load()["status"],"ready")
            self.assertEqual(api.call_args.args[:2],("POST","/issues"))

    def test_reuses_open_task(self):
        with patch.object(s,"pages",side_effect=[[],[self.issue()]]),patch.object(s,"api") as api:
            s.plan()
            self.assertEqual(s.load()["issue"],7)
            api.assert_not_called()

    def test_stale_publication_stops(self):
        s.save({"status":"candidate","fingerprint":self.fp,"commit":self.commit,"issue":7})
        with patch.object(s,"main_sha",return_value="b"*40),patch.object(s,"api") as api:
            with self.assertRaises(ValueError): s.publish()
            api.assert_not_called()

    def test_no_change_closes_task(self):
        s.save({"status":"no-change","fingerprint":self.fp,"commit":self.commit,"issue":7})
        with patch.object(s,"api",side_effect=[self.issue(),{},{}]) as api,patch.object(s,"pages",return_value=[]):
            s.publish()
            self.assertEqual(api.call_args.args,("PATCH","/issues/7",{"state":"closed"}))

    def test_candidate_only_writes_new_branch(self):
        s.save({"status":"candidate","fingerprint":self.fp,"commit":self.commit,"issue":7,
                "proposal":{"old":"return 1","new":"return 2","reason":"test"}})
        import base64
        remote={"content":base64.b64encode(self.source.encode()).decode(),"sha":"blob"}
        with patch.object(s,"api",side_effect=[self.issue(),{},remote,{},{"number":8}]) as api,patch.object(s,"pages",return_value=[]):
            s.publish()
            calls=[x.args for x in api.call_args_list]
            self.assertEqual(calls[1][2]["ref"],"refs/heads/"+s.PREFIX+self.fp[:24])
            self.assertEqual(calls[3][2]["branch"],s.PREFIX+self.fp[:24])
            self.assertTrue(calls[4][2]["draft"])
            self.assertEqual(calls[4][2]["base"],"main")

if __name__=="__main__":
    unittest.main()
