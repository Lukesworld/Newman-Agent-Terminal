"""Trusted baseline and candidate checks. Run inside the isolated test container."""
import pathlib
import tempfile
import sys
import unittest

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
    def test_model_default(self):
        self.assertTrue(nat.MODEL.startswith("@cf/"))

if __name__ == "__main__":
    unittest.main()
