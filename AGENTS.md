# ARTEX Prime: development instructions

ARTEX is a self-hosted, LLM-driven penetration-testing platform. This fork aims to discover and appropriately test more of an authorized attack surface and produce more **confirmed, deduplicated, relevant vulnerabilities**. Favor evidence, exploitability, and impact; keep lower-severity findings that enable a relevant chain. Extra agents, skills, scripts, findings, or code are not outcomes by themselves.

## Durable boundaries

- Preserve authorized scope, approval gates, evidence, recorded assets, facts, negative observations, and worker traces. Do not turn an untested direction into a negative conclusion or discard intermediate discoveries to simplify a flow. Follow `SECURITY.md` for authorized testing and private reporting.
- Every change must preserve existing expected behavior, accepted inputs, output formats, and information already produced. Add broader results without removing or replacing existing results or capabilities. Treat any lost result or changed input/output contract as a regression to fix before committing.
- Obtain the owner's approval before **any repository change**. Read-only investigation may prepare a proposal; no specialist approves changes on the owner's behalf.
- Commit approved changes directly to `main`. Do not create development branches or worktrees unless the owner explicitly requests one.
- If a requirement cannot be met, report the blocker and options. Never silently replace the requested goal with another feature, a helper script, or a narrower success criterion.
- Treat a claimed improvement as a hypothesis until compared with the unchanged baseline under recorded conditions. If no baseline exists, create one as the first experiment. Measure each stage separately: asset discovery -> surface discovery -> security-context retention -> attack-vector generation -> test selection -> execution and signal observation -> candidate generation -> verification -> reporting and evidence retention. Distinguish unverified, reproduced, confirmed, and disproved candidates. Record denominators, deduplication, evidence, runtime, and LLM/tool cost when available. One stochastic run is an observation, not proof of a general gain.
- Do not edit published database migrations; add a forward migration. Keep security, concurrency, and database changes focused and independently reviewable (`CONTRIBUTING.md`, `docs/ARCHITECTURE.md`).

## Diagnostic-first rule

A comparative advantage reported by another harness is a lead, not proof of an ARTEX capability gap. Before selecting a product change:

1. Validate the comparator's distinct findings, scope, confirmation standard, duplication, and material execution differences.
2. Localize the differential to the earliest supported stage of the funnel above.
3. Separate a confirmed outcome differential, a localized stage gap, and a hypothesized cause.
4. If traces cannot distinguish plausible stages or causes, propose bounded measurement or instrumentation before changing detection behavior.
5. Select the least invasive mechanism for the supported gap; do not default to adding agents, skills, tools, memory, or prompts.

Instrumentation to localize a gap is a valid experiment, but is not evidence of improved efficacy by itself.

## Work sequence

1. Establish what is known about the outcome differential and trace the relevant execution path. Localize the earliest supported funnel-stage gap before choosing a solution. When no concrete failure exists, begin with a bounded differential capability audit. An initial broad audit is acceptable; subsequent investigations should focus on the remaining decision-changing uncertainty. Independent, read-only questions may run in parallel.
2. State the original request, proposed behavior, affected files, primary and guardrail metrics, acceptance and rejection criteria, baseline, risks, and rollback. Obtain the owner's approval before editing.
3. Implement on `main` after approval. Assign one writer per file; do not have agents edit the same files concurrently.
4. Review the diff against the **original request and approved proposal**. Run focused tests, then the relevant verifier/CI checks. Compare product outcomes with the baseline when claiming efficacy.
5. Report changed files, evidence and test commands/results, baseline comparison, unmet requirements, and decisions still needed.

## Build and test

- Go version: `go.mod`. Run `go build ./...`, `go vet ./...`, and focused `go test` packages. `bash scripts/verify.sh --go-only` runs the local Go suite; PostgreSQL-dependent tests skip without `ARTEX_PG_DSN`, so a skip is not a pass.
- Web: Node 22 per `CONTRIBUTING.md`; run `bash scripts/verify.sh --web-only` (add `--full` for Biome and static build). The web suite is also in `web/package.json`.
- Python sidecar: `cd jepa_service && uv run --no-sync pytest` after installing its locked dependencies. Benchmark harness tests: `python3 -m unittest discover -s scripts/benchmark -p 'test_*.py' -v`.
- For changes spanning areas, run `bash scripts/verify.sh --keep-going` and the applicable CI jobs. See `.github/workflows/ci.yml`; use a PostgreSQL service for the full Go integration suite.

## Codex specialists and reporting

Use `.codex/agents/` only for bounded development work: strategist (proposal), researcher (read-only code and trace evidence), web security specialist (read-only comparison audit), implementer (approved change), reviewer (read-only diff audit). Delegate only independent questions or disjoint file ownership; the coordinator keeps product decisions and integration. These Codex roles are separate from ARTEX's runtime planner and workers. See `docs/codex-development.md` for the comparison protocol.

End each task with: **request and decision; files changed; validation with pass/fail/skip; measured outcome versus baseline if applicable; remaining risks or requirements; owner decisions needed**. Do not call the environment ready without checking that Codex loads these instructions and a small example workflow succeeds.
