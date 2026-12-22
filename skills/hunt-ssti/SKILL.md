---
name: hunt-ssti
description: "Invoke for an in-scope server-rendered template input such as email, CMS preview, report or document rendering. Use paired expression controls to establish server-side evaluation and pass any execution hypothesis to bounded RCE verification."
---

# hunt-ssti: template evaluation to proven impact

Use only when an input is rendered by a server template, not every reflected field. The Notion SSTI page provides syntax probes and engine hints; many listed secret-read/RCE payloads are old or engine-dependent and are **not** first-line tests. The external `hunt-ssti` says to try RCE before fingerprinting, but that can produce false negatives and unnecessary impact. `hunt-rce` owns execution proof.

## Inputs

Need observed render/preview endpoint, account/role allowed to edit template input, content type/CSRF details, a reversible preview or disposable template, and a way to see server-generated output. Prefer preview over save/publish. Do not submit secrets-reading expressions or persistent templates for discovery.

## Procedure

1. Record normal literal render, input location, response context and whether rendering is server-side, client-side or a sanitizer/markdown transform. Preserve exact body type and query identifiers from the observed form; a JSON replacement for a form POST is an invalid negative.
2. Test a small syntax set selected by stack: `{{7*7}}`/`{{7*8}}`, `${7*7}`/`${7*8}`, or `<%= 7*7 %>`/`<%= 7*8 %>`. Keep an escaped/literal negative control. Confirm that **server-generated output** changes from 49 to 56 in the same slot, rather than echoing the expression or reflecting user input.
3. Use engine-specific nonsecret behavior to distinguish likely Jinja2/Twig/Freemarker/ERB when necessary, and record engine uncertainty. A template error or `49` from one expression is a lead. Do not assume all double-brace syntax is Jinja2.
4. Identify practical capability: Does the editor run with a low-privilege role? Can an untrusted account cause another user's server render? Can it access files, perform a network fetch or call a command? Select one bounded next proof under `hunt-rce` or `hunt-ssrf`; if the sandbox prevents it, state the demonstrated template evaluation and limit.
5. Repeat a fresh preview with controls, then remove any saved template/marker. Stop after sufficient proof or unintended publication.

## Example probe

For an observed URL-encoded preview form, preserve its actual CSRF token and record the request; replace `<owned-id>` and token privately:

```bash
curl -sS 'https://app.example.test/template/preview?id=<owned-id>' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -H 'Cookie: session=<owned-test-session>' \
  --data-urlencode 'csrf=<fresh-owned-token>' \
  --data-urlencode 'template=ARTEX_TPL_{{7*7}}'
```

Compare with `{{7*8}}` and an escaped literal. Never place the real cookie/CSRF into review files.

## Verdict, evidence and handoff

**Lead:** template-like error, reflected expression or one arithmetic-looking output. **Confirmed SSTI:** paired expressions evaluate server-side under the same input path and controls rule out reflection; report that capability accurately. **Confirmed RCE/SSRF:** only after the separate sink-specific proof. **Disproved for tested context:** literal/escaped output. **Unverified:** async render missing, engine uncertain or controls inconclusive.

Preserve request/response IDs, expression pair, preview/publish mode, role, rendered slot and cleanup. Pass confirmed execution lead to `hunt-rce`, network fetch lead to `hunt-ssrf`, final evidence to `finding-evidence`.
