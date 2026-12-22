---
name: hunt-path-traversal
description: "Invoke when an in-scope endpoint reads, serves, includes, exports or writes a path controlled by a parameter, filename or archive entry. Test a small platform-aware traversal set and verify actual content or write effect with benign controlled markers."
---

# hunt-path-traversal: file boundary proof

Receive candidate parameters from `bb-recon`, API mapping or `hunt-file-upload`. The owner's Notion export contains a concrete historical LFI example; it supports looking at **multiple call sites of the same file parameter**, not testing that private target. The Notion traversal note suggests parameter names and encoding variants. The external `hunt-lfi` gives PHP wrapper and chain ideas, but not all wrappers execute and path-looking errors do not prove file access.

## Inputs and route

Need program scope, normal request and expected file/document, platform hints, a harmless in-scope known file or owned uploaded canary if possible, and a negative nonexistent-file control. Decide whether the operation **reads**, **includes/executes**, **writes** or **extracts**; each has a different proof. Do not retrieve credentials/private files or overwrite server files for proof when a benign marker suffices.

## Procedure

1. Enumerate observed `file`, `path`, `page`, `template`, `download`, `lang`, `image`, `report` and similar fields from URLs, forms, JSON and JS. Prioritize paths that select a server file rather than pure database IDs. Keep route and parameter provenance.
2. Baseline a valid path and a random nonexistent sibling. Compare status, body, content type, length and any file-specific marker. Then try a small set matched to platform: `../` ancestor, encoded slash/dot and double encoding only if the first normalization behavior suggests it. For Windows, use backslash variants only when evidence points to Windows. Preserve the exact bytes sent; `curl --path-as-is` matters for path segments, while query encoding needs separate care.
3. Prefer an owned uploaded canary outside the endpoint's intended directory. If unavailable and rules allow, use a benign standard system file for minimal read proof and stop before sensitive contents. A visible path in a warning, a WAF block or a `500` is a lead only. Confirm with actual content known to differ from the request string and a nonexistent-file control.
4. For PHP, test `php://filter/convert.base64-encode/resource=<known-app-file>` only if an include/read sink is evidenced and the program permits source read. Decode in task-private capture and verify it is actual source, then stop before credential collection. Do not jump from filter read to a claimed filter-chain RCE; send that separately to `hunt-rce` with prerequisites.
5. For write/extract, use a benign canary filename and an owned destination; verify that the file appears **outside** the allowed root. Do not overwrite existing files. If a parser or archive processor runs asynchronously, wait for its recorded completion, then mark unresolved if no state is visible.

## Worker example

```bash
curl -sS -i --path-as-is \
  'https://app.example.test/download?file=../owned-canary.txt' \
  -H 'Cookie: session=<owned-test-session>'
```

Compare with the valid document and `file=../missing-canary-<nonce>.txt`. The path and filename must reflect an actual owned canary, not a guessed sensitive file. Use the task proxy and retain IDs. For query payloads, inspect recorded raw URL to ensure curl/proxy did not normalize the bytes unexpectedly.

## Verdict and handoff

**Lead:** path-dependent error/status/timing, echoed filesystem path or filter-looking output. **Confirmed read:** actual controlled or benign file contents outside the intended root, reproduced with negative control. **Confirmed write:** benign canary created outside intended root with attribution. **Confirmed execution:** only after the `hunt-rce` proof, never inferred from inclusion. **Disproved for tested variant:** correct normalization or rejection. **Unverified:** blind signal without actual file/state proof.

Preserve normal/negative/variant request IDs, raw path bytes, file marker/hash, platform assumptions, scope and smallest successful traversal depth. Stop at sufficient read/write proof or unexpected sensitive data; do not copy secrets into notes. Hand upload entry points to `hunt-file-upload`, execution hypothesis to `hunt-rce`, confirmed findings to `finding-evidence`.
