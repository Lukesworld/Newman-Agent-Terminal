"""Trusted baseline and candidate checks. Run inside the isolated test container."""
import pathlib
import tempfile
import sys
import unittest
import json
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nat

class NATSmoke(unittest.TestCase):
    def test_safe_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder).resolve()
            self.assertEqual(nat.safe_path(root, "src/file.py"), root / "src/file.py")
            self.assertEqual(nat.safe_path(root, "."), root)
            for path in ("../escape", "/etc/passwd", ".git/config", "src/.secret", "a/../../b"):
                with self.subTest(path=path):
                    with self.assertRaises(ValueError):
                        nat.safe_path(root, path)
            (root / "link").symlink_to("/tmp")
            with self.assertRaises(ValueError):
                nat.safe_path(root, "link/file")
    def test_clean(self):
        self.assertEqual(nat.clean("a\x1b\x00b\n\tc"), "ab\n\tc")
    def test_no_redirect(self):
        self.assertIsNone(nat.NoRedirect().redirect_request(None,None,302,"",{},"https://example.com"))
    def test_inference_completion(self):
        valid = {"finish_reason":"stop","message":{"role":"assistant","content":'{"action":"finish"}'}}
        cases = [
            ({"choices":[valid]}, True),
            ({"result":{"choices":[valid]},"success":True}, True),
            ({"choices":[dict(valid,finish_reason="length")]}, False),
            ({"choices":[dict(valid,finish_reason="tool_calls")]}, False),
            ({"choices":[]}, False),
            ({"choices":[valid,valid]}, False),
            ({"choices":[valid],"success":False}, False),
            ({"choices":[dict(valid,message=dict(valid["message"],role="user"))]}, False),
            ({"choices":[dict(valid,message=dict(valid["message"],tool_calls=[{}]))]}, False),
            ({"choices":[dict(valid,message=dict(valid["message"],refusal="denied"))]}, False),
        ]
        for payload, accepted in cases:
            with self.subTest(payload=payload):
                response=mock.MagicMock()
                response.__enter__.return_value.read.return_value=json.dumps(payload).encode()
                with mock.patch.object(nat.urllib.request,"build_opener") as opener:
                    opener.return_value.open.return_value=response
                    if accepted:
                        self.assertEqual(nat.infer("https://fixture.invalid","fixture","model",[]),{"action":"finish"})
                    else:
                        with self.assertRaises(ValueError):
                            nat.infer("https://fixture.invalid","fixture","model",[])

    def test_inference_size(self):
        response=mock.MagicMock()
        response.__enter__.return_value.read.return_value=b" "*2_000_001
        with mock.patch.object(nat.urllib.request,"build_opener") as opener:
            opener.return_value.open.return_value=response
            with self.assertRaisesRegex(ValueError,"too large"):
                nat.infer("https://fixture.invalid","fixture","model",[])

    def test_model_default(self):
        self.assertTrue(nat.MODEL.startswith("@cf/"))

if __name__ == "__main__":
    unittest.main()
