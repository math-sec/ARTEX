"""Focused static acquisition regression tests; no external target traffic."""

import http.server
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest


SCRIPT = Path(__file__).with_name("harvest_static.py")


class StaticHarvestTest(unittest.TestCase):
    def test_imports_sourcemaps_and_preloads_keep_existing_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text(
                '<script src="/main.js"></script><link rel="modulepreload" href="/lazy.js">'
            )
            (root / "main.js").write_text(
                'import("/imported.js"); fetch("/api/seen"); //# sourceMappingURL=main.js.map'
            )
            (root / "lazy.js").write_text('fetch("/api/preloaded")')
            (root / "imported.js").write_text('const ROOT="/api"; fetch(ROOT+"/imported")')
            (root / "main.js.map").write_text(json.dumps({
                "version": 3, "sources": ["src.js"],
                "sourcesContent": ['fetch("/api/from-map")'],
            }))

            class Handler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=str(root), **kwargs)
                def log_message(self, *_args):
                    pass

            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                out = root / "out"
                result = subprocess.run(
                    ["python3", str(SCRIPT), f"http://127.0.0.1:{server.server_port}/", str(out)],
                    capture_output=True, text=True, timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue({
                    "/api/seen", "/api/preloaded", "/api/imported", "/api/from-map",
                }.issubset(set((out / "api_static.txt").read_text().splitlines())))
                self.assertEqual(len(list((out / "js").glob("*.js"))), 3)
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
