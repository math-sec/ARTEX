---
name: hunt-graphql
description: "Invoke when an in-scope GraphQL endpoint or operation is observed. Map schema and operation coverage, compare field and mutation authorization across owned roles, and verify actual data or state impact."
---

# hunt-graphql: field, object and mutation boundaries

Continue `bb-recon` and existing `api-recon`; reuse `api-security` and `diff_identity`. The Notion GraphQL note gives an endpoint clue (`GET query missing`) and a schema-visualization workflow. Its claim that introspection alone is “critical” is not accepted: schema visibility is a lead until protected data or action is exposed.

## Inputs

Need in-scope endpoint, captured normal query/mutation, role/tenant labels for two owned accounts, schema if legitimately available, and a protected field or operation to compare. Do not use introspection against an out-of-scope IdP or hosted third party. Do not run unbounded depth, alias or batch amplification.

## Procedure

1. Confirm endpoint with an observed application request or a minimal `{ __typename }` query. Record whether GET/POST, JSON body, persisted-query ID or CSRF protection is used. A GraphQL-looking error alone is not proof of a reachable application API.
2. If allowed, request a small introspection slice (`__schema { queryType { name } mutationType { name } }`) and inventory operation names. If disabled, extract operations from recorded JS/traffic and observed error suggestions without brute-forcing the schema. Use the Notion Voyager method only for a schema already obtained in scope; keep downloaded schema task-private.
3. Prioritize object IDs, global `node(id:)`, tenant membership, permission/role mutations and fields containing contact, billing or secrets. For each operation, record its required auth/role, object owner, expected result and equivalent REST endpoint if present.
4. Replay one unchanged query as A and B, then substitute **an object owned by the other controlled account**. Use `diff_identity` for response comparison, but inspect data and mutation side effects: `errors: []`, `data: null`, or a `200` are not verdicts. For field-level checks, ask for the same field in both accounts on the same owned object and compare the server's authorization behavior.
5. Test a specific mutation with low privilege against a disposable object, then query authoritative state from both GraphQL and REST. For overlapping APIs, test revoke → query/mutation → recheck only on owned objects. If a state-window/concurrency effect is suspected, hand to `hunt-race-condition`.
6. For resolver arguments that point to URLs, files or filters, route to `hunt-ssrf`, future traversal, or `hunt-sqli`; keep GraphQL context and exact variable path. Stop on a material proof, rate limiting or unintended cross-tenant data. Do not collect more data than needed.

## Worker command

```bash
curl -sS 'https://api.example.test/graphql' \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <owned-test-token>' \
  --data '{"query":"query($id:ID!){node(id:$id){id __typename}}","variables":{"id":"<owned-object-id>"}}' | jq .
```

Repeat with a second **owned** ID and role; preserve proxy traffic IDs. Do not include token literals in evidence or memory. The worker's `curl`/`jq` are available; InQL/Voyager/Clairvoyance are not guaranteed ARTEX tools.

## Verdict and output

**Lead:** introspection, suggestions, endpoint exposure, differing error shape or global ID. **Confirmed:** unauthorized role/tenant retrieves a protected field or persists a forbidden mutation on owned control objects, reproduced with fresh accounts and normal/negative controls. **Disproved for tested operation:** correct access enforcement; do not generalize to the whole schema. **Unverified:** state cannot be inspected, operation is cached, or permissions unclear.

Save operation and variable names, role/object matrix, exact request/response IDs, response field path, final state and coverage denominators. Hand BOLA to `hunt-idor`, protocol context to `api-security`, and verified proof to `finding-evidence`. Preserve partial discoveries when tools fail or introspection is disabled.
