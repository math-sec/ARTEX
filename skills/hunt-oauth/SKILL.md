---
name: hunt-oauth
description: "Invoke when an in-scope application uses OAuth 2.0 or OIDC authorization, callback, account linking, token exchange or refresh. Map the full flow with controlled clients/accounts and test redirect, state, nonce, PKCE, audience and token binding one condition at a time."
---

# hunt-oauth: authorization flow and token binding

Continue `bb-recon`/`api-recon` on an observed OAuth/OIDC integration. This skill specializes `api-security`; use `finding-evidence` for reports. Do not infer takeover from a public discovery document, `client_id` in JS, an open redirect, or a changed authorization error. The user’s `Reconsh` backlog identifies OAuth/SSO/JWT as a missing deep phase; the detailed method here comes primarily from the external `hunt-oauth` and ARTEX's existing security contract, with each step rechecked for controlled proof.

## Inputs and setup

Need exact in-scope app and identity-provider endpoints, program rules for IdP testing, a test client if permitted, two controlled accounts/sessions, registered redirect URIs, task traffic capture, and a way to verify account identity/permissions after callback. If the IdP is third-party or out of scope, observe only the app-side flow and stop before active IdP variation. Protect authorization codes, tokens, `state`, nonce and verifier in task-private capture; do not paste them in chat or memory.

## Procedure

1. Read only the in-scope `/.well-known/openid-configuration` or `/.well-known/oauth-authorization-server` if present; record issuer, authorization/token/JWKS endpoints and client/flow actually used. A metadata endpoint is a map, not a vulnerability. Capture a normal login/linking flow end to end: authorization request → IdP → callback → token/session → protected app action. Record `client_id`, redirect URI, response type, scope, `state`, nonce and PKCE method/presence without storing secret values in review notes.
2. Establish baseline for A and B separately. After login/linking, ask the app who the current user is and what protected operation is allowed. Distinguish OAuth login, account linking, delegated API authorization and client credentials; their impact criteria differ.
3. Test one binding at a time on owned accounts/clients: missing/wrong/reused `state` across A/B browser sessions; nonce replay for OIDC; changed or absent `code_verifier` for a controlled authorization code; code reuse; refresh-token rotation; mismatched client/audience; and a redirect URI outside the registered value only where the program allows that destination. Never send a real user's code to an attacker domain. Use a controlled callback endpoint and validate where the code/token actually arrives.
4. For redirect URI parsing, begin with exact-match negative control. Then use a small evidence-led set: path suffix, case/encoding, duplicate `redirect_uri` parameter or an observed in-scope open redirect. Compare the IdP's authorization decision **and** the final browser navigation/code delivery. An open redirect elsewhere on the app is a chain lead until a real authorization code/token crosses the boundary under a controlled flow.
5. For token acceptance, use only tokens issued to owned test accounts/clients. Compare valid token, wrong audience/issuer, expired token and a separately signed invalid token where permitted. A JWT decode showing `scope=admin` is not privilege escalation; demonstrate a protected app/API action performed by the wrong token. Keep JWT cryptographic tampering in a separately scoped JWT skill if needed; this skill tests flow binding.
6. Repeat the winning variant with a fresh authorization attempt and independent browser session. Check normal IdP behavior, app-side session fixation, cached callback, preexisting account link and consent. Restore test account linkage if possible; do not expand to real identities. Deduplicate by missing binding/validation cause and record exact prerequisites.

## Commands and observations

The worker has `curl` and `jq`; use the task recording proxy and stay on the in-scope origin. This discovery command returns endpoints without showing tokens:

```bash
curl -sS 'https://id.example.test/.well-known/openid-configuration' \
  | jq '{issuer,authorization_endpoint,token_endpoint,jwks_uri,response_types_supported,code_challenge_methods_supported}'
```

Do not run it if `id.example.test` is an out-of-scope IdP. Use ARTEX HTTP/browser tools for callback tests so redirects and sessions are captured. Do not craft an authorization URL from guessed values when the app already emits one; mutate a captured, owned flow and record the exact change.

## Classification and handoff

- **Indício:** permissive-looking metadata, client ID/secret-looking string, redirect error difference, missing visible `state`, or reusable code claim without protected effect.
- **Reproduced:** controlled code/token/session crosses the expected client/session binding or a mismatched token is accepted, with repeatable observation but impact still under review.
- **Confirmed:** an owned attacker flow demonstrably links/logs into the wrong controlled account, delivers a code/token to a nonregistered controlled destination, or performs a protected action with a token that should fail, with full traffic and actor/issuer/client context.
- **Disproved for tested variant:** exact validator rejects the specific URI/state/nonce/verifier/audience variation; other clients/flows remain unknown.
- **Inconclusive:** IdP out of scope, missing controlled client, browser session ambiguity, token redaction preventing comparison or one-shot code expiry; preserve candidate without negative conclusion.

Use `record_fact` for candidates and bounded negatives, `record_coverage` when available and `report_finding` only after `finding-evidence` confirmation. Handoff object/resource effects to `hunt-idor`, reset/MFA bypass to a dedicated authentication-flow skill, and open redirect to its own class if independently reportable. Stop on third-party IdP action, real-user identity, out-of-scope redirect, token leakage, rate limit or policy uncertainty.
