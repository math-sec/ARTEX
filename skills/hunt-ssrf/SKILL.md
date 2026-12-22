---
name: hunt-ssrf
description: "Invoke when an in-scope API, import, preview, webhook, PDF, image or URL field may cause server-side fetching. Attribute a configured callback to one input, distinguish DNS/HTTP/body effects, and prove only authorized impact under ARTEX SSRF policy."
---

# hunt-ssrf: controlled server-side fetch proof

Continue `bb-recon` or `api-recon` after identifying a URL-consuming feature. This skill consolidates external `bb-injection`/`hunt-ssrf` and Notion SSRF/PDF/redirect hypotheses under ARTEX's **code-owned callback policy**. `finding-evidence` handles reports. Never choose a public OAST endpoint or an internal/cloud address from a payload list by default.

## Preflight and platform policy

Need exact in-scope target operation, one candidate URL field, ordinary request, actor, allowed test mode, task traffic capture, and an operator-configured callback or verification URL. Read the runtime's DNSLog/OAST and SSRF verification guidance **before** selecting a destination:

- If ARTEX supplies a global **SSRF verification URL**, use that URL exactly, including its path and query. Do not append an ID, redirect it, substitute DNSLog or use a public callback. If the required test cannot use it, stop SSRF verification and report the blocker.
- Otherwise, if `dnslog` is bound and configured, allocate/poll through that tool only. Generate a separate allocation for each candidate field when the provider's event format cannot distinguish sub-tags. Never invent a domain or launch a separate Interactsh client.
- If neither is available, do non-OAST analysis of the URL flow, document the candidate and request platform configuration. A reflected URL, validator error or delay is not confirmation.

This platform policy is stronger than any third-party note or external skill recipe. In particular, the Notion `SSRF` page contains file/gopher/Redis shell and cloud metadata payloads; those are not default bug bounty probes and are not copied here.

## Procedure

1. Map candidate sinks from captured requests and source/JS: `url`, `image`, `avatar`, `webhook`, `callback`, import-from-URL, PDF/screenshot render, document parsing and media transcoding. Record whether the target fetch is synchronous, queued or performed by a browser, and whether response body/status is returned.
2. Capture a clean baseline and one inert invalid-URL control. For each candidate field, send **one** request containing the exact configured destination or one allocated DNSLog value, with all other fields unchanged. Record the target traffic ID, time, field name and task/job ID. Avoid batching several fields with one callback: it prevents attribution.
3. Poll the configured receiver through its bound tool if applicable. Classify observation: no interaction, DNS lookup only, HTTP request, or target response containing known callback body. Verify that the interaction came after the test and is not your own direct request, preview client, browser navigation or a third-party scanner. An error echo containing the supplied URL is not an outbound request.
4. For a synchronous fetch, compare the target's response with a known harmless callback body/status controlled by the operator. Body returned to the caller demonstrates a different capability than DNS-only or blind HTTP. If the policy's exact URL cannot supply a known body, label that limit rather than changing destination.
5. Repeat a positive with a fresh permitted allocation or a separate controlled run using the same exact verification URL, plus a near-match field/control. Check redirects, DNS caching, async retries and response rewriting. For PDF/headless contexts, distinguish the renderer's outbound request from a server API fetch; neither implies local file read or internal reach without separate proof.
6. Explore a chain only when the program and platform allow a specific controlled destination and the prior step is proven. The Notion `303` redirect bypass is a hypothesis for a configured redirect service; it cannot be run by changing ARTEX's exact global SSRF verification URL. Do not scan internal IPs/ports, request metadata credentials, read local files or issue Redis/gopher commands merely to raise severity.

## Practical request template

Prefer the bound HTTP tool to keep the target request and callback correlation in task traffic. For a permitted GET field, `curl` through the task proxy can encode the configured URL as a parameter value; replace placeholders only from runtime configuration, without changing the destination itself:

```bash
curl -sS -G 'https://app.example.test/api/preview' \
  --data-urlencode 'url=EXACT_OPERATOR_CONFIGURED_URL' \
  -D recon/ssrf-preview.headers -o recon/ssrf-preview.body \
  -w 'elapsed=%{time_total}\n'
```

Do not run this command against a real target until scope and callback policy are confirmed. Keep callback credentials out of files and chat. For parameter name discovery, the worker's `ffuf` can test a bounded GET wordlist only under program rules and with the recording proxy; a response delta does not prove a fetch.

## Classification and handoff

- **Indício:** URL echo, parse/error/status difference, delay, or uncorrelated callback.
- **Reproduced:** a target-side DNS/HTTP callback is correlated to one field and repeated with a negative control, or a known external response body is returned, with origin still under review.
- **Confirmed:** an unauthorized server-side fetch capability or more specific protected effect is independently reproduced, with exact target request, callback/response evidence, scope and program acceptance context. Describe whether it is DNS-only, blind HTTP, full response read or a separately proven chain; do not claim internal access from an external callback.
- **Disproved for tested field/variant:** no interaction under complete receiver health and bounded observation; other fields, async windows and URL formats remain unknown.
- **Inconclusive:** receiver absent/failing, async delay, shared allocation, direct-client fetch ambiguity or exact URL unable to test the hypothesis; checkpoint without a negative claim.

Use `record_fact` for candidates, controls and bounded negatives, `record_coverage` when available, and `report_finding` only after `finding-evidence` review. Handoff PDF/upload processor inputs to upload testing, redirect behavior to open-redirect/URL-parser testing, and browser-only callbacks to XSS only when actual script execution is observed. Stop on out-of-scope destination, third-party data, service errors, rate limits, policy uncertainty or callback source ambiguity.
