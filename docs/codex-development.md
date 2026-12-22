# Developing ARTEX Prime with Codex

This is the working sequence behind `AGENTS.md`. Codex specialists here help **develop** ARTEX; they are not ARTEX runtime agents. Creating one is not evidence that ARTEX detects more vulnerabilities.

## One change at a time

1. **Investigate.** Follow the diagnostic path: validated differential → localized stage → competing causes → falsification experiment → solution. Give `artex_researcher` a focused code/trace question; use `artex_web_security` for an independent outcome audit when useful. If no concrete failure exists, begin with a bounded audit, then narrow to the remaining uncertainty. Parallelize only independent read-only questions.
2. **Propose.** Use `artex_strategist` when the objective or affected behavior is not yet clear. Write down the user's original goal, expected improvement, behavior to preserve, touched files, primary and guardrail metrics, acceptance and rejection criteria, comparison case, risks, cost, and rollback. Follow the approval gates in `AGENTS.md`. Owner approval is required before any repository edit, including experiments, and before adopting product behavior or structural changes or modifying authorization, evidence, data-handling, or other security controls.
3. **Implement.** After approval, use `artex_implementer` for one bounded change on `main` and commit there. Do not create a branch or worktree unless the owner explicitly requests one. Give each writer exclusive file ownership. Record any unmet criterion instead of changing the objective. Preserve the previous inputs, outputs, behavior, and information; treat losses as regressions.
4. **Review and validate.** `artex_reviewer` reads the original request, decision, and diff independently. Run focused tests, the applicable `scripts/verify.sh` path, and CI. Recheck findings and evidence paths when they are touched. A PostgreSQL-dependent skip or an unrun benchmark must be reported as such.
5. **Compare and report.** Record the baseline and candidate results, exact environment, test outcomes, unexpected behavior, and remaining requirements. The owner decides whether to adopt a product change. For prompt/skill optimization, also follow the stricter adoption contract in `RSI.md`.

Analysis and review roles have no authority to edit, and their instructions say so. Codex custom agent files do **not** create a separate read-only sandbox; the parent session controls permissions. When strict enforcement is needed, run read-only investigation/review in a read-only session, and inspect the working-tree diff afterward. [Codex subagent configuration](https://developers.openai.com/codex/subagents) describes this limit.

## Minimal comparison protocol

Run unchanged ARTEX and the candidate against the same target snapshot, scope, accounts, model/profile, tool availability, concurrency, time/token limits, and task wording; record any difference that cannot be held fixed. Save version/commit, configuration, task outcome, asset and endpoint inventory, attempted surfaces, confirmed findings with severity and evidence, unverified candidates, runtime, tokens, and tool/LLM cost. Keep per-run raw results and a short human audit of unmatched findings.

Compare the **distinct relevant surface discovered and actually tested**, then confirmed findings, evidence completeness, unresolved candidates, disproved false positives, and total cost/time. Count confirmed findings by deduplicated root cause and affected surface; report severity and retain lower-severity findings that enable a relevant chain. A reproduced candidate repeats an observed symptom; confirmation additionally requires evidence supporting exploitability and impact. Report cost per confirmed finding only alongside absolute counts and cost, since the ratio is undefined when there are none. Report denominators and per-case results. Repeat a case when outcomes vary; do not turn a single run into a general claim. Existing `scripts/benchmark/` and `docs/XBOW_BENCHMARK.md` are starting points, not an assumed baseline for this fork. Preserve the current product's notes, facts, negative observations, and traces so the candidate cannot appear better by losing context.

For comparisons, restore or isolate target state between runs, hold conditions fixed except for the declared change and dependencies, and record residual differences. Use equal budgets to assess efficiency; if budgets differ, report both outcomes and cost. Where practical, include known-vulnerable and patched controls, held-out cases, and human review of unmatched findings. Keep raw results and private target data within the authorized environment.

## Priorities for measurement infrastructure

| Priority | Next step | Benefit | Effort / cost |
| --- | --- | --- | --- |
| 1 | Pin a small set of authorized lab cases and save baseline outputs for current ARTEX. | Gives comparisons a stable target and exposes surface gaps before implementation. | Low setup; each live run consumes time and LLM/tool budget. |
| 2 | Add a regression fixture for each demonstrated miss or false positive, including the expected note/evidence path. | Prevents a fix from losing discoveries or making unsupported claims. | Small per case; requires careful sanitization and maintenance. |
| 3 | Repeat promising cases and review unmatched findings manually; track surface, confirmed severity, and false-positive candidates separately. | Distinguishes a real gain from run variability or a generous judge. | Moderate run cost and human review time. |
| 4 | Use existing CI and outcome/context telemetry to compare runtime, tokens, and checks; add a CI gate only for stable, local cases. | Makes cost and regressions visible without a flaky live-target gate. | Low for existing data; moderate to high for new reliable integration fixtures. |

Record product decisions in the proposal or PR description with the owner's choice and reason. Keep agent work observable through the assigned question, file ownership, commands/results, and diff review; avoid a separate tracking system until this is insufficient.
