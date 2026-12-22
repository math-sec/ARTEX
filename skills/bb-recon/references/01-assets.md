# Module 1: assets, DNS and live services

Load when the task starts from an apex/wildcard, or when a new host must be validated. This module adapts `bb-recon` and the Notion `Recon #1/#2/#6` and `enumscript` chain. ARTEX's `bbot-recon` already handles recursive discovery and scope distance; use that first when bound.

## Exact host vs wildcard

For `https://app.example.test/` only, verify that host and permitted paths. `subfinder -d example.test` would produce siblings and is not a per-host action. For a scoped `*.example.test`, collect candidates passively and apply the task's explicit exclusions before any DNS/HTTP probe. Do not infer that an org's reverse-WHOIS domain, ASN IP, or cloud bucket is in scope.

## Passive source sequence

1. Call `query_passive_sources` with the declared apex, if bound. Log provider result/error counts. Use `bbot-recon` Mode P to query certificate and archive sources. Their outputs are leads; ARTEX scope distance controls ingestion.
2. When these tools actually exist in the agent execution environment, run one source at a time and save output with source names. Verify the local version/flags first. No runtime installs. Replace the example apex only with an authorized wildcard/apex.

```bash
command -v subfinder && subfinder -d example.test -oJ -cs -o recon/subfinder.jsonl
command -v amass && amass enum -passive -d example.test -o recon/amass-passive.txt
```

The original `bb-recon` includes `assetfinder` and raw crt.sh/CertSpotter requests. Use a platform passive source or BBOT when available; raw third-party API responses need source attribution, error handling and normalization. Subfinder's JSONL/collect-sources flags preserve provider attribution when supported by the installed version; inspect its schema before extracting names. If every passive source fails, mark passive coverage incomplete. A blank output is not proof that the apex has no subdomains.

## DNS and HTTP validation

For a single in-scope host, the worker has `dig` and `curl`:

```bash
dig +noall +answer app.example.test A
dig +noall +answer app.example.test AAAA
dig +noall +answer app.example.test CNAME
curl -sS -D recon/root.headers -o recon/root.body --max-time 15 'https://app.example.test/'
```

For a wildcard candidate file, filter hosts against the authorized wildcard/exclusions before probing. `dnsx` and `httpx` are optional in the isolated worker even though they are present in the panel image. If actually available, record their version, rate, raw output and failed names. Construct `recon/live-probe-urls.txt` with explicit schemes permitted by the program; the `httpx` scheme restriction below applies to those URLs, not to bare hostnames:

```bash
set -eu
command -v dnsx && dnsx -l recon/subdomains-in-scope.txt -a -aaaa -cname -json -o recon/dns.jsonl
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
test -s recon/live-probe-urls.txt
test -n "${RATE:-}"
test -n "${THREADS:-}"
command -v httpx && httpx -l recon/live-probe-urls.txt -no-fallback-scheme -proxy "${HTTPS_PROXY:-${HTTP_PROXY:-}}" -sc -title -server -td -location -json -rl "$RATE" -t "$THREADS" -o recon/http.jsonl
```

Choose `RATE` and `THREADS` for each host from the task's rules and observed health. Keep 401/403/405, redirects and timeouts separately; a 403 admin panel may be an interesting surface even though it is not a finding. Never follow a redirect to an excluded provider automatically. CDN/shared IP is evidence of hosting, not authorization to scan the IP.

## Active DNS, vhosts and ports

`Recon #1/#3/#5` include dnsgen/dnsx, naabu and large wordlists. The Notion `Reconsh` gates these behind wildcard, `--scope-discovery`, `--ports`, or `--deep`. Preserve that decision: no sibling DNS brute force or port sweep from a single host. A wildcard permits discovery only if program rules permit active DNS. Port scans need explicit network scope; use ARTEX's proxied `nmap` only where approved, not arbitrary `naabu` from the panel.

## Output

Save candidate host, passive source, DNS answer, HTTP URL, status, title/technology, redirect location, timestamp and error. Ingest only in-scope assets through `insert_assets`; record third-party/out-of-scope names as intel facts with source, never add them to scope. Handoff live URLs to Module 2. Keep source logs and negative observations for a later run.
