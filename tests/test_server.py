"""Integration tests for the HTTP server and multipart/JSON APIs."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from app.server import create_server

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_health_roles_samples_and_home(self) -> None:
        with urllib.request.urlopen(f"{self.base_url}/") as resp:
            self.assertEqual(resp.status, 200)
            html = resp.read().decode("utf-8")
            self.assertIn("Resume ATS Analyzer", html)

        with urllib.request.urlopen(f"{self.base_url}/api/health") as resp:
            self.assertEqual(json.loads(resp.read().decode("utf-8"))["status"], "ok")

        with urllib.request.urlopen(f"{self.base_url}/api/roles") as resp:
            roles = json.loads(resp.read().decode("utf-8"))["roles"]
            self.assertGreaterEqual(len(roles), 5)

        with urllib.request.urlopen(f"{self.base_url}/api/samples") as resp:
            samples = json.loads(resp.read().decode("utf-8"))["samples"]
            self.assertEqual(len(samples), 2)

    def test_analyze_multipart_file_upload(self) -> None:
        resume_bytes = (SAMPLES_DIR / "strong_software_engineer.txt").read_bytes()
        boundary = "----ATSTestBoundary12345"
        parts = [
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"target_role\"\r\n\r\nsoftware_engineer\r\n".encode("utf-8"),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"job_description\"\r\n\r\nPython PostgreSQL Docker AWS Kubernetes\r\n".encode("utf-8"),
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"resume\"; filename=\"strong.txt\"\r\n"
                "Content-Type: text/plain\r\n\r\n"
            ).encode("utf-8")
            + resume_bytes
            + b"\r\n",
            f"--{boundary}--\r\n".encode("utf-8"),
        ]
        body = b"".join(parts)
        req = urllib.request.Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertGreaterEqual(data["overall_score"], 80)
            self.assertEqual(data["stats"]["filename"], "strong.txt")
            self.assertIn("improvements", data)

    def test_analyze_json_error_on_empty(self) -> None:
        req = urllib.request.Request(
            f"{self.base_url}/api/analyze",
            data=json.dumps({"resume_text": ""}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req)
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
