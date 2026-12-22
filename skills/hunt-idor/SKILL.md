---
name: hunt-idor
description: "Invoke when an authorized web/API operation references a user, object, document, tenant, or organization ID and ownership or role enforcement is uncertain. Test controlled cross-actor read/write boundaries, variants and chains with captured traffic and actual state proof."
---

# hunt-idor: controlled object authorization

Use after `bb-recon` or `api-recon` identifies an operation and object reference. This skill deepens `api-security` authorization testing; it does not replace it. Load [variant matrix](references/variants.md) only after the baseline two-account check. `finding-evidence` governs reporting. A different token, HTTP 200, object echo, guessed ID or `diff_identity` output alone does not prove IDOR.

## Inputs and setup

- Confirm program scope, excluded actions, traffic budget and whether you can create two test accounts and disposable resources. Use A as owner and B as non-owner; use separate tenants/roles when those boundaries matter. Never use a real third-party object as the positive control.
- Capture exact operation (method, path, query, headers, body), A-owned and B-owned object IDs, expected permissions, initial state, task traffic IDs, and a cleanup path. If actor B legitimately shares the object, choose a different pair; do not call a permitted share an IDOR.
- Classify identifier location: path, query, JSON property, form, GraphQL variable, custom tenant header, cookie or compound ID. Include list/filter/export operations, not only `/items/{id}`. Source each candidate from recorded traffic, JS/API schema, response link, or a known test object. The user's Notion case of changing an incident's state through a `seq` form field shows why write-side effects must be checked separately from status.

## Procedure: actor × object × action

1. Create two same-role resources, `A1` owned by A and `B1` owned by B. Record current visibility and state. For a role boundary, add an authorized admin test account only if the program allows it.
2. Capture these control requests with the same operation and resource state: A→A1 (allowed), B→B1 (allowed), B→missing/random ID (denied/absent), and B→A1 (candidate). For unauthenticated access, add anon→A1 if allowed. Change only session/ID in a comparison pair; keep method, body and noncredential headers identical. If the operation has side effects, use separate disposable objects for each variant.
3. If `diff_identity` is bound, call it with `baseline_id` and `comparison_id` from already-recorded exchanges. It reports status/body equality and changed JSON paths, but sends no request and does not prove distinct users, ownership or impact. Inspect the underlying captured requests/responses and permission context. If capture was truncated or rewritten, record that limitation and reproduce through a complete path.
4. For a read, verify the response contains A1's controlled marker or protected field, not a generic shell, cached body or echoed ID. For a write, inspect A1's state again under A (prefer fresh session) and show a controlled mutation that B was not entitled to make. Restore it. For delete, invite, payment or other irreversible actions, use a lab or explicit disposable fixture; do not execute on production objects.
5. If the direct swap is denied, test *one evidence-led variation at a time* from [variants.md](references/variants.md): alternate ID placement, list filter, tenant header, API version, path normalization, duplicate key, array/object shape or method. Hold actor and owned object fixed, compare with a corresponding missing-ID/control. A 401→200 only matters if the protected handler returns data or changes state.
6. Repeat the winning condition with a fresh A-owned object and B session. Check inherited roles, public links, shared tenant, object lifecycle, cache, ID collision and asynchronous processing. Deduplicate by root authorization check, list sibling operations affected, and record untested siblings for continuation. A read-side IDOR can supply a controlled ID for a write-side test; prove each link before claiming a chain.

## Concrete replay pattern

Prefer ARTEX's bound HTTP tool so traffic is recorded and secrets are handled by the task vault. If using Bash, keep the recording proxy and CA, avoid writing tokens into local files, and pass only test-account credentials. The following is a template for one harmless GET, not a command to run without the task's scope and credentials:

```bash
curl -sS -D recon/owner.headers -o recon/owner.body \
  -H "Authorization: Bearer ${A_TEST_TOKEN}" \
  "${BASE_URL}/api/items/${A_OWNED_ID}"
curl -sS -D recon/cross.headers -o recon/cross.body \
  -H "Authorization: Bearer ${B_TEST_TOKEN}" \
  "${BASE_URL}/api/items/${A_OWNED_ID}"
```

Record resulting traffic IDs, not secrets. Do not pipe response bodies containing private data into chat. For an approved mass check after a controlled positive, a bounded file of **known A-owned disposable IDs** may be replayed by B with `ffuf` using task-chosen `RATE`, `THREADS` and `DURATION`, the recording proxy, and JSON output. The output is candidate coverage; confirm representative effects manually. Do not generate arbitrary ±500 ID sweeps from a single observed ID as the default.

## Outcome and handoff

- **Indício:** cross-actor status/length difference, reflected marker or ID, changed error, route/version discrepancy, or `diff_identity` delta without verified protected effect.
- **Reproduced:** B consistently reads A1's controlled nonpublic marker or changes A1's state with controls, but the permission contract or root cause still needs independent review.
- **Confirmed:** B has no legitimate access to A1, the unauthorized read/action is independently reproduced on a fresh object/session with before/after or protected-data proof, and request/response traffic plus impact are bound to the finding.
- **Disproved for the tested pair:** B is denied or sees only public/shared data under the exact operation/variant; preserve other operations, versions and actors as unknown.
- **Inconclusive:** actor ownership unknown, partial capture, inability to inspect state, cache ambiguity, or tool failure; checkpoint instead of claiming a negative.

Use `record_fact` for sourced candidates, controls, bounded negatives and unresolved variants; `record_coverage` when available; `report_finding` only after the confirmation bar and `finding-evidence` review. Handoff property-write differences to a parameter/mass-assignment skill, token/role transitions to authentication skill, GraphQL field behavior to GraphQL skill, and upload/file ownership to that specialized skill. Preserve the actor×object×action matrix, traffic IDs, before/after proof and limitations. Stop on third-party data, unexpected bulk response, irreversible effect, rate limits, service errors or scope uncertainty.
