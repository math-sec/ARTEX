# Module 4: authenticated and browser-observed operations

Load when an approved test identity exists, when the CLI sees only a challenge or SPA shell, or when the endpoint list lacks actor/state context. Continue the native `api-recon` static/runtime procedure; this module consolidates its output for test selection. Do not create accounts, defeat a challenge, or use a browser capability that is not exposed to the ARTEX worker.

## Browser/CLI decision

1. Compare the same in-scope landing route using a normal recorded CLI request and a permitted controlled browser session. Keep status, final origin, response kind, and visible feature names. If both show the same content, continue the ordinary URL/JS phase. If the browser reveals features the CLI cannot reach, map only the browser-visible user workflow through bound browser/traffic tools. A WAF challenge is a coverage limitation, not evidence the routes do not exist.
2. Give one actor ownership of browser navigation/session state. Do not let parallel workers mutate one account or profile. Count browser requests in the same per-host budget used by the CLI. Stop when an unexpected out-of-scope origin, real-user data, rate limit, or account lock appears.
3. For each feature, record the UI action and the observed method, origin/path, request body type, response type, redirects, relevant role, state prerequisite and traffic ID. Include untriggered UI controls as `not_run`; a static JS route is `candidate` until exercised. For two authorized test identities, preserve separate A/B traces, including which actions are owner-only, shared or admin-like. Do not infer authorization from a hidden button alone.
4. Read in-scope product documentation and ordinary UI error/help text for explicit business restrictions: plan entitlement, role boundary, maximum object count, workflow order or ownership requirement. The user's Notion `Regarding to questions` calls these denial moments. Record the stated rule, actor/state, exact denial response and the operation that enforces it; then hand a bounded alternative-path hypothesis to `hunt-business-logic` or `hunt-idor`. A denial is a test lead, not proof that a bypass exists. Do not turn a UI-only limitation into a backend conclusion without testing the authorized operation.

## Operation matrix

Write task-private `recon/operations.tsv` (tab-separated), one row per distinct method + normalized route + API version + actor/state combination. To create an empty header with real tab separators without overwriting an existing checkpoint:

```bash
mkdir -p recon
python3 - <<'PY'
import csv
columns = ["feature", "method", "origin_path", "api_version", "actor_role",
           "state_prerequisite", "input_shape", "output_shape", "observed_effect",
           "expected_rule", "denial_evidence", "source_traffic", "confidence",
           "status", "next_hypothesis"]
with open("recon/operations.tsv", "x", newline="", encoding="utf-8") as handle:
    csv.writer(handle, delimiter="\t").writerow(columns)
PY
```

Use `observed` when recorded traffic demonstrates the operation, `inferred` for static/schema/history clues, and `unknown` when method or actor is not known. Do not put credentials, tokens, raw private response bodies or user identifiers in this shared matrix; keep sensitive captures in task-private ARTEX evidence. Record a capability only for the exact actor and state observed. Group duplicates by operation shape while retaining variant origins/versions and source references. Keep 401/403/405 operations as mapped surfaces with the actor that received them.

The matrix should include input and output boundaries that influence later tests: object IDs, owner/tenant fields, upload/download, search/filter, URL-fetch/webhook fields, auth callback, GraphQL resolver, WebSocket message, and workflow state transition. Include a feature's business intent, such as who should be able to read or change an object. Use a different row for old API versions, alternate content types and state-changing verbs when actually observed; absent variants are hypotheses, not negative results. OWASP API9's version/environment warning is a prioritization lead, not permission to probe a sibling environment.

## Conditional protocol handoff

- `api-recon` already handles chunks, declared source maps, routes and WebSocket clues. Reuse its output. Inspect service workers, server-rendered initial state and `postMessage` boundaries only when the current feature exposes them and the native output lacks the behavior; keep observations and hand browser effects to the matching specialized skill.
- A WebSocket URL is a surface lead. Preserve handshake, actor and message shape; authorization testing needs a separate controlled actor comparison. A gRPC endpoint or reflection clue needs a protocol-capable tool that ARTEX exposes and program permission; otherwise checkpoint as `blocked`, not tested-negative.
- If optional Katana is installed and the program allows crawling, its documented `-xhr`/`-cs`/`-srd` options may collect XHR method and bounded response evidence. Confirm local help/version, recording proxy and exact path scope. Do not run it merely to duplicate `api-recon` output. [Katana usage](https://docs.projectdiscovery.io/opensource/katana/usage).

## Handoff and failure handling

Prioritize rows with a protected action, cross-actor object, state transition, old API variant or sensitive output. Send the exact operation row and source traffic to `hunt-idor`, `hunt-auth-flow`, `hunt-business-logic`, `hunt-oauth`, `hunt-graphql` or another class skill. Mark a row `candidate`, `ready_for_test`, `partial`, `tested_negative` or `policy_excluded` with what was actually observed and the next action. An inaccessible account, missing browser or unstable state is `partial`. Do not classify an operation as safe because it was not exercised.
