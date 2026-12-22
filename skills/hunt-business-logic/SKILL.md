---
name: hunt-business-logic
description: "Invoke for in-scope checkout, credits, referrals, subscriptions, verification and entitlement flows where the server may accept an invalid state transition or client-controlled value. Model the state machine and prove a bounded effect on owned accounts."
---

# hunt-business-logic: state and value invariants

Start from `bb-recon` or observed application traffic. This skill specializes the existing ARTEX `api-security` workflow; use `hunt-idor` when the key invariant is ownership and `hunt-race-condition` when concurrency is required. Do not classify a displayed price or a `200` response as financial impact without checking the server-side order, balance or entitlement state.

## Inputs

Obtain the program's scope and prohibited actions, a captured normal flow, two owned accounts when roles interact, a reversible test item or sandbox transaction, and the rule the workflow claims to enforce. Map who owns each object and who pays/receives each value. Do not trigger real payment, shipment, refund, email/SMS to another person, or nonreversible account state without specific authorization.

## Procedure

1. Trace the **whole** operation: create → review → commit → callback/webhook → fulfillment → cancel/refund/reversal. For each step record actor, server response, visible persisted state and authoritative backend state if observable. The Notion referral example shows why a refund/reversal belongs in the model: earning a credit is expected; retaining it after a valid reversal may be the flaw.
2. Write one invariant before testing: e.g. `credit <= paid eligible referral`, `order total = server catalog price × quantity`, `verified feature requires verified owner`, or `cancelled subscription cannot retain paid entitlement`. Record a normal positive and an invalid negative control.
3. Compare captured client fields with server-owned values. For an owned, nonfinancial sandbox order, vary one field at a time: `amount`, `currency`, `unit_price`, `quantity`, `product_id`, `discount`, `status`, or entitlement flag. Test whether the authoritative final state changes, not merely whether the API echoes the input. Keep quantities small and avoid negative or enormous values on live services unless rules explicitly allow stress testing.
4. Test sequence changes using controlled accounts: omit a step, repeat a consumed step, reverse order, cancel after award, or replay a callback only if it is a callback you legitimately control and the program permits it. A third-party payment webhook is outside scope unless explicitly included; never fabricate a provider signature or alter a real transaction.
5. When a candidate appears, reconstruct a fresh baseline and repeat only the smallest successful variation. Compare the final state of both owned accounts and audit logs/UI where available. If the result requires concurrent requests, hand the captured transition and invariant to `hunt-race-condition`.

## Practical capture

Use ARTEX recorded HTTP traffic and `curl` in the worker for a **single** controlled variation; replace placeholders with task-private values and retain the proxy/traffic IDs. Example of a local sandbox-only field test:

```bash
curl -sS -i 'https://app.example.test/api/cart/quote' \
  -H 'Content-Type: application/json' \
  -H 'Cookie: session=<owned-test-session>' \
  --data '{"item_id":"owned-test-item","quantity":1,"unit_price":1}'
```

Compare it with an unmodified quote and then inspect the created **test** order; no checkout or fulfillment is implied by the response. JS search such as `rg -n -i 'price|amount|credit|coupon|verified|entitlement' assets/*.js` helps locate field names, but client code is only a lead.

## Verdict, evidence and handoff

**Lead:** client-controlled field, missing step, unverified state or unusual response without persisted unauthorized effect. **Confirmed:** fresh controlled execution violates the prewritten invariant and the authoritative state/privilege changes, with normal/negative controls ruling out expected policy. **Disproved:** the authoritative state enforces the invariant or the apparent response is display-only. If final state cannot be observed, say “unverified” and preserve the trace.

Keep initial/final state snapshots, each request/response ID, actor/account labels, invariant, timestamps and the minimal mutation; redact session secrets and unrelated data. Stop at the first proof of material impact. Send deduplicated root cause and evidence to `finding-evidence`, or the specific ownership/race skill when that is the true mechanism. On ambiguous async settlement, wait only within the permitted observation window and mark pending rather than calling it confirmed.
