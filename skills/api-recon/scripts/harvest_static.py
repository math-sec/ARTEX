#!/usr/bin/env python3
"""
harvest_static.py <BASE_URL> <OUTDIR>

Reference template — not a turnkey product. Adjust for the target site before running; common changes:
  - extract_endpoints regex (endpoint dialect)
  - webpack/Vite manifest parsing logic
  - micro-frontend publicPath, retry strategy

Static SPA bundle harvester. Framework-agnostic; tuned for webpack + Vite.
  1. Fetch entry HTML, collect script/module references.
  2. Parse the runtime chunk manifest(s) and download EVERY chunk (not just the
     ones in HTML), looping until no new chunk ids appear. Handles multiple
     micro-frontend runtimes, each with its own publicPath.
  3. Extract API endpoints and route paths from all downloaded JS.

Stdlib only. TLS verification is disabled (recon against self-signed/internal hosts).
"""
import sys, os, re, ssl, json, base64, hashlib, time, threading, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
UA = "Mozilla/5.0 (spa-api-recon)"
_fetch_lock = threading.Lock()
_last_fetch = 0.0
_rate = 2.0
_allowed_origin = ""
_response_headers = {}
_final_urls = {}
MAX_BODY = 8 * 1024 * 1024
MAX_HTML_PAGES = 16
MAX_EXPANSION_ROUNDS = 32

class ScopedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if origin_of(newurl) != _allowed_origin:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url, binary=False):
    global _last_fetch
    if origin_of(url) != _allowed_origin:
        return "", 0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with _fetch_lock:
            delay = max(0, 1 / _rate - (time.monotonic() - _last_fetch))
            if delay: time.sleep(delay)
            _last_fetch = time.monotonic()
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX), ScopedRedirect())
        with opener.open(req, timeout=25) as r:
            if origin_of(r.url) != _allowed_origin: return "", 0
            _response_headers[url] = dict(r.headers.items())
            _response_headers[r.url] = _response_headers[url]
            _final_urls[url] = r.url
            data = r.read(MAX_BODY + 1)
            if len(data) > MAX_BODY: return "", 0
            return (data if binary else data.decode("utf-8", "ignore")), r.status
    except Exception as e:
        code = getattr(e, "code", 0)
        return "", code

# Legacy Windows device names (CON, NUL, COM1...). On Windows 10 and Windows Server
# they are reserved with or without an extension: open("NUL.js", "wb") opens the
# null device instead of creating a file. Windows 11 relaxed this for names with
# an extension, but the script can run on either.
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL",
                    *(f"COM{i}" for i in range(1, 10)),
                    *(f"LPT{i}" for i in range(1, 10))}

def local_js_name(url, allow_module=False):
    """Safe local name for a JS chunk, or None for non-JS paths unless allow_module.

    All chunks share one folder, so the name keeps the URL path
    (/shop/main.js -> shop_main-<hash>.js) and ends with a short hash of the full
    URL: the same filename on another path, host or query gets its own file.

    The name comes from the target's HTML/JS, so it is untrusted: path separators
    and other unsafe characters become "_", long paths are cut, and a reserved
    Windows device name gets a "_" prefix so it lands in a normal file.
    """
    path = urllib.parse.urlparse(url).path
    if not path.endswith(".js") and not allow_module:
        return None
    name = path.strip("/")
    if name.endswith(".js"):
        name = name.removesuffix(".js")
    elif name.endswith(".mjs"):
        name = name.removesuffix(".mjs")
    elif not name:
        name = "module"
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name)[-150:]
    stem = name.split(".", 1)[0].rstrip(" ")
    if stem.upper() in WINDOWS_RESERVED:
        name = "_" + name
    url_hash = hashlib.sha256(url.encode("utf-8", "replace")).hexdigest()[:12]
    return f"{name}-{url_hash}.js"

def origin_of(u):
    p = urllib.parse.urlparse(u)
    return f"{p.scheme.lower()}://{p.netloc.lower()}"

class HTMLScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()
        self.imports = {}
        self.base_href = None
        self.pages = set()
        self.manifests = set()
        self._importmap = False
        self._map_text = []
        self._inline_script = False
        self._inline_text = []
        self.inline = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base" and attrs.get("href") and self.base_href is None:
            self.base_href = attrs["href"]
        if tag == "a" and attrs.get("href"):
            self.pages.add(attrs["href"])
        if tag == "script":
            if attrs.get("src"): self.urls.add(attrs["src"])
            self._importmap = attrs.get("type") == "importmap"
            self._map_text = []
            self._inline_script = not attrs.get("src") and attrs.get("type", "") in ("", "module", "text/javascript", "application/javascript")
            self._inline_text = []
        if tag == "link" and attrs.get("href"):
            rel = attrs.get("rel", "").lower().split()
            if "modulepreload" in rel or ("preload" in rel and attrs.get("as") == "script"):
                self.urls.add(attrs["href"])
            if "manifest" in rel or "asset-manifest" in attrs["href"] or "precache-manifest" in attrs["href"]:
                self.manifests.add(attrs["href"])
    def handle_data(self, data):
        if self._importmap: self._map_text.append(data)
        elif self._inline_script: self._inline_text.append(data)
    def handle_endtag(self, tag):
        if tag == "script" and self._importmap:
            try:
                raw = json.loads("".join(self._map_text)).get("imports", {})
                self.imports.update({k: v for k, v in raw.items() if isinstance(v, str)})
            except (ValueError, AttributeError): pass
            self._importmap = False
        if tag == "script":
            if self._inline_script: self.inline.append(''.join(self._inline_text))
            self._inline_script = False

IMPORT_RE = re.compile(r'''(?:\bimport\s*(?:\(\s*|[^;"'`]*?\bfrom\s*|(?=["'`]))|\bexport\s+[^;]*?\bfrom\s*|\brequire\s*\(\s*|\bimportScripts\s*\(\s*|\bnew\s+(?:Shared)?Worker\s*\(\s*)["'`]([^"'`]+)["'`]''')
LEGACY_IMPORT_RE = re.compile(r'''(?:\bimport\s*(?:\(|[^;]*?\bfrom\s*)|\bexport\s+[^;]*?\bfrom\s*)["'`]([^"'`]+)["'`]''')
MAP_RE = re.compile(r'''(?:\/\/[#@]|\/\*[#@])\s*sourceMappingURL=([^\s*]+)''')

def js_code_mask(text):
    """Mark token starts in code, avoiding imports quoted in comments or strings."""
    mask = bytearray(b'\x01' * len(text))
    i = 0
    while i < len(text):
        if text.startswith('//', i):
            end = text.find('\n', i)
            if end < 0: end = len(text)
        elif text.startswith('/*', i):
            close = text.find('*/', i + 2)
            end = len(text) if close < 0 else close + 2
        elif text[i] in ('"', "'", '`'):
            quote = text[i]; end = i + 1
            while end < len(text):
                if text[end] == '\\': end += 2; continue
                if text[end] == quote:
                    end += 1; break
                end += 1
        else:
            i += 1; continue
        mask[i:end] = b'\x00' * (end - i)
        i = end
    return mask

def imported_js(base, text, importmap, legacy_base=None, legacy_importmap=None):
    out = set()
    code = js_code_mask(text)
    specs = [match.group(1) for match in IMPORT_RE.finditer(text) if code[match.start()]]
    for call in re.finditer(r'\bimportScripts\s*\(([^)]{0,2000})\)', text):
        if code[call.start()]:
            specs.extend(re.findall(r'''["']([^"']+)["']''', call.group(1)))
    for spec in specs:
        if spec in importmap:
            spec = importmap[spec]
        else:
            prefix = next((k for k in sorted(importmap, key=len, reverse=True)
                           if k.endswith('/') and spec.startswith(k)), None)
            if prefix:
                spec = importmap[prefix] + spec[len(prefix):]
        if spec.startswith(("/", "./", "../", "http://", "https://")):
            u = urllib.parse.urljoin(base, spec)
            if origin_of(u) == _allowed_origin: out.add(u)
    # Preserve every reference accepted by the earlier parser, including its
    # handling of comments and extensionless paths.
    for spec in LEGACY_IMPORT_RE.findall(text):
        spec = (legacy_importmap if legacy_importmap is not None else importmap).get(spec, spec)
        if spec.startswith(("/", "./", "../", "http://", "https://")):
            u = urllib.parse.urljoin(legacy_base or base, spec)
            if origin_of(u) == _allowed_origin: out.add(u)
    return out

def is_js_reference(url):
    path = urllib.parse.urlsplit(url).path.lower()
    return path.endswith(('.js', '.mjs', '.cjs')) or not os.path.splitext(path)[1]

def manifest_js_urls(base, body):
    """Read JS names from an explicitly linked manifest; never guess manifest URLs."""
    try:
        doc = json.loads(body)
    except ValueError:
        # Precache manifests are JavaScript; only collect quoted JS assets.
        values = re.findall(r'''["']([^"']+\.(?:m?js|cjs)(?:\?[^"']*)?)["']''', body)
    else:
        def strings(node):
            if isinstance(node, str): yield node
            elif isinstance(node, list):
                for item in node: yield from strings(item)
            elif isinstance(node, dict):
                for item in node.values(): yield from strings(item)
        values = strings(doc)
    out = set()
    next_build_manifest = bool(re.search(r'/_next/static/[^/]+/_buildManifest\.js$',
                                         urllib.parse.urlsplit(base).path))
    for value in values:
        if not isinstance(value, str) or not re.search(r'\.(?:m?js|cjs)(?:\?|$)', value, re.I):
            continue
        if next_build_manifest and value.startswith('static/'):
            url = urllib.parse.urljoin(origin_of(base) + '/_next/', value)
        else:
            url = urllib.parse.urljoin(base, value)
        if origin_of(url) == _allowed_origin: out.add(url)
    return out

def source_map_text(base, text):
    matches = MAP_RE.findall(text)
    headers = {k.lower(): v for k, v in _response_headers.get(base, {}).items()}
    ref = (headers.get('sourcemap') or headers.get('x-sourcemap') or
           (matches[-1] if matches else ''))
    if not ref and os.environ.get('ARTEX_RECON_PROBE_SIBLING_MAPS') == '1':
        parsed = urllib.parse.urlsplit(base)
        ref = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path + '.map', '', ''))
    if not ref: return []
    ref = ref.strip('"\'')
    try:
        if ref.startswith("data:application/json"):
            head, payload = ref.split(",", 1)
            raw = base64.b64decode(payload) if ";base64" in head else urllib.parse.unquote_to_bytes(payload)
            map_url = base
        else:
            u = urllib.parse.urljoin(base, ref)
            if origin_of(u) != _allowed_origin: return []
            raw, status = fetch(u, binary=True)
            if status != 200: return []
            map_url = _final_urls.get(u, u)
        if len(raw) > MAX_BODY: return []
        doc = json.loads(raw)
    except (ValueError, TypeError, base64.binascii.Error):
        return []
    def contents(node):
        if not isinstance(node, dict): return
        if node.get("version") == 3:
            bodies = node.get("sourcesContent", []) or []
            sources = node.get("sources", []) or []
            for index in range(max(len(sources), len(bodies))):
                source = sources[index] if index < len(sources) else None
                body = bodies[index] if index < len(bodies) else None
                if isinstance(body, str) and len(body) <= MAX_BODY:
                    yield body
                elif isinstance(source, str) and is_js_reference(source):
                    source_root = node.get("sourceRoot") or ""
                    source_url = urllib.parse.urljoin(map_url, source_root + source)
                    if origin_of(source_url) == _allowed_origin:
                        fetched, status = fetch(source_url)
                        if status == 200: yield fetched
        for section in node.get("sections", []) or []:
            if isinstance(section, dict): yield from contents(section.get("map"))
    return list(contents(doc))

# ---- chunk manifest parsing -------------------------------------------------
def matched_block(s, end_brace_idx):
    """Walk back from a '}' index to its matching '{' and return the object body."""
    depth = 0; j = end_brace_idx
    while j >= 0:
        if s[j] == '}': depth += 1
        elif s[j] == '{':
            depth -= 1
            if depth == 0: return s[j:end_brace_idx+1]
        j -= 1
    return ""

def parse_chunk_maps(js_text):
    """Return list of (publicPath_hint, {id: hash}) for every `}[x]+".js"` map
    (webpack __webpack_require__.u) found in the text."""
    maps = []
    # publicPath hints in this file: .p="..."  or publicPath="..."
    pubs = re.findall(r'(?:\.p|publicPath)\s*=\s*"([^"]*)"', js_text)
    for m in re.finditer(r'\}\[[A-Za-z_$]\]\s*\+\s*"\.js"', js_text):
        body = matched_block(js_text, m.start())
        pairs = re.findall(r'(\d+):"([0-9a-fA-F]{6,16})"', body)
        if pairs:
            maps.append((pubs, dict(pairs)))
    # Vite style: __vite__mapDeps map of "assets/xx.js"
    for fn in re.findall(r'"(assets/[^"]+\.js)"', js_text):
        maps.append((["/"], {"__vite__": fn}))
    return maps

def chunk_urls(base, js_text):
    """Yield absolute chunk URLs reconstructable from this file's manifest(s)."""
    origin = origin_of(base)
    out = set()
    for pubs, idmap in parse_chunk_maps(js_text):
        paths = pubs or ["/assets/", "/"]
        for cid, h in idmap.items():
            if cid == "__vite__":
                fn = h  # already "assets/xx.js"
                parent_path = urllib.parse.urlsplit(base).path
                relative = "../" + fn if "/assets/" in parent_path and fn.startswith("assets/") else fn
                out.add(urllib.parse.urljoin(base, relative))
                out.add(urllib.parse.urljoin(origin + "/", fn))
                continue
            for pp in paths:
                if pp.startswith("http"): bareorigin = ""; prefix = pp
                else: bareorigin = origin; prefix = pp if pp.startswith("/") else "/"+pp
                if not prefix.endswith("/"): prefix += "/"
                out.add(f"{bareorigin}{prefix}{cid}.{h}.js")
    # Common webpack form: u=id=>"js/"+({1:"name"}[id]||id)+"."+{1:"hash"}[id]+".js".
    # The name map and prefix are part of the chunk filename, not its publicPath.
    for block in re.findall(r'\.u\s*=\s*[^;]{0,4000}', js_text):
        hash_maps = list(re.finditer(r'\{((?:\s*\d+\s*:\s*["\'][0-9a-fA-F]{6,32}["\']\s*,?)+)\}', block))
        if not hash_maps: continue
        hashes = dict(re.findall(r'(\d+)\s*:\s*["\']([0-9a-fA-F]{6,32})["\']', hash_maps[-1].group(1)))
        before = block[:hash_maps[-1].start()]
        name_maps = list(re.finditer(r'\{((?:\s*\d+\s*:\s*["\'][^"\']+["\']\s*,?)+)\}', before))
        names = dict(re.findall(r'(\d+)\s*:\s*["\']([^"\']+)["\']', name_maps[-1].group(1))) if name_maps else {}
        prefix_match = re.search(r'["\']([^"\']*/)["\']\s*\+', before)
        filename_prefix = prefix_match.group(1) if prefix_match else ''
        pub_match = re.search(r'(?:\.p|publicPath)\s*=\s*["\']([^"\']*)["\']', js_text)
        public_path = pub_match.group(1) if pub_match else '/assets/'
        for cid, digest in hashes.items():
            filename = f"{filename_prefix}{names.get(cid, cid)}.{digest}.js"
            url = urllib.parse.urljoin(urllib.parse.urljoin(origin + '/', public_path), filename)
            if origin_of(url) == _allowed_origin: out.add(url)
    return out

# ---- endpoint / route extraction -------------------------------------------
API_HINT = re.compile(r'/(?:api|rest|service|services|gateway|graphql|v\d|web|admin|backend|open)\b', re.I)
ASSET_EXT = re.compile(r'\.(js|css|png|jpe?g|svg|gif|woff2?|ttf|ico|map|mp4|webp)(\?|$)', re.I)

def extract_endpoints(js_text):
    paths = set()
    # quoted ('/...'), double-quoted, and backtick template paths
    for m in re.findall(r'''["'`](/[A-Za-z0-9_\-./{}$:]+)["'`]''', js_text):
        paths.add(m)
    # concatenation heads:  "/api/x/" + var
    for m in re.findall(r'''["'](/[A-Za-z0-9_\-./]+/)["']\s*\+''', js_text):
        paths.add(m)
    # Simple call-site reconstruction: const prefix="/api"; fetch(prefix+"/users").
    constants = dict(re.findall(r'''\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*["'`]([^"'`]{1,300})["'`]''', js_text))
    call = re.compile(r'''\b(?:fetch|axios\.(?:get|post|put|patch|delete)|request)\s*\(\s*((?:[A-Za-z_$][\w$]*|["'`][^"'`]{1,300}["'`])(?:\s*\+\s*(?:[A-Za-z_$][\w$]*|["'`][^"'`]{1,300}["'`]))*)''')
    for m in call.finditer(js_text):
        parts = re.findall(r'''["'`]([^"'`]{0,300})["'`]|\b([A-Za-z_$][\w$]*)\b''', m.group(1))
        value = ''.join(lit if lit else constants.get(var, '{param}') for lit, var in parts)
        value = re.sub(r'\$\{[^{}]+\}', '{param}', value)
        if value.startswith('/'): paths.add(value)
    api, other = set(), set()
    for p in paths:
        if ASSET_EXT.search(p): continue
        if p.count('/') < 2 and not API_HINT.search(p): continue
        (api if API_HINT.search(p) else other).add(p)
    return api, other

def extract_routes(js_text):
    r = set()
    for key in ('path', 'to', 'redirect', 'href'):
        for m in re.findall(key + r'''\s*:\s*["'](/[A-Za-z0-9_\-/:]*)["']''', js_text):
            if not ASSET_EXT.search(m) and not API_HINT.search(m):
                r.add(m)
    return r

# ---- main -------------------------------------------------------------------
def main():
    global _allowed_origin, _rate
    if len(sys.argv) < 3:
        print("usage: harvest_static.py <BASE_URL> <OUTDIR>"); sys.exit(1)
    base, outdir = sys.argv[1], sys.argv[2]
    if not base.startswith("http"): base = "https://" + base
    _allowed_origin = origin_of(base)
    _rate = float(os.environ.get('ARTEX_RECON_RATE', '2'))
    if _rate <= 0: raise ValueError('ARTEX_RECON_RATE must be positive')
    jsdir = os.path.join(outdir, "js"); os.makedirs(jsdir, exist_ok=True)

    print(f"[*] entry: {base}")
    html, status = fetch(base)
    with open(os.path.join(outdir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(html)
    origin = origin_of(base)

    # Resolve references against the response URL and the document's <base>.
    seed, manifest_refs, page_refs, importmap, inline_manifest = set(), set(), set(), {}, set()
    def collect_page(request_url, body):
        page = HTMLScripts(); page.feed(body)
        document_url = _final_urls.get(request_url, request_url)
        resolution_base = urllib.parse.urljoin(document_url, page.base_href or '')
        for ref in page.urls:
            url = urllib.parse.urljoin(resolution_base, ref)
            if origin_of(url) == _allowed_origin:
                seed.add(url)
                # Next publishes its route-to-chunk table beside observed build chunks.
                next_match = re.search(r'(/_next/static/[^/]+)/', urllib.parse.urlsplit(url).path)
                if next_match:
                    manifest_refs.add(urllib.parse.urljoin(url, next_match.group(1) + '/_buildManifest.js'))
        for ref in page.manifests:
            url = urllib.parse.urljoin(resolution_base, ref)
            if origin_of(url) == _allowed_origin: manifest_refs.add(url)
        for ref in page.pages:
            url = urllib.parse.urljoin(resolution_base, ref)
            if origin_of(url) == _allowed_origin and urllib.parse.urlsplit(url).path.lower().endswith(('.html', '.htm')):
                page_refs.add(url)
        for key, value in page.imports.items():
            importmap.setdefault(key, urllib.parse.urljoin(resolution_base, value))
        for script in page.inline:
            seed.update(imported_js(resolution_base, script, page.imports))
            inline_manifest.update(url for url in chunk_urls(resolution_base, script)
                                   if origin_of(url) == _allowed_origin)
            seed.update(inline_manifest)
        link_header = next((v for k, v in _response_headers.get(request_url, {}).items() if k.lower() == 'link'), '')
        for ref in re.findall(r'<([^>]+)>\s*;\s*rel\s*=\s*"?(?:modulepreload|preload)', link_header, re.I):
            url = urllib.parse.urljoin(resolution_base, ref)
            if origin_of(url) == _allowed_origin and is_js_reference(url): seed.add(url)

    legacy_page = HTMLScripts(); legacy_page.feed(html)
    collect_page(base, html)
    for ref in legacy_page.urls:
        seed.add(ref if ref.startswith('http') else urllib.parse.urljoin(base, ref))
    legacy_link = next((v for k, v in _response_headers.get(base, {}).items() if k.lower() == 'link'), '')
    for ref in re.findall(r'<([^>]+)>\s*;\s*rel\s*=\s*"?(?:modulepreload|preload)', legacy_link, re.I):
        seed.add(ref if ref.startswith('http') else urllib.parse.urljoin(base, ref))
    visited_pages = {_final_urls.get(base, base)}
    while page_refs and len(visited_pages) < MAX_HTML_PAGES:
        url = min(page_refs); page_refs.remove(url)
        if url in visited_pages: continue
        visited_pages.add(url)
        body, st = fetch(url)
        if st == 200: collect_page(url, body)
    for url in sorted(manifest_refs):
        body, st = fetch(url)
        if st == 200:
            seed |= manifest_js_urls(_final_urls.get(url, url), body)
    print(f"[*] {len(seed)} scripts referenced in HTML")

    have = {}  # url -> local path
    def dl(url):
        if origin_of(url) != _allowed_origin: return None
        lp = os.path.join(jsdir, local_js_name(url, allow_module=True))
        if url in have: return have[url]
        data, st = fetch(url, binary=True)
        if st == 200 and data and not data[:15].lstrip().startswith(b"<"):
            open(lp, "wb").write(data); have[url] = lp; return lp
        return None

    # Expand every downloaded batch, including chunks recovered on the retry.
    attempted, processed, pending = set(), set(), set(seed)
    map_texts, all_manifest = [], set(inline_manifest)
    rounds = 0
    def expand():
        nonlocal rounds
        while pending and rounds < MAX_EXPANSION_ROUNDS:
            rounds += 1
            batch = sorted(pending - attempted)
            pending.clear()
            if not batch: break
            attempted.update(batch)
            with ThreadPoolExecutor(max_workers=2) as ex:
                list(ex.map(dl, batch))
            new_urls = set()
            for url, lp in list(have.items()):
                if url in processed: continue
                processed.add(url)
                try: txt = open(lp, encoding="utf-8", errors="ignore").read()
                except OSError: continue
                parent = _final_urls.get(url, url)
                chunks = chunk_urls(base, txt) | chunk_urls(parent, txt)
                all_manifest.update(chunks)
                new_urls.update(chunks)
                if re.search(r'(?:asset|precache|build)[-_]?manifest',
                             urllib.parse.urlsplit(parent).path, re.I):
                    new_urls.update(manifest_js_urls(parent, txt))
                new_urls.update(imported_js(parent, txt, importmap, url, legacy_page.imports))
                map_texts.extend(source_map_text(url, txt))
                if parent != url: map_texts.extend(source_map_text(parent, txt))
            pending.update(new_urls - attempted)
            if pending: print(f"[*] {len(pending)} new JS references")
    expand()
    missing = sorted(all_manifest - have.keys())
    if missing:
        with ThreadPoolExecutor(max_workers=2) as ex:
            list(ex.map(dl, missing))
        pending.update(set(have) - processed)
        # Newly recovered chunks may themselves contain further references.
        attempted.difference_update(pending)
        expand()
    if all_manifest:
        print(f"[*] manifest chunks: {len(all_manifest)} | downloaded {len(have)} | "
              f"unreachable {len(all_manifest - have.keys())}")
    if pending:
        print(f"[!] JS expansion stopped after {MAX_EXPANSION_ROUNDS} rounds")

    print(f"[+] total JS downloaded: {len(have)}")

    # extract from everything
    api, other, routes = set(), set(), set()
    for lp in have.values():
        try: txt = open(lp, encoding="utf-8", errors="ignore").read()
        except: continue
        a, o = extract_endpoints(txt); api |= a; other |= o
        routes |= extract_routes(txt)
    for txt in map_texts:
        a, o = extract_endpoints(txt); api |= a; other |= o
        routes |= extract_routes(txt)

    def dump(name, items):
        path = os.path.join(outdir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(sorted(items)))
        return path
    dump("api_static.txt", api)
    dump("paths_other.txt", other)
    dump("routes.txt", routes)
    dump("chunkmap.txt", sorted(os.path.basename(u) for u in all_manifest))

    print(f"[+] api endpoints: {len(api)}  (api_static.txt)")
    print(f"[+] other paths:   {len(other)} (paths_other.txt)")
    print(f"[+] route paths:   {len(routes)} (routes.txt)")
    print(f"[+] outdir: {outdir}")
    print("\n[next] reverse the 3 gate facts (see reference.md), fill config.json, "
          "then: node runtime_harvest.js config.json")

if __name__ == "__main__":
    main()
