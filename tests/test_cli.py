"""Verify restoration-request-contract through its installed CLI."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import select
from urllib.error import HTTPError
from urllib.request import urlopen


def command(*args, expected=0, input=None, cwd=None):
    """Run the installed command and require the expected exit status."""
    result = subprocess.run(["restoration-request-contract", *args], input=input, text=True, cwd=cwd,
                            capture_output=True, timeout=12)
    if result.returncode != expected:
        raise AssertionError(f"status {result.returncode}: {result.stderr}")
    return result


class CommandTests(unittest.TestCase):
    """Exercise the external command and its resulting state."""


    def test_form_and_sheet(self):
        """Submit a real form POST and workbook through the same job contract."""
        folder = Path(__file__).resolve().parents[1] / "examples"
        expected = {"queued": [{"mode": "replace", "source": "scan-3", "background": "blue linen"}]}
        self.assertEqual(json.loads(command("--xlsx", folder / "requests.xlsx").stdout), expected)
        error = command("--xlsx", folder / "invalid.xlsx", expected=2)
        self.assertIn("requires source and background", error.stderr)
        self.assertEqual(error.stdout, "")
        with subprocess.Popen(["restoration-request-contract", "--port", "0"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as server:
            try:
                readable, _, _ = select.select([server.stdout], [], [], 5)
                self.assertTrue(readable, "server did not report readiness")
                url = server.stdout.readline().strip()
                with urlopen(url, timeout=3) as reply:
                    self.assertIn(b'name="background"', reply.read())
                with urlopen(url, b"mode=replace&source=scan-3&background=blue+linen", timeout=3) as reply:
                    self.assertEqual(reply.status, 201)
                    self.assertEqual(json.load(reply), expected)
                with self.assertRaises(HTTPError) as caught:
                    urlopen(url, b"mode=replace", timeout=3)
                with caught.exception as reply:
                    self.assertEqual(reply.code, 422)
                    self.assertEqual(json.load(reply), {"error": "replace requires source and background", "queued": []})
            finally:
                server.terminate()
                server.wait(timeout=4)


if __name__ == "__main__":
    unittest.main()
