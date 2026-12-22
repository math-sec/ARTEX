"""Focused static acquisition regression tests; no external target traffic."""

import http.server
import json
import os
import ntpath
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

from harvest_static import WINDOWS_RESERVED, imported_js, local_js_name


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
    def test_retry_recovered_chunk_is_expanded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'index.html').write_text('<script src="/main.js"></script>')
            (root / 'main.js').write_text('n.p="/";n.u=e=>e+"."+{1:"abcdef"}[e]+".js";')
            (root / '1.abcdef.js').write_text('import "./later.js"; fetch("/api/retried")')
            (root / 'later.js').write_text('fetch("/api/later")')
            class Handler(http.server.SimpleHTTPRequestHandler):
                failed_once = False
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=str(root), **kwargs)
                def do_GET(self):
                    if self.path == '/1.abcdef.js' and not Handler.failed_once:
                        Handler.failed_once = True
                        self.send_error(404)
                    else:
                        super().do_GET()
                def log_message(self, *_args):
                    pass
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                out = root / 'out'
                result = subprocess.run(
                    ['python3', str(SCRIPT), f'http://127.0.0.1:{server.server_port}/', str(out)],
                    capture_output=True, text=True, timeout=20,
                    env={**os.environ, 'ARTEX_RECON_RATE': '1000', 'PYTHONDONTWRITEBYTECODE': '1'},
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue({'/api/retried', '/api/later'}.issubset(
                    set((out / 'api_static.txt').read_text().splitlines())))
                self.assertEqual(len(list((out / 'js').glob('*.js'))), 3)
            finally:
                server.shutdown()
                server.server_close()

    def test_import_references_ignore_comments_and_quoted_examples(self):
        import harvest_static
        previous = harvest_static._allowed_origin
        harvest_static._allowed_origin = 'https://t.example'
        try:
            found = imported_js('https://t.example/main.js', '''
                // require("./comment.js");
                /* require("./block.js") */
                const example = 'require("./example.js")';
                import "./real.js";
                import "https://outside.example/other.js";
            ''', {})
            self.assertEqual(found, {'https://t.example/real.js'})
        finally:
            harvest_static._allowed_origin = previous

    def test_acquires_js_from_redirect_base_imports_manifests_maps_and_deep_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.request_log = []
            root = Path(tmp)
            app = root / 'app'
            app.mkdir()
            (app / 'index.html').write_text('''<base href="/app/">
                <script type="importmap">{"imports":{"pkg/":"/pkg/"}}</script>
                <script>import("/inline.js")</script>
                <script src="/control.js"></script><script src="main.js"></script><script src="assets/vite.js"></script>
                <script src="/_next/static/BUILD/main.js"></script>
                <script src="/precache-manifest.js"></script>
                <link rel="manifest" href="/asset-manifest.json">
                <a href="/docs.html">docs</a>''')
            (root / 'docs.html').write_text('<script src="/docs.js"></script>')
            (root / 'control.js').write_text('fetch("/api/control")')
            (root / 'inline.js').write_text('fetch("/api/inline")')
            (root / 'docs.js').write_text('fetch("/api/docs")')
            (root / 'asset-manifest.json').write_text(json.dumps({'files': {'main': '/manifest.js'}}))
            (root / 'manifest.js').write_text('fetch("/api/manifest")')
            (root / 'precache-manifest.js').write_text(
                'self.__precacheManifest=[{"url":"/precache.js"}];'
            )
            (root / 'precache.js').write_text('fetch("/api/precache")')
            (app / 'main.js').write_text('''import "./side.js";
                require("./common.js"); importScripts("./worker.js", "./worker2.js"); import "pkg/deep.js";
                import "./depth0.js";
                n.p="/app/"; n.u=e=>"js/"+({1:"page"}[e]||e)+"."+{1:"abcdef"}[e]+".js";
                //# sourceMappingURL=main.js.map''')
            (app / 'main.js.map').write_text(json.dumps({
                'version': 3, 'sources': ['./original.js'], 'sourcesContent': [None],
            }))
            (app / 'original.js').write_text('fetch("/api/map-source")')
            for name in ('side', 'common', 'worker', 'worker2'):
                (app / f'{name}.js').write_text(f'fetch("/api/{name}")')
            next_root = root / '_next/static/BUILD'
            next_root.mkdir(parents=True)
            (next_root / 'main.js').write_text('fetch("/api/next-main")')
            (next_root / '_buildManifest.js').write_text(
                'self.__BUILD_MANIFEST={"/admin":["static/chunks/admin.js"]};'
            )
            next_chunks = root / '_next/static/chunks'
            next_chunks.mkdir(parents=True)
            (next_chunks / 'admin.js').write_text('fetch("/api/next-admin")')
            (app / 'js').mkdir()
            (app / 'js/page.abcdef.js').write_text('fetch("/api/webpack")')
            (app / 'assets').mkdir()
            (app / 'assets/vite.js').write_text('const x=["assets/lazy.js"];')
            (app / 'assets/lazy.js').write_text('fetch("/api/vite")')
            (root / 'pkg').mkdir()
            (root / 'pkg/deep.js').write_text('fetch("/api/importmap")')
            for index in range(8):
                next_import = f'import "./depth{index + 1}.js";' if index < 7 else ''
                (app / f'depth{index}.js').write_text(next_import + f'fetch("/api/depth{index}")')

            class Handler(http.server.SimpleHTTPRequestHandler):
                def __init__(self, *args, **kwargs):
                    super().__init__(*args, directory=str(root), **kwargs)
                def do_GET(self):
                    self_request_log.append(self.path)
                    if self.path == '/start':
                        self.send_response(302)
                        self.send_header('Location', '/app/index.html')
                        self.end_headers()
                    else:
                        super().do_GET()
                def log_message(self, *_args):
                    pass

            self_request_log = self.request_log
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                out = root / 'out'
                result = subprocess.run(
                    ['python3', str(SCRIPT), f'http://127.0.0.1:{server.server_port}/start', str(out)],
                    capture_output=True, text=True, timeout=30,
                    env={**os.environ, 'ARTEX_RECON_RATE': '1000', 'PYTHONDONTWRITEBYTECODE': '1'},
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual({p.name for p in out.iterdir()}, {
                    'index.html', 'js', 'api_static.txt', 'paths_other.txt',
                    'routes.txt', 'chunkmap.txt',
                })
                endpoints = set((out / 'api_static.txt').read_text().splitlines())
                for expected in ('/api/control', '/api/docs', '/api/manifest', '/api/side', '/api/common',
                                 '/api/worker', '/api/worker2', '/api/importmap', '/api/webpack', '/api/vite',
                                 '/api/next-main', '/api/next-admin', '/api/inline', '/api/precache',
                                 '/api/map-source', '/api/depth7'):
                    self.assertIn(expected, endpoints)
                self.assertGreaterEqual(len(list((out / 'js').glob('*.js'))), 25)
                self.assertLessEqual(len(self.request_log), 40)
            finally:
                server.shutdown()
                server.server_close()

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
