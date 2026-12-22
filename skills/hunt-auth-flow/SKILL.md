---
name: hunt-auth-flow
description: "Invoke when an in-scope application has login, signup, MFA, recovery or account-verification steps. Trace pre/post-auth sessions and test skip, replay and factor-binding hypotheses with owned accounts and protected-action proof."
---

# hunt-auth-flow: authentication state transitions

Use for password/MFA/recovery/verification gates. `hunt-oauth` handles OAuth/OIDC protocol flow; `hunt-race-condition` handles synchronized state transitions; `hunt-idor` handles ownership once authenticated. The Notion `2FA Bypass Techniques` list supplies hypotheses, not confirmed bypasses. A modified browser response, status code or hidden UI element is only a lead until the **server** performs a protected action.

## Inputs

Need program scope, two owned accounts if cross-account binding is tested, real normal login and recovery flows, an endpoint whose response proves current identity and a protected action whose authorization can be checked. Label session states anonymous, password-complete/pre-MFA, MFA-complete, recovery and logged-out. Keep tokens/codes only in task-private capture; do not trigger OTP to unowned phone/email.

## Procedure

1. Record the normal state machine: signup → verify → login/password → MFA or recovery → protected action → logout. At each transition, record session identifier **hash**, cookie names/flags, whether the server rotates the session, and which protected action works. Use a fresh owned session for each variant.
2. **Skip gate:** with a real pre-MFA session, request `/api/me` or another observed protected endpoint directly. Repeat on a distinct sensitive endpoint. Compare body and current account identity with the normal post-MFA response and anonymous control. A SPA shell with `200` is not access.
3. **Bind factor:** submit one deliberately invalid code, empty/null only if accepted by the endpoint's schema, then a legitimate code. Compare resulting session and protected action. For a consumed code or backup code, attempt one replay in a **new** pre-MFA session; distinguish a TOTP still inside its normal time window from reuse of a single-use recovery code.
4. **Recovery and alternate entry:** after a password reset or SSO login performed entirely on owned accounts, check whether MFA enforcement/step-up matches the normal route. Test whether disabling MFA, changing recovery address or enrolling a weaker factor requires the expected authenticated step. Response manipulation in a proxy is useful only to locate client-side decisions; validate by calling a server endpoint with the supposedly upgraded session.
5. **Session lifecycle:** test old session after logout and, where user expectations/program rules warrant, after password change. Preserve the original token in task-private capture even if the cookie jar is overwritten. Confirmation requires an identity-bearing protected response from the **old** token. An unchanged pre/post-login cookie value is a fixation lead until attacker control and post-login reuse are shown.
6. For a promising rate-limit/oracle pattern, use a small bounded sample of invalid attempts and one legitimate control to distinguish lockout, per-account throttling and generic error. Do not enumerate the full OTP space or use distributed IP/header rotation. If two requests must coincide, pass the exact transition to `hunt-race-condition`.

## Example controlled check

Use recorded traffic IDs; the worker has `curl` and `jq`. With a task-private pre-MFA cookie from an owned login:

```bash
curl -sS -i 'https://app.example.test/api/me' \
  -H 'Cookie: session=<owned-pre-mfa-session>'
```

Compare it with anonymous and post-MFA captures **by identity and privileged action**, not status alone. Never print real session values into shared notes; record hashes and capture references.

## Verdict, evidence and handoff

**Lead:** UI bypass, 200 SPA shell, different OTP error, retained cookie value or missing rate limit in a tiny sample. **Confirmed:** fresh owned flow obtains a server-recognized post-gate session or executes the protected action without satisfying the required factor, or a revoked old session still yields identity-bearing protected data. **Disproved for tested path:** the server rejects the action and preserves the expected state. **Unverified:** ambiguous code lifetime, cached response, unavailable protected action or incomplete flow.

Preserve anonymized state transition table, request/response IDs, account labels, code lifetime/replay context, protected action and negative controls. Stop at first proportionate proof or lockout/rate limit. Route OAuth-specific binding to `hunt-oauth`, ownership to `hunt-idor`, concurrent factor use to `hunt-race-condition`, and final confirmed evidence to `finding-evidence`.
