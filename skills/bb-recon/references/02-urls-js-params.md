# Module 2: URL, JS, API and parameter frontier

Load after a live, in-scope service is known. Combines the `bb-recon` URL/JS/parameter recipes, the Notion `Meu recon` sequence (main → scripts → runtime → source maps), `Recon #1/#2`, `Regarding parameter discovery`, and `Reconsh` endpoint union/synthesis. Keep `api-recon` as the native primary extractor.

## Current app and historical sources

1. Invoke `api-recon` on the SPA/API and complete its gates. It already harvests bundles, chunks, source maps, routes, methods, bodies and runtime triggers. Store an export of the URL candidates in `recon/api_static.txt` and `recon/runtime_urls.txt` for the offline merger. Do not grep a giant bundle into model context or infer HTTP method from a string in JS.
   For a high-value client clue, trace the observed input through the extracted JS/source map to the relevant request or DOM use. Keep the exact file URL, line/offset, function and matched runtime traffic. A string resembling an endpoint or secret is an `inferred` lead until that flow is observed. The user's code-review notes favor critical functions and source-to-sink context over a raw keyword count; do not build a second JS crawler alongside `api-recon`.
   If a scoped Next.js page visibly exposes its build manifest, inspect `__BUILD_MANIFEST.sortedPages` in the controlled browser or the already downloaded manifest. The first Notion export's `NextJS Paths Recon` note describes this as conditional on manifest access. Save the manifest URL/revision and page names as static route candidates; do not infer that every page is live, accessible to the current actor or within a narrower program path. Compare them with `api-recon`'s existing routes before adding unique rows.
2. Invoke `bbot-recon` Wayback Mode P for the scoped apex/host where applicable. If optional local binaries exist and program rules permit their third-party queries, equivalent source files can be created with:

```bash
command -v gau && gau app.example.test > recon/gau.txt
command -v waybackurls && printf '%s\n' app.example.test | waybackurls > recon/wayback.txt
```

When optional Katana is present and a scoped `/api/` crawl is permitted, do not use its default root-domain scope. Adapt the exact origin/path regex and task budget, then require proxy capture:

```bash
set -eu
command -v katana >/dev/null
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
test -n "${RATE:-}"
katana -u 'https://app.example.test/api/' -d 2 -jc \
  -cs '^https://app[.]example[.]test/api(/|$)' \
  -proxy "${HTTPS_PROXY:-${HTTP_PROXY:-}}" -rl "$RATE" \
  -elog recon/katana-errors.log -o recon/katana.txt
```

Check installed flags with `-h` because these tools are not guaranteed in the ARTEX worker. Never feed an archived sibling host into an active tool until its scope is checked. The merger will reject origins outside `scope.json` but does not replace the task's authorization check. Also compare current `robots.txt` and sitemap hints with authorized historical copies, keeping source dates; a formerly linked route is a candidate only. After normalizing the same scoped path set, `comm -23` can identify paths seen historically but absent from current crawl. Revalidate a small, high-value selection, including older API versions, and record redirects, actor and status. See [change and resumption](06-change-resume.md) for like-for-like comparison rules.

3. Inspect the `Link` headers of recorded responses, including `204 No Content`, for additional route relations. The user's `Hidden Endpoints via Link Headers` note places endpoint clues there even when the body is empty. Parse each target relative to the response's final URL, retain the exact response/traffic ID and relation, and apply the program scope gate before probing. A link target is `inferred` until the application serves an operation there. Likewise, a scoped `application.wadl` may describe methods/parameters missing from OpenAPI; add it as a contract source and hand parsed operation shapes to the conditional API-contract branch. Do not require SOAP UI or Burp plugins that the ARTEX worker lacks.

## Parameter mining

Use the existing `api-recon` parameter map first. Extract observed URL keys separately from guessed hidden keys. The Notion notes use `unfurl keys`, `x8`, `arjun` and `qsreplace`; these binaries are not in the worker image by default. If present:

```bash
command -v unfurl && unfurl -u keys < recon/urls-in-scope.txt > recon/observed-keys.txt
command -v x8 && x8 -u 'https://app.example.test/api/search' -w /opt/wordlists/params.txt -o recon/x8-results.txt
command -v arjun && arjun -u 'https://app.example.test/api/search' -m GET -oT recon/arjun-results.txt
```

Before using `x8` or `arjun`, check their actual help for proxy, concurrency, body/method and output flags. Ensure traffic is recorded through the task proxy; if the tool cannot use it, do not run it. The source Notion note says `x8` superseded Arjun for the author's pipeline, but that is not evidence it is universally superior. Run one on a known endpoint, compare unique validated parameters and cost, then choose.

The worker's `ffuf` can test candidate GET query names without adding a dependency. Set rate and duration per target, run against one operation, and compare to a random-key baseline. A changed response is a parameter lead, not a vulnerability:

```bash
set -eu
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
test -n "${RATE:-}"
test -n "${THREADS:-}"
test -n "${DURATION:-}"
test -s /opt/wordlists/params.txt
ffuf -u 'https://app.example.test/api/search?FUZZ=artex_probe' \
  -w /opt/wordlists/params.txt -rate "$RATE" -t "$THREADS" -maxtime "$DURATION" \
  -ac -sf -se -mc all -of json -o recon/ffuf-params.json \
  -x "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
```

`qsreplace` replaces **all** query values in each URL; it does not discover parameter names or isolate one field. That behavior is useful for fast screening but ambiguous when several fields are present. The bundled Python merger retains both `param_targets.txt` (combined names, existing contract) and `param_targets_single.txt` (one name per URL). Use the latter to select a small, live, in-scope batch for an applicable vulnerability skill. If `qsreplace` is installed and the task proxy is available, this transforms a task-private single-parameter list into canary requests without reintroducing the original values:

```bash
qsreplace artex_canary < recon/frontier/param_targets_single.txt > recon/canary-candidates.urls
```

`httpx` may then screen an applicable batch through the recording proxy at a rate chosen for the program; keep its JSONL, input count and failures. A match is a lead, not proof. Preserve the exact origin/path-prefix scope, omit redirect following, and use `-no-fallback-scheme` on input URLs with an explicit permitted scheme. The similarly named `-no-fallback` probes both HTTP and HTTPS according to [current httpx usage](https://docs.projectdiscovery.io/opensource/httpx/usage); it must not be used to restrict scope. If a worker lacks either binary, continue with bounded `curl` requests and recorded ARTEX traffic instead of installing it. Do not pipe every candidate to SQLi/XSS/SSRF scanners merely because a query key exists.

**Valid-request gate:** the isolated file drops other query keys and all original values. A multi-field operation may reject that shape before it reaches the code being investigated. Use an ARTEX-recorded valid baseline request and restore harmless required companion values in a task-private copy; change only one candidate key at a time, compare a random-key control, and count valid-operation responses over all attempted probes. Preserve method, body, content type and actor. A failure to reach the operation is `partial`, not a tested negative.

**Non-GET parameters:** the user's Notion parameter notes also describe POST form, JSON and XML inputs. Start from a valid captured request for each body type. Add one candidate field at the appropriate schema location while preserving required fields, send a benign marker through the recording proxy, then compare response fields or a disposable state effect against the unchanged request and a random-field control. For JSON, `jq` can create a task-private variant without hand-editing the baseline: `jq '. + {candidateFlag:"artex_probe"}' recon/valid-search.json > recon/search-candidate.json`; only use this pattern for an object-shaped root where the candidate belongs there. For XML, keep it well-formed and use an observed element/namespace; do not spray generic tags. `x8` and Arjun can support those methods only if the installed version, proxy, scope and request template allow it. Missing body-mode tooling does not imply the operation has no hidden parameters.

## Canonical merger and stage gates

Pass one source file per `--source label=path`. Files may contain plain URLs, `httpx` JSONL with `url`, or other JSONL with URL in `input`/`data`. Optional `--params` files contain exact `URL<TAB>comma-separated names` rows, transcribed from validated discoveries. The merger emits:

| File | Meaning |
| --- | --- |
| `endpoints_master.txt` | Query-free, in-scope URL union; a candidate, not necessarily live. |
| `endpoints_live.txt` | URLs from `--live-source` rows with HTTP status and ARTEX traffic ID; source evidence still needs review. |
| `arvore_dirs_from_live.txt`, `param_targets_from_live.txt` | Ancestor and parameter **candidates derived from** captured live URLs; those paths/keys are not independently verified live. |
| `arvore_dirs.txt` | Cumulative ancestor paths, constrained by scope. |
| `param_targets.txt` | URLs with discovered/observed query names and `FUZZ` placeholders. |
| `param_targets_single.txt` | One query name per URL for isolating a screening signal. |
| `provenance.jsonl` | Source label, exact task source file, SHA-256, line, URL without query values, parameter names and explicit live flag. JSONL source records may also provide `source_url`, `source_line`, `source_offset`, `traffic_id`; query values in URLs are stripped. |
| `stats.json` | Counts, including out-of-scope and invalid inputs. |

Validate important endpoints with small live probes and preserve method/status/response context in ARTEX traffic. `Reconsh` uses a live master input for Nuclei and a separate parameter input for DAST; that distinction is retained. Send only verified live, in-scope candidates to `nuclei-scan` when allowed. Use the native skill's ingestion and verification contract, not a raw match as a finding.

For JS/source-map clues, attribute a candidate to the **exact response or file and location** that contains it. The user's `Bug-monitor` note warns that crediting a root page for a clue in a different script loses the actionable source. A task-private JSONL line can carry `{"url":"https://app.example.test/api/item","source_url":"https://app.example.test/static/app.js","source_line":17,"source_offset":42,"traffic_id":"capture_7"}`. The merger removes query values from both URLs and rejects malformed metadata; raw evidence stays in ARTEX traffic. A `source_url` is provenance, not additional permission to request that origin.
