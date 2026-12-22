# Evidence-led IDOR/BOLA variants

Load only after A→A1, B→B1, B→missing and B→A1 direct requests have been recorded. Apply one variant at a time to a disposable object, with a corresponding control. These are hypotheses from external `bb-authz`/`hunt-idor`, the Notion `Idor bypass` notes and ARTEX `api-security`; the source examples are not proof that a target behaves this way.

| Boundary | Variant to test | Required observation |
| --- | --- | --- |
| List scoping | `GET /items?userId=A` as B, compared to B's normal list | A-owned marker appears without a share; pagination/list filtering cannot be mistaken for object echo. |
| Compound tenant | Change `org_id`, `account_id`, `X-Tenant-ID` or equivalent observed header only | Protected data/action crosses tenant boundary; same value in UI/request is insufficient. |
| API version | Compare an observed `/v1/` and `/v2/` equivalent with same B/A1 pair | Older version actually serves/changes A1, not just a different status or schema. |
| Method | Use only methods documented or observed in client/API schema first; then a small permitted method set | Protected operation executes; OPTIONS/HEAD/405 alone do not prove a bypass. |
| Path normalization | Trailing slash, duplicate slash, case, semicolon or encoded segment when router/proxy evidence supports it | Request reaches same protected handler under B. Keep exact raw path in traffic. |
| Duplicate parameter | `user_id=B&user_id=A` versus reversed order; controlled test IDs only | Backend chooses unauthorized object, not just parses differently. |
| JSON shape | ID as scalar vs array/object, only if endpoint accepts the transport | Actual object selection or state change; validation error/500 is an indício. |
| Header trust | `X-Forwarded-*` or app-specific identity header only if architecture/source suggests it | Server authorization changes for A1; do not spray a copied list of hundreds of headers. |
| Lifecycle | Deleted/archived resource, invitation, export or report job | B receives protected data/action despite expected lifecycle permissions. |

For each variant record original and mutated request, actor/object ownership, relevant response fields, before/after state, negative control and traffic IDs. If a variant changes more than one factor, split it. Do not send a huge sequential-ID wordlist, scrape user data, or infer access control from predictable IDs alone.
