---
name: hunt-jwt-crypto
description: "Invoke when an in-scope API uses a JWT for authentication or authorization and a protected action is available. Test signature and claim validation with controlled tokens/accounts, including unsigned and wrong-audience negatives, and verify server-side privilege effect."
---

# hunt-jwt-crypto: token validation proof

Use after `hunt-auth-flow` or `hunt-oauth` identifies a real JWT at a protected endpoint. The Notion JWT notes suggest `alg:none`, weak HS secrets and `jwt_tool`; the external `hunt-jwt-crypto` adds key-confusion and header-key-source hypotheses. These are conditional on the token's real algorithm/key model. A decoded JWT is not proof of a vulnerability, and an edited claim without a valid protected-action effect is not privilege escalation.

## Inputs and setup

Need two owned accounts/roles, a legitimately issued JWT kept task-private, the endpoint that uses it, expected issuer/audience/expiry, and one protected action/object with readable outcome. Confirm token location (Bearer, cookie or other) and whether it is an access token or ID token; do not assume an ID token should authorize an API. Never paste a real token or signing secret into shared notes.

## Procedure

1. Decode **locally** without treating contents as trustworthy. Record header `alg`, `kid`, `jku`/`jwk` presence and relevant claim names (`iss`, `aud`, `sub`, role, tenant, `exp`) as metadata only. Establish baseline: valid A token gets A's owned protected resource, anonymous/no-token fails, valid B token gets B's.
2. Make one mutation at a time, preserving the real payload shape: change `sub`/role to a second **owned** account while keeping the original signature; test wrong audience/issuer/expiry if a correctly signed controlled token can be obtained. These are negative controls and may show validation boundaries, not forging.
3. For unsigned-token acceptance, create a token with `alg:none`, edited owned-account claim and empty signature, and call the same protected endpoint. `scripts/jwt_none.py` can generate the test token from a task-private file without printing the original token; use it only when the endpoint's rules permit this validation test. Compare the server's **identity-bearing body or protected action**, not status alone.
4. If the original token uses asymmetric signing and a trusted public key is available, key-confusion testing needs a correct implementation of that algorithm and key format. `jwt_tool` is conditional, not worker-guaranteed. Header-controlled `kid`/`jku`/`jwk` tests require evidence the verifier uses that source; do not direct it to arbitrary files or remote hosts by default. For `jku`, the ARTEX exact callback policy and scope apply.
5. If HS signing is used, an offline dictionary check of an owned token may be considered if the program allows it and a tool is available; do not run massive cracking by default. A recovered key is task-private. Confirm by issuing a forged token for B's **owned** resource and observing server-side authorization; stop after proof. Never aim at real admin accounts or delete users.

## Local helper

```bash
python3 "${SKILL_DIR}/scripts/jwt_none.py" \
  --input task-private/owned-jwt.txt \
  --output task-private/unsigned-owned-test.jwt \
  --claim sub=owned-account-b
```

The helper only prepares a candidate; ARTEX worker execution requires this skill to be packaged in the worker image. A runtime-uploaded skill may not make its script visible to sandboxed Bash. Keep output file permission restricted and do not print it in logs. Continue with the task's recorded HTTP tool/proxy.

## Verdict, evidence and handoff

**Lead:** JWT header indicates a relevant algorithm/key source or an edited token receives a generic `200`. **Confirmed:** a token with invalid signature or attacker-controlled signing material is accepted for a protected identity/action outside its legitimate claims, reproduced with owned A/B controls. **Disproved for tested variant:** server rejects the altered token or protected action. **Unverified:** identity/action not observable, signing context unavailable or tool absent.

Preserve redacted claim/header diffs, hash of original/mutated token, exact request/response IDs, owned account/object matrix and protected outcome. Do not store tokens/secrets in the proposal or shared memory. Hand token-flow binding to `hunt-oauth`, object ownership to `hunt-idor`, and confirmed proof to `finding-evidence`.
