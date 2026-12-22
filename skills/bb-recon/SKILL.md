---
name: bb-recon
description: "Invoke at the start of an authorized web bug bounty hunt or when new in-scope assets are added. Run per-asset or explicitly authorized wildcard reconnaissance, join passive sources, live services, archive/crawl/JS, parameters and quick checks into a scoped, provenance-rich frontier for testing."
---

# bb-recon: operational web bounty reconnaissance

This is the main recon skill. It builds actionable attack surface, not a vulnerability report. Invoke `bbot-recon` for recursive passive or active asset discovery when bound; invoke `api-recon` for SPA/API static and runtime mapping; invoke `nuclei-scan` for policy-approved templates. Do not rerun or replace their internals. Use `finding-evidence` to convert independently verified quick hits into findings. This skill's local script joins results and maintains provenance; it does not make network requests.

Read only the needed module when entering its phase: [asset and service discovery](references/01-assets.md), [URL, JS and parameters](references/02-urls-js-params.md), [content and quick hits](references/03-content-quick-hits.md), [authenticated/browser operations](references/05-authenticated-operations.md), [change and resumption](references/06-change-resume.md), [conditional DNS/code/cloud/protocol surfaces](references/07-conditional-surfaces.md), and [source choices and portability](references/04-source-decisions.md). If a reference is not available to the runtime agent, use the procedure below and record the missing module. A skill cannot add a binary, MCP, permission, or program scope.

## Preflight: choose the mode and rate from the actual task

1. Read program scope, exclusions, authentication, scanner restrictions and rate/traffic rules. Record exact allowed origins and path prefixes in `recon/scope.json`, e.g. `{"https://app.example.test": ["/"]}`. This is the active-test scope for this run. Domain relationships, ASN, search results, CNAME and historical URLs are leads until independently scoped.
2. **Per-asset default:** work only on the supplied host and its authorized ports/paths. Do not enumerate or probe sibling hosts just because the URL is under the same apex. **Wildcard mode:** discover subdomains only when the task explicitly includes that wildcard or broad organizational scope. **Passive-only mode:** use third-party sources without contacting the target when scanners are disallowed. **Deep mode:** opt in to content, ports and high-volume probing only where rules allow.
3. Select the active request rate and concurrency for each host from policy, baseline latency/error/429 behavior, WAF signs and task budget. Record the chosen numbers, why, and any adjustment in `recon/run.json`. Begin with a small sample; increase only while responses stay healthy and the program permits it. A global number copied from a note (such as `-t 350/500`) is not a target-specific rate. Stop or reduce on 429, sustained 403, rising 5xx/timeouts or service instability.
4. Create `recon/`, save the task ID, allowed origins, source mode, start time, tools present (`command -v ffuf curl python3 jq httpx subfinder katana x8 arjun qsreplace`), proxy presence and planned phases. The ARTEX worker image guarantees `ffuf`, `curl`, `python3`, `jq` and wordlists at `/opt/wordlists/`; the other binaries in that check are conditional. Never install dependencies or update template/wordlist sets during a task. Keep the task recording proxy and CA enabled.
5. For every phase record input count, output count, in-scope count, rejection/failure count, runtime and paths to raw logs. A tool failure is `unknown` coverage, not zero discovered assets.

## Phase 1: assets and live services

- For a declared wildcard/apex, call `query_passive_sources` with the apex if bound, then use `bbot-recon` Mode P. Keep source/provider failures. If BBOT is unavailable, optional `subfinder`/certificate-source recipes in [01-assets.md](references/01-assets.md) apply only if the agent's execution environment has those binaries. Deduplicate names but retain sources. Do not promote a shared-cloud IP to scope from a certificate.
- Apply the [conditional surface module](references/07-conditional-surfaces.md) when wildcard DNS, a scoped network endpoint, owned public code, cloud/mobile asset or protocol clue actually exists. Record explicit eligibility and the scope source before any active branch.
- For a single host, start from the host supplied by the task. Record CNAME, A/AAAA, HTTP redirect, title/status, TLS/technology only where scope permits. A 401/403 is a live endpoint, not a dead host. Follow redirects only if the destination is in scope; keep out-of-scope redirect as intel.
- `httpx`, `dnsx`, `naabu` and `katana` exist in the panel Docker image, but not as guaranteed Bash commands in the isolated worker. Verify `command -v`; use the bound platform tool, BBOT or `curl`/Python fallback where appropriate. Never say a phase ran because a binary exists somewhere else in ARTEX.

## Phase 2: URLs, JS, API and historical paths

- On a live in-scope service, invoke `api-recon` for SPA static/runtime analysis. Its Gate A, scripts and phase ordering take precedence. Preserve `api_static.txt`, `routes.txt`, `params_merged.json`, runtime traffic, and incomplete-coverage notes. Avoid a second ad-hoc JS downloader that duplicates the native harvest.
- If CLI discovery receives only a challenge, generic SPA shell or empty navigation while a permitted controlled browser displays more, switch to the [authenticated/browser module](references/05-authenticated-operations.md). Record the discrepancy and browser requests under the same rate and scope budget; do not treat the CLI result as a negative conclusion.
- Collect authorized archive/Wayback results via `bbot-recon` or optional `gau`/`waybackurls` when available. Historical URLs are candidates: revalidate host/path before requesting them. Crawl only approved origins; choose depth and request rate from the task. Preserve source URL and timestamp.
- Merge static, runtime, archive, crawl, content and parameter sources with `scripts/recon_frontier.py` (command below). The merger produces the cumulative directory tree, endpoint union, parameter targets and source hashes/lines described in the user's Reconsh handoff. It strips original query values, so tokens do not enter the candidate lists. It does not claim an endpoint is live.

```bash
mkdir -p recon
python3 "${SKILL_DIR}/scripts/recon_frontier.py" \
  --scope recon/scope.json \
  --source static=recon/api_static.txt \
  --source runtime=recon/runtime_urls.txt \
  --source archive=recon/archive_urls.txt \
  --params recon/discovered_params.tsv \
  --out recon/frontier
```

When ARTEX captured responses have separately validated URLs, add `--live-source traffic=recon/validated-live.jsonl` to that command. Each JSONL row needs `url`, HTTP `status_code` and a bound ARTEX `traffic_id`, e.g. `{"url":"https://app.example.test/api/item","status_code":200,"traffic_id":"capture_7"}`. Bare URLs or incomplete rows are counted as unverified and not promoted. Do not mark archive, static or scanner candidates live merely because they appear in the union.

Only supply files that exist; absent phases remain `not_run` in the manifest. A `--params` line is `https://app.example.test/api/item<TAB>debug,format`; the actual file must contain a tab. `param_targets.txt` preserves combined discovered keys for coverage, while `param_targets_single.txt` provides one key per URL for attributable class-specific screening. Both contain `FUZZ` placeholders and no original query values. `endpoints_master.txt` contains query-free URL candidates; `arvore_dirs.txt` contains cumulative ancestors. `endpoints_live.txt` holds only URLs with captured HTTP responses; `arvore_dirs_from_live.txt` and `param_targets_from_live.txt` are **derived candidates**, not directly verified live paths or active parameters. `provenance.jsonl` binds each candidate to an exact task source file, hash and line and can retain a source document URL/line/offset or traffic ID when supplied. Review `stats.json` for out-of-scope/invalid/unverified counts before any active pass. Isolated targets omit companion fields, so reconstruct a valid task-private request with those fields before treating a negative response as coverage; count probes that reached the intended operation.

**Packaging dependency:** scripts inside built-in skills are available to sandboxed Bash at `${SKILL_DIR}` after the worker image is rebuilt with this skill. A runtime-uploaded or nondefault skill directory is not visible there today. If the worker image has not been rebuilt, record the script as unavailable and continue with the other recon phases. Do not assume a runtime upload gives the worker filesystem access.

## Phase 3: parameter, content and quick-hit selection

- Prioritize features and variants from the endpoint union: admin, account, billing, export/import, upload, webhooks, OAuth, GraphQL, old API version, debug and new/legacy routes. Keep an explicit reason and owner/context for each candidate. The [URL/JS/parameter module](references/02-urls-js-params.md) explains `unfurl`, `x8`, `arjun`, `qsreplace` and the native-script alternative, including when tools are absent.
- For in-scope GET paths, apply a small high-signal content list first, then the bundled `/opt/wordlists/fuzz-Bo0oM.txt`, then larger lists only when returns justify them. Use the exact same host/prefix, and run a random missing-path control to detect soft 200. Keep 200, 3xx, 401, 403, and 405 leads; do not filter them out at collection. See [03-content-quick-hits.md](references/03-content-quick-hits.md).
- For mass tests permitted by the program, set `RATE`, `THREADS` and `DURATION` from your recorded per-host choice. This command uses the worker's bundled `ffuf` and ARTEX recording proxy. Do not run it if proxy or scope is missing. Retain JSON and tool stderr for resumption.

```bash
set -eu
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}" || { echo 'ARTEX recording proxy missing' >&2; exit 1; }
test -s recon/scope.json && test -s /opt/wordlists/fuzz-Bo0oM.txt
test -n "${RATE:-}" && test -n "${THREADS:-}" && test -n "${DURATION:-}"
ffuf -u 'https://app.example.test/FUZZ' -w /opt/wordlists/fuzz-Bo0oM.txt \
  -rate "$RATE" -t "$THREADS" -maxtime "$DURATION" -ac -sf -se \
  -mc all -of json -o recon/ffuf-root.json -x "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
jq -r '.results[]?.url' recon/ffuf-root.json > recon/ffuf-root.urls.txt
```

Use the actual scoped host, chosen rate and wordlist. The `ffuf` URL is an example, not a target. Run only against paths allowed by `recon/scope.json`, and do not launch a root-path scan if only `/api/` is permitted. Feed `ffuf-root.urls.txt` to the merger, not the JSON aggregate directly. If `ffuf` is stopped by errors/WAF, record partial coverage and continue manually or defer; never remove the recording proxy to make it work.

- Quick hits are candidate-producing checks: `/.git/HEAD`, OpenAPI/Swagger specs, actuator/debug endpoints, backup extensions derived from observed filenames, exposed source maps, alternate API versions, auth redirects, and high-value content behind 401/403. Validate with a random sibling, actual response/body and relevant auth context. Do not run a complete Git dump, retrieve a backup database, use found credentials, or report a version/banner alone. Use `finding-evidence` for a confirmed result.
- Apply [bounded prefix, extension and historical-delta recipes](references/03-content-quick-hits.md) after observing the relevant app names, stack or old route. Record which candidate family produced each path and how many were tested.

## Phase 4: handoff to hunting and checkpoint

Produce `recon/summary.md` with: task/scope/mode; tools executed and unavailable; source and error counts; assets and live services; endpoint/parameter counts; top prioritized attack paths with evidence source; untested directions and negatives; tool/time/context cost; and the exact files to resume. Add `recon/operations.tsv` using the [operation matrix](references/05-authenticated-operations.md): method/route, feature, actor/role, state prerequisite, input/output type, API version, source traffic, confidence and next hypothesis. A URL without a valid operation/context remains a candidate row. Use `insert_assets` for in-scope services/endpoints and `record_fact` for sourced hypotheses or out-of-scope intel according to ARTEX's tool contracts. Do not send a raw 10,000-line tool dump into the model context.

At interruption or a new run, follow [change and resumption](references/06-change-resume.md): preserve source snapshots, candidates, failed stages and tested-negative observations; compare only like-for-like scope and method/actor contexts. A changed URL list alone does not prove a newly vulnerable operation.

Route a candidate by actual mechanism: authorization to `api-security`/authz specialist, authentication/OAuth to `api-security`, parameter interpretation to `api-security`, XSS/SQLi/SSRF/path/command/upload to the appropriate approved skill. A scanner match or quick hit remains an indício until reproduced through captured traffic. `report_finding` requires independent confirmation and impact under `finding-evidence`.

Stop the active phase on out-of-scope redirect, third-party data, rate limit, WAF ban, high 5xx/timeouts, unstable service or program-policy uncertainty. Keep raw artifacts, partial frontier, failures and stop reason. Do not infer “no surface” from an unavailable tool or an interrupted run.
