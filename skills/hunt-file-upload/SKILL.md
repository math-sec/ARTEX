---
name: hunt-file-upload
description: "Invoke for an in-scope file upload, import or media-processing feature. Map validation, storage, serving and processing stages; test a small evidence-led set of file-type and filename variants and verify actual browser, parser or server impact."
---

# hunt-file-upload: upload to impact

Start from an observed upload or import flow. The Notion upload notes list extension, MIME, magic-byte and filename variants. They are hypotheses, not universal bypasses. `hunt-xss` owns browser execution, `hunt-ssrf` owns outbound fetch, and `finding-evidence` owns final proof. Do not equate acceptance of a file with RCE or exposure.

## Inputs

Need in-scope upload endpoint, rules for file types/size, a disposable owned account and test object, the normal accepted file, visible storage or retrieval URL, and cleanup path. Use tiny harmless markers. Do not upload shells, malware, destructive archives or large files to real programs unless explicitly authorized by scope and impact plan.

## Procedure

1. Capture one normal upload with field names, filename, content type and server response. Trace where the file goes: direct URL, signed URL, CDN, thumbnail processor, document parser, archive import or never served. Record returned ID/path and whether the app renames or transforms it.
2. Establish a rejected control (wrong declared MIME or extension) and a valid accepted control. Then vary **one** dimension at a time on an owned disposable file: extension case/double extension, MIME header, matching/mismatched file signature, or a harmless relative filename marker if filename controls storage path. Use small files; confirm what the server retained rather than inferring from the client message.
3. If SVG/HTML is accepted, retrieve it in the same origin and inspect `Content-Type`, `Content-Disposition`, CSP and sandboxing. For browser execution use a harmless marker in your own account and the `hunt-xss` browser proof. If it is served as attachment on a separate origin, record that limit.
4. If processing fetches nested resources, use only the ARTEX-configured callback exact URL under `hunt-ssrf`; no metadata/IP targets or third-party endpoints. For archive import, test only a disposable destination with a benign canary and verify whether a path outside the intended import root was written. Do not overwrite existing files.
5. If code execution is plausible on a lab or explicitly allowed real target, use a bounded marker command and verify server execution versus static echo; stop immediately after the proof. Never assume a PHP-looking extension is executed. For filename-based injection, first establish which backend component uses the name; an accepted quote/semicolon is only a lead.

## Minimal worker recipe

```bash
printf 'ARTEX_UPLOAD_CANARY\n' > canary.txt
curl -sS -i 'https://app.example.test/api/upload' \
  -H 'Cookie: session=<owned-test-session>' \
  -F 'file=@canary.txt;type=text/plain'
```

Use task-private scratch and captured traffic; replace the endpoint and form field with observed values. Compare with a valid/invalid control and retrieve the returned object. Do not put credentials or private file contents in shared notes.

## Verdict, evidence and handoff

**Lead:** file accepted despite expected type rule, unusual returned path, or processor error. **Confirmed:** controlled file is served in an exploitable browser context, causes an attributed outbound request, writes outside the permitted import root, or produces bounded server-side execution; record the exact demonstrated effect. **Disproved for tested path:** server normalizes, quarantines or safely serves the variant. **Unverified:** storage location/processor result unavailable.

Preserve original/variant file hashes and size, multipart request/response IDs, returned object ID/URL, retrieval headers, execution/callback/state proof and cleanup. Stop on sufficient proof, instability or unexpected third-party processing. Hand the sink to the appropriate specialist without losing upload-stage evidence.
