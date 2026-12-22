# Module 3: content discovery and quick hits

Load after the host and path prefix are in scope. Adapts Notion `Tricks and quick hits`, `Regarding fuzzing`, `Recon #1/#2` and `Reconsh` quick-check/content phases, plus the external `bb-recon` recipes. Keep raw artifacts and a live negative control.

## High-signal first, then deeper content

The included [quick-hit wordlist](../wordlists/quick-hits.txt) focuses on small route descriptors: Git HEAD, OpenAPI/WADL, Spring actuator, GraphQL and metadata. Larger or potentially secret-bearing names are retained separately in [sensitive candidates](../wordlists/sensitive-candidates.txt) for one-at-a-time validation; do not feed that list to a bulk GET command. Confirm the chosen list is present in the worker after integration; otherwise use `/opt/wordlists/api.txt` and `/opt/wordlists/common.txt`. Start on the specified host/prefix; choose `RATE`, `THREADS`, `DURATION` based on policy and observed health. `ffuf` is available in the worker, while feroxbuster is not guaranteed. Example:

```bash
set -eu
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
test -n "${RATE:-}"
test -n "${THREADS:-}"
test -n "${DURATION:-}"
test -s "${SKILL_DIR}/wordlists/quick-hits.txt"
ffuf -u 'https://app.example.test/FUZZ' \
  -w "${SKILL_DIR}/wordlists/quick-hits.txt" -rate "$RATE" -t "$THREADS" \
  -maxtime "$DURATION" -ac -sf -se -mc all -of json \
  -o recon/quick-hits.json -x "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
jq -r '.results[]?.url' recon/quick-hits.json > recon/quick-hits.urls.txt
```

Do not assume `${SKILL_DIR}` is visible to sandboxed Bash for a runtime-uploaded skill; see the packaging dependency in `SKILL.md`. Do not run this exact root URL if only `/api/` is in scope. For larger discovery, `/opt/wordlists/fuzz-Bo0oM.txt` is bundled in worker. Use `/opt/wordlists/raft-large-directories.txt` or `raft-large-files.txt` only when smaller lists show valuable unique paths and budget allows it. The Notion `Reconsh` deliberately selected fuzz-Bo0oM over a much larger raft list for practical runtime; preserve the measured tradeoff and record per-run results.

## Directory tree and backup variants

The merger's `arvore_dirs.txt` lets you test a small list at each observed ancestor instead of recursively fuzzing blindly. Track (directory, wordlist, request count, found candidates). Avoid testing the same path repeatedly. Generate backup hypotheses from an *observed* filename, e.g. `config.json` → `config.json.bak`, `config.json.old`, `config.json~`; avoid multiplying all extensions across every path. A file-like response must be compared with a random sibling and inspected for actual data before handoff.

The user's `Tricks and quick hits` also suggests prefix and extension variation. Build a **small, source-labelled candidate set** from actual app names, route stems and observed technology: for an observed `/portal/login`, consider nearby `/portal/admin` or `/portal/debug` only if the task scope includes that path; for an observed `.aspx` application, test a matching extension only on relevant names. Do not run every framework extension on every host. Generate `recon/derived-paths.tsv` with candidate path, source observation, rule (`prefix`, `extension`, `backup`, `version`), permitted prefix and reason. Deduplicate against `endpoints_master.txt`; select the highest-value finite batch before `ffuf` or `curl`. Save tested count, soft-200 control, non-generic response count and unique operation count per rule so the next run can judge whether to widen or stop.

For historical paths from [Module 2](02-urls-js-params.md), distinguish an archive-only path, a current live response and a current operation exercised with a test actor. Prioritize an old route only when it relates to a meaningful function or version boundary. If the current root rewrites every path to the same SPA shell, do not call historical names live based on status 200 alone.

## Specific quick checks

```bash
curl -sS -D recon/git-head.headers -o recon/git-head.body --max-time 10 'https://app.example.test/.git/HEAD'
curl -sS -D recon/missing.headers -o recon/missing.body --max-time 10 'https://app.example.test/__artex_missing_2468__'
```

If `/.git/HEAD` returns a plausible `ref:` line and differs from the missing control, record a lead. Do not clone/dump the repository automatically. Apply the same control to `openapi.json`, `swagger.json`, `v3/api-docs`, `actuator`, backup names and debug endpoints. A 401/403 may prove a route exists but not a bypass. A 200 serving the same SPA shell as the random path is a soft 200.

For a sensitive filename from the separate list, first use a single scoped HEAD request and inspect status, content type, length and redirect without downloading the body. If HEAD is unsupported or inconsistent with GET, mark the check partial and decide whether a bounded, task-private sample is proportionate under program rules; stop when the server ignores a size limit or exposes unexpected user data. Do not include raw secret values in the summary.

For a Spring Actuator clue, first determine whether the in-scope index or a single documented endpoint is actually exposed, compare with the missing-path control, and inspect only the minimum response needed to establish whether operational data is accessible. Do not automatically request heap dumps, environment secrets or broad health/detail endpoints. The Notion Spring Boot case is a prioritization example, not evidence that every Actuator index is a reportable exposure.

For Apache `server-status`, test only a scoped path with a missing-path control and inspect the minimum response needed to establish whether it is a real status page. A public page can contain other users' URLs, IPs or tokens; do not start continuous monitoring or run the external `server-status_PWN` script from the note. Record that sensitive data may exist without copying it into shared summaries. Hand a proportional exposure proof to the evidence specialist.

For backups found through archive results, keep the archive URL, original in-scope path, timestamp, filename and extension as a **historical lead**. Compare the current path and a random sibling with a bounded HEAD request before any content sample. An old Wayback snapshot is not evidence that a current backup is reachable; do not bulk-download historical archives or backup bodies. Prioritize names tied to an observed application file or release rather than every `.zip` or `.sql` string.

The Notion header list is useful as a hypothesis for proxy/auth inconsistencies, but hundreds of copied header spellings create noise and can spoof internal identity. If a mapped 403 endpoint and architecture evidence justify it, test one relevant header variation against the exact request and an invalid-control route, then compare protected action/data. Do not automate the huge list as a default scan or classify status alone as auth bypass.

For Nuclei, call ARTEX `nuclei-scan` on verified live inputs and its pinned template set. Keep matches as candidates and reproduce independently. Do not run generic `-dast` across every discovered query in the first recon pass; route high-value parameters to the appropriate testing skill with explicit budget.

## Output

Save candidate URL, wordlist, directory ancestor, request count, control response, status, length/hash, auth state, technology clue, raw JSON/log path, and next hypothesis. Explicitly mark partial scans, error stops and untested ancestors. Report no quick hit from filename, status or scanner match alone.
