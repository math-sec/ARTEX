---
name: hunt-xss
description: "Invoke when in-scope user-controlled input appears in HTML, a DOM sink, a document renderer, or a stored field viewed by another test actor. Map output context, prove browser execution with an inert marker, then establish realistic victim reach and impact."
---

# hunt-xss: context to browser proof

Continue `bb-recon`, `api-recon` or upload testing on a concrete reflection/storage path. This skill consolidates external `bb-web` and `hunt-xss`; use `finding-evidence` for reporting. A string in HTTP response, scanner hit, missing CSP, `alert(1)` in a self-view, or encoded payload is not sufficient to claim cross-user impact. Load [contexts and delivery](references/contexts.md) for the relevant sink only.

## Inputs and preconditions

Need exact in-scope endpoint/feature, source parameter or stored field, normal request, expected viewers and their roles, allowed test accounts, browser tool availability, and task traffic capture. For stored cases use A as author and B as viewer. Identify if a field goes to an admin/log/email recipient that you do **not** control; use blind callback only if the program permits and ARTEX has a private bound receiver. Do not send a real user a test payload.

## Procedure

1. Send a unique alphanumeric canary and confirm it does not occur in a no-canary baseline. Discover where it appears: text node, attribute, JS string/template, URL, JSON consumed by UI, SVG, Markdown, email or DOM sink. Record HTML/DOM location and encoding. A canary in JSON but not rendered in a browser is an input lead, not XSS.
2. Probe a small character set appropriate to that context (`'`, `"`, `<`, `>`, backtick) one at a time. Compare raw response, parsed DOM and CSP/response content type. The external source correctly warns that percent-encoded delimiters inside an HTML attribute may remain literal; confirm with a real browser rather than a text grep.
3. Choose one inert, context-specific proof from [contexts.md](references/contexts.md). Do not spray a generic `<script>` wordlist into every endpoint. For HTML content, a harmless test may assign a random marker to `window.__artex_xss_proof`; for JS-string or attribute context, adapt quoting/escaping to the observed parser. Keep the marker unique and avoid network exfiltration, credential access or privileged actions.
4. Open the exact URL or stored record in a fresh controlled browser session. Observe execution in the correct origin and record console/DOM effect, CSP result, final URL and traffic. For stored XSS, make B view A's object without A's session artifacts; verify the value persisted and executes for B. The user's Notion XSS case distinguishes self-XSS through a POST field from a reflected GET issue with different reach; record actor/viewer prerequisites instead of merging their impact.
5. For blind sinks, use an approved private callback with a unique tag per input location and timestamp. A callback is an execution signal only after ruling out server-side fetching or link preview; browser user-agent alone is weak. If no callback arrives within the observation window, record unknown rather than claiming the sink is safe.
6. Establish proportional impact from the browser context: relevant origin, viewer role, ability to read/change only data in a disposable test account, or a same-origin API effect with an owned object if permitted. Do not exfiltrate tokens or real user data. If only A can make A execute the payload, classify self-XSS and explain the precondition rather than claiming cross-user compromise. Reproduce with a fresh marker and deduplicate by sink/root sanitizer.

## Command-level discovery

Candidate URL keys come from `bb-recon` and `api-recon`. On one in-scope GET endpoint, use `curl` through the recording proxy for the canary and compare a baseline; `curl` output is screening, not execution proof:

```bash
curl -sS -G 'https://app.example.test/search' \
  --data-urlencode 'q=artexCanary7p29' -D recon/xss.headers -o recon/xss.body
grep -oF 'artexCanary7p29' recon/xss.body | head -5
```

The Notion `Recon #6` sequence combines archive URLs, XSS pattern filtering and Dalfox reflection screening. For a live, in-scope subset with one query name per URL from `bb-recon`, the optional `qsreplace`/`httpx` equivalent below screens for reflection through ARTEX's proxy. It does not establish script execution, and `qsreplace` must not be used on a multi-parameter URL when attribution matters:

```bash
set -eu
command -v qsreplace >/dev/null
command -v httpx >/dev/null
test -s recon/xss/selected-single.urls
test -n "${HTTPS_PROXY:-${HTTP_PROXY:-}}"
test -n "${RATE:-}"
test -n "${THREADS:-}"
qsreplace artexCanary7p29 < recon/xss/selected-single.urls > recon/xss/canary.urls
httpx -l recon/xss/canary.urls -no-fallback-scheme \
  -proxy "${HTTPS_PROXY:-${HTTP_PROXY:-}}" -rl "$RATE" -t "$THREADS" \
  -ms artexCanary7p29 -json -o recon/xss/reflection-leads.jsonl
```

Keep input/output denominators, tool failures and the original parameter name; compare a no-canary control. `dalfox` is bundled in the ARTEX panel image, not guaranteed in the worker; use it only if exposed to the agent, in scope, rate controlled and through captured traffic. Its reflection or XSS label is an indício requiring the browser proof above. ARTEX `playwright-cli` or bound browser tools may support that proof; check visibility before depending on them.

## Classification and handoff

- **Indício:** canary reflected, dangerous-looking HTML, scanner match, absent CSP, callback with uncertain cause, or payload visible in a self-view without demonstrated execution.
- **Reproduced:** inert script effect executes in the intended controlled browser origin/viewer context on repeat, while reach/impact remains under review.
- **Confirmed:** browser-side execution is repeatable in a relevant victim-equivalent session and the attacker-controlled delivery path plus concrete permitted impact are recorded with request/response, origin and viewer context.
- **Disproved for tested context:** value is safely encoded/treated as text across raw response and parsed DOM; other renderers and sinks remain unknown.
- **Inconclusive:** no browser, inaccessible viewer, CSP ambiguity, async blind sink, or incomplete capture; preserve candidate and prerequisite.

Use `record_fact` for candidates/negatives, `record_coverage` when available and `report_finding` only after the confirmation bar. Handoff cached cross-user delivery to a cache specialist, upload delivery to upload testing, and DOM source/sink trace to `api-recon`/source analysis. Stop on unexpected real-user delivery, sensitive browser data, out-of-scope origin, service errors or policy uncertainty.
