---
name: hunt-xxe
description: "Invoke when an in-scope server actually parses attacker-controlled XML or XML-based uploads. Establish parser behavior with a harmless internal entity, then test bounded external-entity resolution through the configured ARTEX callback and verify attributable impact."
---

# hunt-xxe: XML parser boundary

The Notion XXE note identifies SOAP, RSS, SVG, Office documents and content-type variation as candidate entry points; its harmless internal-entity example is the first control. `hunt-file-upload` owns upload/storage, `hunt-ssrf` owns outbound-fetch impact and `hunt-path-traversal` owns file-read consequences. The external `hunt-xxe` suggests broad private-file/internal-network exfiltration; these are not default proofs.

## Preconditions

Need an observed XML parser or document-processing flow, exact in-scope endpoint, expected XML shape, task capture, ARTEX-configured callback URL/DNSLog if blind external resolution is tested, and program permission for outbound callbacks. An `application/xml` header on a JSON endpoint does not prove XML parsing; verify it accepts a valid XML baseline. Do not run entity expansion DoS, local secret reads or internal-network probes.

## Procedure

1. Map the entry point and normal parser result: XML API, SOAP operation, RSS import, SVG image or DOCX/XLSX/PPTX import. For archive-based formats, identify which XML member is processed and keep the archive tiny. Observe a valid document and an invalid syntax control.
2. Send a benign internal entity with a unique literal marker in a field that normally appears in the parsed result. If the marker expands, DTD/entity handling is present; this alone is not external file access. If the parser rejects DTDs, record a negative for that exact path without trying unbounded expansion.
3. If external resolution is authorized and ARTEX has a configured exact callback destination, use an external entity pointing **exactly** to that destination. Record probe nonce in surrounding request/capture rather than altering the exact URL when the platform policy forbids changing it. Distinguish DNS-only, HTTP hit and response content; require timing/traffic attribution to the submitted XML.
4. If a controlled file-read lab is available, reference an owned canary file and verify its actual contents. On real programs, stop at the smallest permitted effect and do not read credentials or metadata. If only a callback occurs, report external-fetch behavior, not arbitrary file read/RCE.
5. Repeat with a fresh owned document/request. If processor is async, follow its job status and callback observation window. Record failures or absent callback as inconclusive if OAST is missing or the parser never processed the document.

## Safe parser control

Use the actual observed XML document structure. This generic shape only checks internal entity expansion:

```xml
<?xml version="1.0"?>
<!DOCTYPE root [<!ENTITY marker "ARTEX_XXE_CANARY">]>
<root><label>&marker;</label></root>
```

The worker can submit captured requests with `curl`; never paste real document contents, tokens or callback secrets into shared notes.

## Verdict, evidence and handoff

**Lead:** DTD accepted, internal marker expansion, parser error or unmatched callback. **Confirmed external entity resolution:** controlled, attributable callback from the processing window. **Confirmed file read:** actual owned canary contents returned, with a nonexistent-file control. **Disproved for tested parser:** DTD/external entities rejected under valid baseline. **Unverified:** no callback service, async job unknown or XML shape invalid.

Preserve XML/archive hash, request/response IDs, parser result, callback record and job timing. Stop on sufficient proof, unintended data or system instability. Route downstream fetch to `hunt-ssrf`, upload preconditions to `hunt-file-upload`, and final evidence to `finding-evidence`.
