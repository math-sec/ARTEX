---
name: hunt-rce
description: "Invoke when an in-scope input demonstrably reaches a server execution context such as a shell command, template engine, include or processing pipeline. Verify with a bounded harmless marker and distinguish reflection, parser evaluation and actual command execution."
---

# hunt-rce: execution-context validation

This skill begins from an observed candidate, not from a generic scan of every endpoint. `hunt-sqli`, `hunt-file-upload` and `hunt-path-traversal` may hand off a specific sink. The owner's Notion SQLi→file-write→RCE note illustrates a **possible chain**, but that old example contains private target/cookie details and does not establish that the chain is safe or available elsewhere. Do not copy or run it. The external `hunt-rce` emphasizes matching form/JSON content type to the observed request; retain that useful detail.

## Preconditions

Need explicit scope for active code-execution proof, captured normal request, suspected execution context and a permitted no-side-effect marker. Start with expression arithmetic or a short local command that writes nothing and reads no private files. No reverse shell, persistence, public package registration, cloud pivot, internal scan or secret retrieval. Stop immediately after adequate execution proof or service instability.

## Procedure

1. Classify the likely sink: shell command, server template, file include, serialized object, build/CI pipeline or upload processor. Record what user-controlled field reaches it and whether the request is form, JSON, multipart or path. A `200` after a mismatched body content type is an invalid negative; replay the genuine normal request first.
2. Use paired controls on a disposable input: ordinary value, deliberately malformed but nonexecuting value, and a context-specific harmless marker. For a template, compare literal `{{7*7}}` with `{{7*8}}` and an escaped/non-template control; `49` alone may be plain reflection or coincidental content. For a command sink, choose one short output marker such as `printf ARTEX_RCE_<nonce>` only where shell command interpretation is evidenced, then check actual server response or attributed callback.
3. Preserve the exact request bytes and source of the output. If the marker is simply echoed inside the page or log, classify as lead. For blind execution, use only ARTEX's configured OAST/DNSLog mechanism and exact callback URL; if unavailable, do not claim blind RCE from timing alone. Avoid shell metacharacter sweeps or generic gadget chains without a concrete sink.
4. When a file-write or include primitive is involved, first confirm the write/read under its own skill, then test whether the server executes the **controlled** marker in a disposable lab or authorized target. Separate each link of the chain in evidence. A SQLi error, file-created response or uploaded `.php` file is not execution proof.
5. Reproduce once with a fresh nonce and normal/negative controls. Record effective role and smallest prerequisite chain; stop before collecting environment, identities, credentials or broad filesystem details. If ambiguous, retain candidate and exact reason.

## Example shell-context pair

Only after a captured in-scope form field is shown to feed a command, use one harmless output marker, preserving the original encoding:

```bash
curl -sS -i 'https://app.example.test/api/diagnostic' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -H 'Cookie: session=<owned-test-session>' \
  --data-urlencode 'host=127.0.0.1;printf ARTEX_RCE_42'
```

`ARTEX_RCE_42` in the returned **server-generated command output**, absent from controls, is a concrete signal. Replace the marker with a fresh nonce in a repeat. Do not treat a reflected request body as command output.

## Verdict and handoff

**Lead:** parser error, arithmetic-like output, time change, file write or marker echo. **Confirmed:** two controlled trials produce server-side execution output or a correctly attributed configured callback, with reflection/normal controls ruled out. **Disproved for tested sink:** no execution under a valid content type and tested marker; do not infer every sink is safe. **Unverified:** no observable output/callback or platform lacks required OAST.

Save the minimal chain, exact captured requests/responses, nonce, control comparison, tool context, permission/role and stopping point. Redact tokens and target-private output. Deduplicate by execution sink/root cause and hand to `finding-evidence`. If a tool fails, preserve executed versus unexecuted trial counts.
