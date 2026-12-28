import json
import unittest
from unittest.mock import patch, MagicMock
import direct_review as d

class DirectTests(unittest.TestCase):
    def test_one_request_and_bounded_result(self):
        obj={"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":json.dumps({"old":"x","new":"y","reason":"test"})}}],"usage":{"prompt_tokens":50,"completion_tokens":20}}
        with patch.dict(d.os.environ,{"NAT_CF_AI_TOKEN":"fixture"},clear=True),patch.object(d.urllib.request,"build_opener") as build:
            opener=build.return_value
            opener.open.return_value.__enter__.return_value.read.return_value=json.dumps(obj).encode()
            self.assertEqual(d.review("x",True,"test")["new"],"y")
            self.assertEqual(opener.open.call_count,1)
            req=opener.open.call_args.args[0]
            self.assertEqual(req.full_url,d.URL)
            self.assertEqual(json.loads(req.data)["max_tokens"],2048)
            self.assertEqual(json.loads(req.data)["reasoning_effort"],"low")

    def test_reject_truncation(self):
        obj={"choices":[{"finish_reason":"length","message":{"role":"assistant","content":"{}"}}]}
        with patch.dict(d.os.environ,{"NAT_CF_AI_TOKEN":"fixture"},clear=True),patch.object(d.urllib.request,"build_opener") as build:
            build.return_value.open.return_value.__enter__.return_value.read.return_value=json.dumps(obj).encode()
            with self.assertRaises(ValueError): d.review("x",True,"test")
            self.assertEqual(build.return_value.open.call_count,1)

    def test_missing_token_never_calls_provider(self):
        with patch.dict(d.os.environ,{},clear=True),patch.object(d.urllib.request,"build_opener") as build:
            with self.assertRaises(ValueError): d.review("x",True,"test")
            build.assert_not_called()

if __name__=="__main__": unittest.main()
