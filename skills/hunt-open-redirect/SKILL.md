---
name: hunt-open-redirect
description: "Invoke when an in-scope navigation, callback or return parameter controls browser redirection. Identify the exact destination reached, then verify any OAuth or server-side-fetch chain with controlled accounts and destinations."
---

# hunt-open-redirect: destination and chain proof

The Notion regex-bypass note suggests reading client validation to choose variants; its account-takeover example shows a **possible** redirect-to-token chain. The external `hunt-open-redirect` supplies candidate parameter names. Do not label every redirect as account takeover; `hunt-oauth` owns code/token binding and `hunt-ssrf` owns server fetch.

## Inputs and procedure

Need observed redirect route/parameter, allowed in-scope origin, a tester-controlled destination allowed by program rules, browser or raw traffic capture, and controlled OAuth login if chaining is considered. Do not send proof links to real users or real codes/tokens to uncontrolled destinations.

1. Capture a normal redirect and record whether destination is in `Location`, JavaScript navigation, meta refresh or a server-side fetch. Determine which query/path value selects it. Use an allowed same-origin destination as positive control and an untrusted owned destination as negative control.
2. Try a small parser-led set: absolute URL, protocol-relative URL, `@` userinfo or encoded separators only if normal validation suggests their relevance. For client-side regex, inspect the actual JS rule and resulting browser URL; bypassing a client regex is only a lead if the server or browser ultimately navigates externally.
3. Record raw `Location` and **final browser origin**, including intermediate hops. Do not auto-follow without saving the first response. If external navigation is confirmed, classify its standalone impact according to program policy and observed trust context.
4. For an OAuth/login chain, use two owned accounts and an allowed controlled destination. Run the exact normal authorization flow and determine whether a code/token actually reaches the destination and can be bound to the wrong session/client. If the redirect loses the code or the provider rejects its URI, report only open redirect. Hand the full flow to `hunt-oauth`.
5. For server-side fetch, use the ARTEX configured exact callback mechanism; a browser redirect is not SSRF. Stop after a minimal proof and preserve final destination/callback evidence.

## Worker triage

```bash
curl -sS -i --max-redirs 0 \
  'https://app.example.test/continue?next=https%3A%2F%2Fowned-callback.example.test%2F' \
  -H 'Cookie: session=<owned-test-session>'
```

Replace destination with an authorized tester-owned origin; never print real tokens. Repeat in browser if JavaScript or URL parsing is involved.

## Verdict and handoff

**Lead:** parameter reflected in response or parser accepts unusual string. **Confirmed redirect:** browser navigates to the controlled external origin through the in-scope route. **Confirmed OAuth/SSRF chain:** only after separate code/token binding or attributed server fetch proof. **Disproved for tested variant:** remains on allowed origin or rejects the destination. Preserve first response, final URL, browser/traffic IDs, validator behavior and controlled destination. Send chain to specialist and final evidence to `finding-evidence`.
