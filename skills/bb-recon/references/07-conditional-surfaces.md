# Module 6: conditional DNS, public-code, cloud and protocol surfaces

Load only when the program includes the corresponding wildcard, network range, code repository, cloud resource, mobile app or API operation. These branches consolidate useful leads from Notion OSINT/vhost notes, `BugBountySkills-main` RECON modules 01–04/07–14 and the external recon packages. They do not expand authorization. A related hostname, public repository, IP, bucket or package is a candidate until the program's scope or owner explicitly includes it.

## DNS wildcard and virtual hosts

For a wildcard domain, record a random nonexistent sibling DNS control before ranking discovered names. If that name resolves the same way as every candidate, classify DNS-only hits as wildcard-ambiguous until an HTTP/TLS/content distinction is observed. Preserve A/AAAA/CNAME/NS/TXT/MX/CAA answers that can explain routing or third-party services, but do not treat mail or TXT records as web targets. Keep passive source, resolver, TTL and time where available. `subfinder` can preserve provider attribution with JSONL `-oJ -cs` when actually installed; check local help and [official usage](https://docs.projectdiscovery.io/opensource/subfinder/usage), then map only names under the authorized wildcard. Never paste provider API keys into a skill or shared log.

Virtual-host hypotheses require both a **scoped network endpoint** and a host candidate tied to the program. A certificate SAN or shared CDN IP alone does not authorize Host-header probing on that IP. If both conditions hold and the program permits it, compare one candidate Host value, the known valid host and a random Host control over the same recorded request. A status/title change alone is a lead; confirm an actual distinct application/function before adding a live asset. Large resolver dictionaries, alterx/gotator/puredns loops and AXFR tests are conditional on wildcard/network authorization and a recorded DNS budget; do not make them the default phase.

## Public code, cloud and mobile clues

When an organization or repository is explicitly in the program's scope, search available public code indices for exact owned domains, package names and API base paths. Keep repository URL, commit/revision, file path and line as the clue origin. Distinguish public code that describes a route from a live route. Do not clone unrelated repositories, use a discovered credential, or copy secret values into `operations.tsv`/`leads.tsv`. A suspected secret is an evidence-handling lead for a specialized exposure check with minimal disclosure.

Cloud buckets, storage endpoints and vendor hostnames seen in code/DNS are ownership clues. Check the program's asset definition and provider before any active read/write. A related bucket name is not automatically in scope; an unauthenticated listing or writable resource requires its own authorized, proportional proof. Mobile package/API references are similarly conditional on mobile assets being named in scope; feed observed API base URLs into the ordinary scope gate and `api-recon` rather than assuming app-store metadata authorizes testing.

## API contract and version delta

For an in-scope OpenAPI/Swagger/Postman contract that the application actually serves or the program provides, record source URL/revision and extract method/path operations to the [operation matrix](05-authenticated-operations.md). A task-private OpenAPI JSON export can be normalized with the worker's `jq`:

```bash
jq -r '.paths | to_entries[] | .key as $path | .value | keys[] | select(test("^(get|post|put|patch|delete|head|options)$")) | "\($path)\t\(.)"' recon/openapi.json > recon/spec-operations.tsv
```

Compare two observed versions with sorted method/path rows and `comm`; retain changed security schemes, parameters and response fields separately because a path-only diff misses behavior. A version listed in a spec is `inferred` until the scoped service responds. Test an older or hidden operation only through the relevant class skill, with the actor/state and authorization from the actual program. A gRPC reflection clue or WebSocket URL is a protocol lead; if ARTEX has no bound compatible client or the program excludes that protocol, mark `partial` and preserve the evidence rather than claiming coverage.

The user's `Attack Paths in API Docs` note suggests tracing every documented operation that can return or mutate a particular sensitive field/object, including references across OpenAPI schemas. Record the target field, schema reference chain, operation method/path and auth requirement as a **candidate graph**; compare with runtime traffic and actor context before claiming reachability. The current offline merger does not resolve OpenAPI `$ref` graphs, so do not claim complete field-path coverage. A parser/fixture would be a separate implementation and evaluation decision.

When runtime traffic shows multiple methods on one resource shape, infer an unobserved method only as a hypothesis for the operation matrix. For example, observed reads and updates may suggest a delete operation, but do not send a state-changing verb merely to enumerate it. Check the scoped contract and product UI first, then hand a disposable-object test to the relevant class specialist if program rules allow it. This retains the useful API reverse-engineering idea without turning every REST convention into a live endpoint claim.

If the contract exposes an in-scope operation suitable for template-based testing, hand its exact observed method, path, auth context and source revision to native `api-recon`/`nuclei-scan` only when the program allows that scanner and the recording proxy can capture it. The user's API-scanning note shows a spec-driven route to tests, but its Docker/Burp and dynamic-auth setup is not present in ARTEX's worker. Keep unsupported authentication or body cases `partial`; a spec import is not evidence that each operation was exercised.

## Outputs

Append source-labelled candidates and decisions to the task frontier. For each branch, record `eligible`, `policy_excluded`, `not_applicable`, `partial` or `tested`, with reason, source path/traffic, request count, valid-response count and whether the asset was actually promoted to in-scope live. Hand exposure, takeover, protocol authorization or cloud-specific behavior to an approved specialist; recon alone does not report a vulnerability.
