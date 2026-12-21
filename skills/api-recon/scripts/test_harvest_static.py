"""Focused static acquisition regression tests; no external target traffic."""

import http.server
import json
import ntpath
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

from harvest_static import WINDOWS_RESERVED, local_js_name


SCRIPT = Path(__file__).with_name("harvest_static.py")


class LocalJsNameTests(unittest.TestCase):
    def assertNamed(self, url, expected):
        """Check the readable part of the name, before the "-<hash>.js" suffix."""
        self.assertRegex(local_js_name(url), r"-[0-9a-f]{12}\.js$")
        self.assertEqual(local_js_name(url).rsplit("-", 1)[0], expected)

    def test_name_keeps_the_url_path(self):
        self.assertNamed("https://t.example/app.js", "app")
        self.assertNamed("https://t.example/assets/index-3f2a.js", "assets_index-3f2a")
        self.assertNamed("https://t.example/js/app.js?v=2", "js_app")

    def test_same_url_always_gets_the_same_name(self):
        url = "https://t.example/shop/main.js"
        self.assertEqual(local_js_name(url), local_js_name(url))

    def test_distinct_urls_get_distinct_names(self):
        pairs = [
            ("https://t.example/shop/main.js", "https://t.example/admin/main.js"),
            ("https://t.example/next/main.js", "https://t.example/_next/main.js"),
            ("https://t.example/shop/main.js", "https://t.example/shop_main.js"),
            ("https://t.example/js/main.js", "https://cdn.example/js/main.js"),
            ("https://t.example/main.js?v=1", "https://t.example/main.js?v=2"),
            ("https://t.example/CON.js", "https://t.example/_CON.js"),
            ("https://t.example/Main.js", "https://t.example/main.js"),
        ]
        for a, b in pairs:
            with self.subTest(a=a, b=b):
                # lower(): Windows and macOS filenames are case-insensitive
                self.assertNotEqual(local_js_name(a).lower(), local_js_name(b).lower())

    def test_untrusted_path_stays_a_single_filename(self):
        for path in ("../../evil.js", "..\\..\\evil.js", "C:evil.js", "C:\\evil.js"):
            with self.subTest(path=path):
                name = local_js_name(f"https://t.example/{path}")
                # ntpath splits on "/", "\\" and drive letters
                self.assertEqual(ntpath.basename(name), name)

    def test_long_path_fits_in_a_filename(self):
        self.assertLessEqual(len(local_js_name("https://t.example/" + "a/" * 300 + "m.js")), 255)

    def test_non_js_is_skipped(self):
        self.assertIsNone(local_js_name("https://t.example/style.css"))
        self.assertIsNone(local_js_name("https://t.example/app.js/"))
        self.assertIsNone(local_js_name("https://t.example/"))

    def test_imported_module_urls_get_safe_distinct_names(self):
        urls = ("https://t.example/CON.mjs", "https://t.example/api/module")
        names = [local_js_name(url, allow_module=True) for url in urls]
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertEqual(ntpath.basename(name), name)
            self.assertRegex(name, r"-[0-9a-f]{12}\.js$")

    def test_reserved_names_are_prefixed(self):
        for name in sorted(WINDOWS_RESERVED):
            for stem in (name, name.lower(), f"{name}.chunk", f"{name} "):
                with self.subTest(stem=stem):
                    self.assertNamed(f"https://t.example/{stem}.js", "_" + stem)

    def test_names_that_only_start_like_a_device_are_kept(self):
        for stem in ("console", "nullable", "com10", "auxiliary", "lpt"):
            with self.subTest(stem=stem):
                self.assertNamed(f"https://t.example/{stem}.js", stem)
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
