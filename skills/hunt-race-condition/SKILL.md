---
name: hunt-race-condition
description: "Invoke for an in-scope one-time or limited-use action whose correctness depends on concurrent state updates, such as credit redemption, coupon use, quota, invitation or OTP consumption. Compare sequential controls with a minimal synchronized pair and verify the final state."
---

# hunt-race-condition: atomicity of state transitions

Receive a specific transition and invariant from `hunt-business-logic`, `hunt-auth-flow`, `bb-recon` or traffic. A race requires observed concurrent impact; multiple `200` responses alone are not proof. The Notion race note proposes Burp's parallel request group; the external skill discusses single-packet techniques. Those tools are conditional and **not** native ARTEX worker guarantees.

## Preconditions

Need scope permitting the chosen state-changing action, owned test objects, an expected one-use/limit rule, a way to inspect final state, and a cleanup/stop plan. Never race financial transfer, real purchase, external email/SMS, destructive action or another user's object without explicit program authorization. Choose request rate and concurrency from program rules and target behavior; start with two and stop on rate limits, instability or a sufficient proof.

## Procedure

1. Capture one valid request and its token/CSRF/session context. Record the pre-state and allowed maximum effect. Run sequentially twice on a fresh owned object: first should succeed and second should fail or be idempotent. If sequential duplicate already changes state twice, route to business logic instead.
2. Prepare two equivalent valid requests sharing the same once-only object, or two different requests that compete over an observed construction window. Keep headers and body identical except request IDs needed for evidence. Reset object state or create a new owned object for each attempt.
3. Send the minimal pair concurrently through a tool that actually supports synchronized release. Burp Repeater “Send group in parallel” is an operator option; a plain shell background `curl` pair is only a coarse concurrency check and a negative result does **not** disprove a narrow race. If only ARTEX worker tools are available, run the coarse check and mark precision limit. Do not describe it as an HTTP/2 single-packet attack.
4. Compare response IDs, statuses and body, then query the authoritative final state (balance, redemption count, entitlement, one-time token status). A duplicate response with one persisted effect is idempotency, not confirmed exploitation. Repeat on a fresh object only if the first trial indicates a real state effect.
5. Reduce to the smallest pair and record attempts/successes, timing method, target protocol, connection count and server rate-limit behavior. Restore any reversible state. Escalate to high-precision tooling only when the coarse check leaves a material hypothesis and the tool is available/authorized.

## Coarse worker recipe

For a lab or in-scope **reversible** test action, first create a task-private body/session file and use the platform's recording proxy. This example launches two requests at near the same time; it does not synchronize their final bytes:

```bash
for i in 1 2; do
  curl -sS -o "response-$i.txt" -w "%{http_code} %{time_total}\n" \
    'https://app.example.test/api/redeem-test-credit' \
    -H 'Content-Type: application/json' \
    -H 'Cookie: session=<owned-test-session>' \
    --data '{"code":"owned-once-only-test-code"}' &
done
wait
```

Keep secrets in task-private capture and remove scratch response files after extracting redacted evidence. Prefer recorded traffic IDs to reproducing credentials in a report.

## Verdict and handoff

**Lead:** simultaneous success-looking responses or inconsistent timing. **Confirmed:** at least two accepted transitions produce an authoritative state change beyond the one-use/limit invariant, with a sequential negative control and a fresh-object repeat. **Disproved for tested condition:** sequential or concurrent pair results in only one effect; do not generalize across protocols or timing primitives. **Unverified:** state cannot be inspected, tool cannot synchronize, or rate limit masks the result.

Preserve pre/post state, sequential and concurrent request/response IDs, trial denominator, timing method, object lifecycle and cleanup. Stop after the minimum confirmed effect. Hand root cause and evidence to `finding-evidence`; hand auth-specific effects to `hunt-auth-flow` for consequence validation. If a tool fails midway, do not treat the missing requests as executed trials.
