# XSS contexts and delivery checks

Use the observed parser/renderer, not a generic payload list. Preserve exact bytes in the captured request; the table is a test design aid, not proof.

| Where canary lands | First check | Proof requirement |
| --- | --- | --- |
| HTML text | Whether `<`/`>` become tags or entities in parsed DOM | An inert script handler runs in the target origin in a controlled viewer. |
| Quoted attribute | Whether quote/space/entity encoding changes DOM attributes | Browser creates an executable handler or dangerous URL under the observed attribute; percent-encoded quote alone may stay literal. |
| JavaScript string/template | Whether quote, backslash and line terminators survive JS parser | Script executes without syntax error in a fresh browser. |
| URL attribute | Final parsed scheme and navigation behavior | Browser actually executes a `javascript:` style URL when clicked by a plausible viewer, or another concrete effect. |
| JSON/API response | Which frontend component/sink consumes the field | UI renders input as active DOM; JSON string alone is not XSS. |
| SVG/Markdown/document | Serving origin, content type, sanitizer and viewer | Execution in the relevant browser/renderer; file download on a separate origin may change impact. |
| Blind admin/log/email | Whether a controlled recipient/view exists | Approved private callback correlated to browser execution, not server fetch or mere storage. |

Use a random alphanumeric marker first, then only the delimiter needed for the observed context. A harmless browser proof for an HTML event context can set `window.__artex_xss_proof='unique-id'`; inspect that property from the controlled browser. Do not use external callbacks by default. If the target rewrites/sanitizes payloads, analyze the transformed DOM before choosing a new variant. Record CSP/Trusted Types effects as observed constraints, not as a general negative conclusion.
