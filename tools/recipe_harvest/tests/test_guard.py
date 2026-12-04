"""Checks that the guard refuses anything outside the harvest folder or allowed hosts."""
import unittest

from cosecha.guard import ROOT, GuardError, check_url, safe_path

SETTINGS = {"allowed_domains": ["example.org"]}


class GuardTest(unittest.TestCase):
    def test_inside_is_allowed(self):
        self.assertEqual(safe_path("bandeja/x.json"), ROOT / "bandeja" / "x.json")

    def test_parent_escape_is_blocked(self):
        for bad in ["../x.txt", "bandeja/../../x.txt", "C:/Windows/win.ini", str(ROOT.parent / "x")]:
            with self.assertRaises(GuardError):
                safe_path(bad)

    def test_network(self):
        check_url("http://127.0.0.1:11434/api/chat", SETTINGS)
        check_url("https://www.example.org/receta", SETTINGS)
        for bad in ["https://evil.com/", "http://www.example.org/", "http://127.0.0.1:8080/",
                    "https://example.org.evil.com/", "http://0.0.0.0:11434/api/chat"]:
            with self.assertRaises(GuardError):
                check_url(bad, SETTINGS)


if __name__ == "__main__":
    unittest.main()
