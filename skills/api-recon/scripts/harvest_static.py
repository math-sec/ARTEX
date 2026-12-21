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
MAX_BODY = 8 * 1024 * 1024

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
        self._importmap = False
        self._map_text = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            if attrs.get("src"): self.urls.add(attrs["src"])
            self._importmap = attrs.get("type") == "importmap"
            self._map_text = []
        if tag == "link" and attrs.get("href"):
            rel = attrs.get("rel", "").lower().split()
            if "modulepreload" in rel or ("preload" in rel and attrs.get("as") == "script"):
                self.urls.add(attrs["href"])
    def handle_data(self, data):
        if self._importmap: self._map_text.append(data)
    def handle_endtag(self, tag):
        if tag == "script" and self._importmap:
            try:
                raw = json.loads("".join(self._map_text)).get("imports", {})
                self.imports.update({k: v for k, v in raw.items() if isinstance(v, str)})
            except (ValueError, AttributeError): pass
            self._importmap = False

IMPORT_RE = re.compile(r'''(?:\bimport\s*(?:\(|[^;]*?\bfrom\s*)|\bexport\s+[^;]*?\bfrom\s*)["'`]([^"'`]+)["'`]''')
MAP_RE = re.compile(r'''(?:\/\/[#@]|\/\*[#@])\s*sourceMappingURL=([^\s*]+)''')

def imported_js(base, text, importmap):
    out = set()
    for spec in IMPORT_RE.findall(text):
        spec = importmap.get(spec, spec)
        if spec.startswith(("/", "./", "../", "http://", "https://")):
            u = urllib.parse.urljoin(base, spec)
            if origin_of(u) == _allowed_origin: out.add(u)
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
        else:
            u = urllib.parse.urljoin(base, ref)
            if origin_of(u) != _allowed_origin: return []
            raw, status = fetch(u, binary=True)
            if status != 200: return []
        if len(raw) > MAX_BODY: return []
        doc = json.loads(raw)
    except (ValueError, TypeError, base64.binascii.Error):
        return []
    def contents(node):
        if not isinstance(node, dict): return
        if node.get("version") == 3:
            for body in node.get("sourcesContent", []) or []:
                if isinstance(body, str) and len(body) <= MAX_BODY: yield body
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
                for pp in paths:
                    out.add(urllib.parse.urljoin(origin + "/", fn))
                continue
            for pp in paths:
                if pp.startswith("http"): bareorigin = ""; prefix = pp
                else: bareorigin = origin; prefix = pp if pp.startswith("/") else "/"+pp
                if not prefix.endswith("/"): prefix += "/"
                out.add(f"{bareorigin}{prefix}{cid}.{h}.js")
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

    # initial scripts from HTML
    page = HTMLScripts(); page.feed(html)
    srcs = page.urls
    link_header = next((v for k, v in _response_headers.get(base, {}).items() if k.lower() == 'link'), '')
    for ref in re.findall(r'<([^>]+)>\s*;\s*rel\s*=\s*"?(?:modulepreload|preload)', link_header, re.I):
        srcs.add(ref)
    seed = set()
    for s in srcs:
        seed.add(s if s.startswith("http") else urllib.parse.urljoin(base, s))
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

    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(dl, seed))

    # iteratively expand via chunk manifests (chunks reference more chunks)
    seen_urls = set(have.keys()); frontier = list(have.values())
    map_texts = []
    rounds = 0
    while frontier and rounds < 6:
        rounds += 1
        new_urls = set()
        for lp in frontier:
            try: txt = open(lp, encoding="utf-8", errors="ignore").read()
            except: continue
            for cu in chunk_urls(base, txt):
                if cu not in seen_urls: new_urls.add(cu)
            parent = next((u for u, p in have.items() if p == lp), base)
            for imported in imported_js(parent, txt, page.imports):
                if imported not in seen_urls: new_urls.add(imported)
            map_texts.extend(source_map_text(parent, txt))
        seen_urls |= new_urls
        if not new_urls: break
        print(f"[*] round {rounds}: {len(new_urls)} new chunk urls from manifest")
        before = set(have.values())
        with ThreadPoolExecutor(max_workers=2) as ex:
            list(ex.map(dl, new_urls))
        frontier = [p for p in have.values() if p not in before]

    # retry-once any manifest chunk that 404'd (transient failures are real)
    all_manifest = set()
    for lp in list(have.values()):
        try: all_manifest |= chunk_urls(base, open(lp, encoding="utf-8", errors="ignore").read())
        except: pass
    missing = [u for u in all_manifest if u not in have]
    if missing:
        with ThreadPoolExecutor(max_workers=2) as ex:
            list(ex.map(dl, missing))
        still = [u for u in all_manifest if u not in have]
        print(f"[*] manifest chunks: {len(all_manifest)} | downloaded {len(have)} | "
              f"unreachable {len(still)} (CSS-only / undeployed)")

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
