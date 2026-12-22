---
name: hunt-cors
description: "Invoke when an in-scope API response has CORS headers and returns account-specific data. Test trusted-origin rules with controlled origins and prove whether a real browser can read a credentialed response."
---

# hunt-cors: cross-origin readable data

The Notion CORS note identifies reflected `Access-Control-Allow-Origin` plus `Access-Control-Allow-Credentials: true` as a lead. The external `hunt-cors` correctly emphasizes browser proof. Header combinations alone do not establish exploitability: cookies may not be sent, the allowed origin may be controlled by the application, and a wildcard is not usable with credentialed fetch.

## Inputs and procedure

Need program scope, a sensitive but **owned** account-specific endpoint, a logged-in owned browser, an origin the tester controls and is allowed to use, and task traffic capture. Do not request third-party user data or host exfiltration for real users.

1. Record normal same-origin response and anonymous negative control. Confirm the body contains an owned identity marker or privileged data; a public endpoint has no credentialed confidentiality impact.
2. From curl, send `Origin` values for an owned external origin, `null` only if an actual sandboxed context will be tested, and one malformed near-match if the server suggests a weak allowlist. Capture `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Vary: Origin` and cookies. Do not run a broad origin bypass list without a specific parser hypothesis.
3. In a browser page served from the controlled origin, call `fetch(target, {credentials:'include'})` and inspect whether JavaScript receives the owned response body. Observe the actual `Origin`, Cookie and preflight requests. SameSite and browser restrictions can defeat a header-only candidate.
4. Repeat on a fresh owned session, compare against a nonallowed origin and record which exact data fields were readable. Stop at owned data proof. If the control origin is a subdomain takeover candidate, pass that independently to the takeover workflow; no takeover is implied by CORS trust.

## Browser proof shape

```html
<script>
fetch('https://api.example.test/api/me', {credentials: 'include'})
  .then(r => r.text())
  .then(body => document.querySelector('#result').textContent = body)
  .catch(err => document.querySelector('#result').textContent = String(err));
</script>
<pre id="result"></pre>
```

Use only owned test data; do not send the body to an external collector. The browser/traffic capture supplies the proof, not a curl `Origin` header.

## Verdict and handoff

**Lead:** origin reflection and credentials headers. **Confirmed:** a controlled external browser origin reads account-specific body using the owned user's cookies, reproducibly, while a nonallowed origin cannot. **Disproved for tested condition:** browser blocks or only public content is readable. **Unverified:** no browser/origin available. Preserve header pairs, browser console/body, request IDs, cookie policy and origin ownership. Route the confirmed data exposure to `finding-evidence`; keep CSRF state changes under `hunt-csrf`.
