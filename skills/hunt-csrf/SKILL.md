---
name: hunt-csrf
description: "Invoke for an in-scope state-changing browser action that might accept a cross-origin request using the user's cookies. Test method/content-type and token binding, then prove real browser delivery and controlled state change."
---

# hunt-csrf: browser-deliverable state change

Start from an observed owned-account action; `hunt-auth-flow` handles login/MFA gates, `hunt-oauth` handles OAuth `state`, and `finding-evidence` handles final report. The Notion note suggests changing a POST/PUT/DELETE action to GET with parameters in the URL. Retain that as a branch, but never invite another user to click a proof link. The external `hunt-csrf` contains useful token/content-type hypotheses, yet a forged `Origin` in curl does **not** prove a browser can deliver the request.

## Preconditions

Need scope allowing the action, an owned account/session, a reversible state change (e.g. profile display name), the normal request, a second owned browser context or authorized local lab for cross-origin delivery, and a way to read final state. Do not test transfers, account lockout, deletion, real email/SMS or other users' accounts without explicit authorization.

## Procedure

1. Capture the normal browser action and its server-side state. Record method, content type, cookies (`SameSite`, `Secure`), token field/header, `Origin`/`Referer` handling, custom headers and whether the endpoint redirects.
2. Check the Notion method-change branch: if the action is POST/PUT/DELETE, send one GET with the same functional parameters in the query on an owned disposable state. Confirm whether the server actually changed state; a `200` GET page is not enough. If it works, a logged-in browser navigation is the delivery control, not a remote victim.
3. For the original method, compare normal token, omitted/empty token and a token from a second owned session. Test form-deliverable content types (`application/x-www-form-urlencoded`, `multipart/form-data`, `text/plain`) only when the target parses them. A JSON-only endpoint that requires a custom header may block cross-origin form delivery; document this rather than forcing headers with curl.
4. Build a minimal local/authorized cross-origin HTML proof using a form or navigation. Open it in a browser already logged into the owned account. Observe actual request headers/cookie delivery and the resulting server state. A raw HTTP client can explore server checks but cannot establish browser feasibility, especially with SameSite, CORS, preflight or cookie partitioning.
5. Repeat on a fresh reversible value; compare a cross-origin negative control or protection enabled path. Stop at one sufficient state change and restore original owned data.

## Minimal proof shape

Use this only after mapping exact observed fields and on a reversible owned profile endpoint:

```html
<form action="https://app.example.test/profile" method="POST">
  <input name="display_name" value="csrf-owned-canary">
</form>
<script>document.forms[0].submit()</script>
```

Host it on a separate authorized origin or local lab. If the browser does not send the session cookie, the raw curl acceptance is insufficient. Do not include session tokens in the proof page.

## Verdict, evidence and handoff

**Lead:** absent token, permissive server response, weak `SameSite` attribute or accepted forged headers. **Confirmed:** a real cross-origin browser request carries the owned user's authorization and changes a protected server state that the owner did not initiate through the app, repeated with controls. **Disproved for tested action:** browser cannot deliver authorized request or server rejects it. **Unverified:** browser/origin unavailable or state not observable.

Keep normal/variant/browser request IDs, cookie/header behavior, proof HTML, pre/post state and restoration. Stop on rate limit, unexpected side effect or sufficient proof. Route OAuth callback binding to `hunt-oauth` and report only the observed impact via `finding-evidence`.
