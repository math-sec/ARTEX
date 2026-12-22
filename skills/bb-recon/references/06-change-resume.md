# Module 5: change detection and resumable frontier

Load at a checkpoint, after interruption, or when revisiting the same authorized scope. This module adapts the useful lead lifecycle and change-monitoring ideas found in external GitHub skills without installing their helpers, updating tools, or storing keys in shell configuration.

## Snapshot and comparison

Retain task-private snapshots of exact allowed scope, exclusions, tool versions/configuration, identities/roles, date, budgets, source files/hashes, `stats.json`, normalized frontier files and `operations.tsv`. Separate passive observations from active validated ones. A later run may use a changed source set or permissions; record those differences before interpreting a delta.

For two already normalized, **same-scope** query-free URL lists, a simple offline comparison is:

```bash
LC_ALL=C sort -u recon/previous/endpoints_master.txt > recon/previous/endpoints.sorted
LC_ALL=C sort -u recon/current/endpoints_master.txt > recon/current/endpoints.sorted
comm -13 recon/previous/endpoints.sorted recon/current/endpoints.sorted > recon/new-url-candidates.txt
```

This yields candidates, not newly live routes. Compare asset, route, bundle/source-map and operation changes separately. A new JS filename, API version or public document is worth targeted revalidation; a removed item may reflect crawl variance, account state, WAF, source failure or genuine removal. Preserve both sides and denominators. Do not delete a previously confirmed or negative observation merely because it was absent in one later scan.

## Lead lifecycle and interruption record

For each prioritized lead, keep `lead_id`, source hash/line or traffic ID, scope decision, feature/operation row, hypothesis, actor/state prerequisite, last evidence, test status, failed tools, next exact validation step and owner. Use ARTEX `record_fact`/`record_coverage` where bound and a task-private `recon/leads.tsv` checkpoint for local work. Statuses: `candidate`, `ready_for_test`, `partial`, `reproduced`, `confirmed`, `tested_negative`, `policy_excluded`, `not_applicable`. `tested_negative` must name the variant and controls exercised; `partial` keeps the untested direction open. A low-severity lead that may enable a chain stays available.

At resume, re-read current program rules and verify the same scope/identity before any request. Start with `partial` leads whose prerequisites now exist, then changed high-value operations, then remaining candidates. Continue the original request budget and check for concurrent work to avoid duplicate traffic. Stop and checkpoint again if the tool, proxy, account or target health changes. A report still requires the specialized skill's confirmation and ARTEX `finding-evidence`.
