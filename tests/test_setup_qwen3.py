import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SETUP_SCRIPT = ROOT / "scripts" / "setup_qwen3.sh"


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"models":[]}')

    def log_message(self, format_string, *args):
        return


class SetupQwen3ScriptTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.temp_path = Path(self.temp_dir.name)
        self.args_file = self.temp_path / "ollama-args"
        self.fake_ollama = self.temp_path / "ollama"
        self.fake_ollama.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$@" > "$OLLAMA_ARGS_FILE"\n',
            encoding="utf-8",
        )
        self.fake_ollama.chmod(0o755)

    def run_setup(self, ollama_url):
        environment = os.environ.copy()
        environment.update({
            "OLLAMA_BIN": str(self.fake_ollama),
            "OLLAMA_HOST": ollama_url,
            "OLLAMA_ARGS_FILE": str(self.args_file),
        })
        return subprocess.run(
            ["sh", str(SETUP_SCRIPT)],
            capture_output=True,
            text=True,
            env=environment,
            timeout=10,
        )

    def test_checks_local_service_then_pulls_qwen3(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        result = self.run_setup(f"http://127.0.0.1:{server.server_port}")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.args_file.read_text(encoding="utf-8").splitlines(), [
            "pull",
            "qwen3:4b",
        ])

    def test_stops_before_pull_when_ollama_is_unavailable(self):
        result = self.run_setup("http://127.0.0.1:1")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Start Ollama", result.stderr)
        self.assertFalse(self.args_file.exists())


if __name__ == "__main__":
    unittest.main()
