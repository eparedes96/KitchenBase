"""Checks that the guard refuses anything outside the harvest folder or allowed hosts."""
import os
import tempfile
import unittest
from pathlib import Path

from cosecha.guard import ROOT, GuardError, check_url, safe_open, safe_path

SETTINGS = {"allowed_domains": ["example.org"]}


class GuardTest(unittest.TestCase):
    def test_inside_is_allowed(self):
        self.assertEqual(safe_path("bandeja/x.json"), ROOT / "bandeja" / "x.json")

    def test_parent_escape_is_blocked(self):
        for bad in ["../x.txt", "bandeja/../../x.txt", "C:/Windows/win.ini", str(ROOT.parent / "x")]:
            with self.assertRaises(GuardError):
                safe_path(bad)

    def test_dot_dot_inside_is_resolved(self):
        self.assertEqual(safe_path("bandeja/../logs/x.txt"), ROOT / "logs" / "x.txt")
        with self.assertRaises(GuardError):
            safe_path("logs/../../" + ROOT.name + "_otra/x.txt")  # sibling with a similar name

    def test_symlink_out_is_blocked(self):
        with tempfile.TemporaryDirectory() as outside:
            link = ROOT / "tests" / "_tmp_link_out"
            try:
                os.symlink(outside, link, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not allowed for this user")
            try:
                with self.assertRaises(GuardError):
                    safe_path("tests/_tmp_link_out/x.txt")
                with self.assertRaises(GuardError):
                    safe_open("tests/_tmp_link_out/x.txt", "w")
            finally:
                os.unlink(link)

    @unittest.skipUnless(os.name == "nt", "8.3 short names exist only on Windows")
    def test_windows_short_names(self):
        import ctypes
        def short(path):
            buf = ctypes.create_unicode_buffer(1024)
            ctypes.windll.kernel32.GetShortPathNameW(str(path), buf, 1024)
            return buf.value or str(path)
        # The harvest folder written short is either recognised as inside or refused
        # ("fails closed"); it must never resolve anywhere else.
        try:
            self.assertEqual(safe_path(Path(short(ROOT)) / "logs"), ROOT / "logs")
        except GuardError:
            pass
        # A folder outside, written short, is always refused.
        with self.assertRaises(GuardError):
            safe_path(Path(short(ROOT.parent)) / "x.txt")
        with self.assertRaises(GuardError):
            safe_path(Path(short(Path.home())) / "x.txt")

    def test_network(self):
        check_url("http://127.0.0.1:11434/api/chat", SETTINGS)
        check_url("https://www.example.org/receta", SETTINGS)
        for bad in ["https://evil.com/", "http://www.example.org/", "http://127.0.0.1:8080/",
                    "https://example.org.evil.com/", "http://0.0.0.0:11434/api/chat"]:
            with self.assertRaises(GuardError):
                check_url(bad, SETTINGS)


if __name__ == "__main__":
    unittest.main()
