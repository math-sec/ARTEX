---
name: hunt-sqli
description: "Invoke when an in-scope HTTP/API input has a SQL query construction signal or a differential response worth testing. Use controlled error, boolean and timing probes, then narrowly scoped automation and minimal impact proof; preserve raw traffic and false-positive controls."
---

# hunt-sqli: SQL injection differential testing

Continue `bb-recon`, `api-recon` and `api-security` on one mapped operation/input. This skill consolidates external `bb-injection` SQLi and `hunt-sqli` with the user's URL/parameter candidate pipelines. `finding-evidence` governs reports. Do not call a database error, one 500, one delayed request, or a `sqlmap` label a confirmed SQLi without independent controls.

## Inputs and selection

Need an exact in-scope URL/method/parameter, baseline request and expected response, actor/session if needed, request budget, recorded traffic path, and permission for active injection tests. Candidate locations include query, form/JSON body, observed cookie, header, sort/filter/limit and path segment. Prefer observed dynamic operations over a global spray. `bb-recon`'s `param_targets.txt` is a selection list, not an instruction to run DAST on every entry.

The user's Notion SQLi methodology uses `gau` → URL dedupe → `qsreplace` → `httpx` error regex. This is useful for surfacing candidates but has two limits: the tools are not guaranteed in the ARTEX worker, and a regex match is an **indício**. Where available, run the pipeline only on an in-scope, live subset and preserve original parameter names/source. The native frontier merger emits `param_targets_single.txt` with one parameter per URL, avoiding the ambiguity of `qsreplace` changing several fields in one request. Use a small representative subset per distinct endpoint/parameter shape before widening.

### Optional Notion-derived screening recipe

Select applicable, already live entries from `bb-recon`'s `param_targets_single.txt` into `recon/sqli/selected-single.urls`, with source and rejection counts. The following is **candidate screening**, not a SQLi confirmation. It requires both binaries in the execution environment and the ARTEX recording proxy; do not install them during a task.

```bash
set -eu
command -v qsreplace >/dev/null
command -v httpx >/dev/null
test -s recon/sqli/selected-single.urls
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
test -n "${RATE:-}"
test -n "${THREADS:-}"
qsreplace "'" < recon/sqli/selected-single.urls > recon/sqli/quote.urls
httpx -l recon/sqli/quote.urls -no-fallback-scheme \
  -proxy "${HTTPS_PROXY:-${HTTP_PROXY:-}}" -rl "$RATE" -t "$THREADS" \
  -mr 'SQL syntax|mysqli_|MySqlClient|valid MySQL result' \
  -json -o recon/sqli/error-leads.jsonl
```

Keep the selected input, line counts, tool version, JSONL and stderr. Match only response content from the request to the same parameter; compare each hit with its unmodified and benign-malformed control in the procedure below. A missing match can mean the operation needed other arguments, authentication, a POST body or a different syntax; it is not a negative conclusion. The Notion `Fast vulns` one-liner uses a 20-URL cap and automated `sqlmap`; neither is a coverage or confirmation standard.

## Procedure

1. Record two clean baselines and one benign malformed input of similar type/length. Note status, body hash/semantic fields, error text and elapsed time. Check normal variance, cache, rate limit, WAF and authentication state. If request state changes on each call, use a disposable object or do not apply a generic replay.
2. Send one syntax probe suited to the observed input type (e.g. quote in a string field). A SQL-looking error or status delta prioritizes the candidate. A generic 500 can be a parser failure or WAF. Compare to the malformed control; record exact traffic IDs.
3. Test a paired true/false condition in the same syntactic context, e.g. on a safe numeric lab field `id=1 AND 1=1` versus `id=1 AND 1=2`. Keep the rest of the request identical. Repeat with reversed order and a fresh benign control. Look for stable **backend result** differences (row presence/count, business response, protected action) rather than status alone. If both variants error, change the hypothesis instead of claiming a blind SQLi.
4. If output is blind and program rules allow timing probes, choose a short, target-appropriate delay and compare multiple randomized baseline/control/candidate measurements. A single five-second response from the Notion case or external skill is a lead; queueing, jitter and WAF can produce it. Stop if latency/availability degrades. Use time as an oracle only when candidate delay tracks the chosen condition across repetitions and near-match controls.
5. After a reproducible signal, optionally run `sqlmap` on **one parameter and one request** when its binary exists in the agent's execution environment and the program permits automation. Verify actual CLI help and route it through the ARTEX recording proxy. Begin with detection techniques/risk that match the signal; do not use `--dbs`, `--dump`, file read/write or OS command options as an automatic step. Example only after manual signal:

```bash
command -v sqlmap && test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}" && \
  sqlmap -u 'https://app.example.test/api/item?id=1' -p id \
    --technique=BE --level=1 --risk=1 --threads=1 --batch \
    --proxy="${HTTPS_PROXY:-${HTTP_PROXY:-}}"
```

`sqlmap` is pinned in the ARTEX panel image, not guaranteed in the worker. If absent, keep the manual paired proof and record automation as unavailable. An authenticated request may require a task-private request file; do not put tokens in skill files, chat or durable memory.
6. Demonstrate impact proportionally: extract a controlled marker/constant, a non-sensitive version/row-count fact, or show an authorized lab state effect. Do not enumerate private tables or dump real-user records to strengthen a finding. If only a differential is possible, state exactly what it proves and what remains unverified. Deduplicate by query construction/root input path.

## Practical request pattern

When the candidate is a GET parameter, send each variant as a separate request so the recording proxy gives distinct traffic IDs. `--data-urlencode` preserves intended encoding; replace the example host and value only after scope/operation confirmation:

```bash
curl -sS -G 'https://app.example.test/api/item' \
  --data-urlencode 'id=1 AND 1=1' -D recon/true.headers -o recon/true.body \
  -w 'true_seconds=%{time_total}\n'
curl -sS -G 'https://app.example.test/api/item' \
  --data-urlencode 'id=1 AND 1=2' -D recon/false.headers -o recon/false.body \
  -w 'false_seconds=%{time_total}\n'
```

Do not run the numeric pattern on a string-only parser without adapting the syntax. Do not send one request repeatedly to a non-idempotent endpoint. Preserve controls, content hashes and response fields privately; avoid pasting sensitive bodies into agent context.

## Classification and handoff

- **Indício:** error regex, quote-sensitive status, WAF variation, isolated timing spike or tool flag.
- **Reproduced:** stable true/false backend behavior or condition-linked delay under matched controls, with exact request context.
- **Confirmed:** independent reproduction shows user input changes SQL query semantics and a concrete non-destructive effect/impact; traffic IDs, controls and limitations are bound under `finding-evidence`.
- **Disproved for tested variant:** stable benign behavior/rejection across exact syntax/input controls; other contexts remain unknown.
- **Inconclusive:** state drift, high latency variance, caching, WAF, tool absence or insufficient permission; checkpoint as unknown.

Use `record_fact` for candidates and bounded negatives, `record_coverage` if available, `report_finding` only after confirmation. Handoff parser/transport ambiguity to parameter testing, authorization effects to `hunt-idor`, and command execution only after a separate server-side effect is proven. Stop on rate limits, service errors, unexpected data, expensive queries or scope uncertainty.
