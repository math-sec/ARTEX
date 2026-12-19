# ARTEX bundled ffuf wordlists

Offline-first wordlists so `ffuf` works out of the box in every
deployment (Docker image, release zip, local checkout) without downloading
SecLists at runtime.

| File | Use | Image path | Checkout path |
|---|---|---|---|
| `common.txt` | web content discovery (`/FUZZ`) | `/opt/wordlists/common.txt` | `./wordlists/common.txt` |
| `api.txt` | API path segments (`/api/FUZZ`) | `/opt/wordlists/api.txt` | `./wordlists/api.txt` |
| `subdomains.txt` | vhost fuzz (`Host: FUZZ.target`) | `/opt/wordlists/subdomains.txt` | `./wordlists/subdomains.txt` |
| `params.txt` | parameter names (`?FUZZ=test`) | `/opt/wordlists/params.txt` | `./wordlists/params.txt` |
| `fuzz-Bo0oM.txt` | additional web-origin check | `/opt/wordlists/fuzz-Bo0oM.txt` | `./wordlists/fuzz-Bo0oM.txt` |
| `raft-large-directories.txt` | deep directory discovery | `/opt/wordlists/raft-large-directories.txt` | `./wordlists/raft-large-directories.txt` |
| `raft-large-files.txt` | deep file discovery, without `-e` by default | `/opt/wordlists/raft-large-files.txt` | `./wordlists/raft-large-files.txt` |

`WORDLISTS_DIR` / `FFUF_WORDLISTS_DIR` point at `/opt/wordlists` in the image.
When running locally (no Docker), the same files are at `./wordlists/`.

## Image footprint and licenses

The 4 small wordlists are curated in-house for ARTEX and licensed under
**AGPL-3.0** (same as ARTEX):

| File | Entries | Size (bytes) | License | Source |
|---|---:|---:|---|---|
| `common.txt` | 391 | 3,091 | AGPL-3.0 | ARTEX curated |
| `api.txt` | 964 | 10,121 | AGPL-3.0 | ARTEX curated |
| `subdomains.txt` | 453 | 3,160 | AGPL-3.0 | ARTEX curated |
| `params.txt` | 949 | 9,641 | AGPL-3.0 | ARTEX curated |
| **Wordlists subtotal** | **2,757** | **26,013** | | |

Three additional SecLists files are bundled in the worker image so deep passes
do not depend on network downloads or host-side binds. They are from pinned
SecLists commit `081acf4308a0822a92d90fbb044f8393985f00ee`, under the MIT
license in [LICENSE-SecLists](LICENSE-SecLists):

| File | Entries | SHA-256 |
|---|---:|---|
| `fuzz-Bo0oM.txt` | 4,842 | `fab581f84330915e9c10770a35d6d0853d1247ce80670243e3a7475e537dc33b` |
| `raft-large-directories.txt` | 62,281 | `a85795c71df1269772054dfc13edda2fc80edaf24d59abcd98c8a62dd76d4820` |
| `raft-large-files.txt` | 37,050 | `b60bbf6c71a3b213061e23a0c4e98ba63e43dcb7e2de24307cb216a2c3d9771d` |

The list files hold entries only, with no comment header: ffuf reads every line,
including a `#` line, as a word to try.

`Dockerfile` and `Dockerfile.worker` copy `wordlists/` to `/opt/wordlists/`;
`.dockerignore` excludes `.cache/`, `upstream/`, and `seclists/`. The three
SecLists files add about 1.1 MB to the image.

### On-demand upstream licenses (`fetch-seclists.sh`)

Apart from the three pinned SecLists files above, optional community lists
remain on demand: `fetch-seclists.sh` downloads them into git-ignored /
`.dockerignore`-excluded scratch space:

| Upstream | License |
|---|---|
| `danielmiessler/SecLists` | MIT |
| `chrislockard/api_wordlist` | MIT |
| `n0kovo/n0kovo_subdomains` | GPL-3.0 |
| Assetnote (`wordlists-cdn.assetnote.io`) | Apache-2.0 (`commonspeak2-wordlists` / Assetnote public wordlists) |
| `six2dez/OneListForAll` | No license file upstream |
| `jhaddix` gists | No license header upstream |

## Quick recipes

```bash
# 1. content discovery (fast default: first 200 lines for a deadline-safe pass)
head -n 200 /opt/wordlists/common.txt > /tmp/common-fast.txt
ffuf -u https://target/FUZZ -w /tmp/common-fast.txt \
  -mc 200,301,302,307,308,401,403 -fc 404 \
  -rate 50 -t 20 -of json -o ffuf.json

# 2. full curated run
ffuf -u https://target/FUZZ -w /opt/wordlists/common.txt \
  -mc 200,301,302,307,308,401,403 \
  -rate 50 -t 20 -of json -o ffuf.json

# 3. API surface
ffuf -u https://target/api/FUZZ -w /opt/wordlists/api.txt \
  -mc 200,201,301,302,401,403 -e .json \
  -rate 50 -t 20 -of json -o ffuf-api.json

# 4. vhost / subdomain
ffuf -u http://target -H "Host: FUZZ.target" -w /opt/wordlists/subdomains.txt \
  -mc 200,301,302 -rate 50 -t 20 -of json -o ffuf-vhost.json

# 5. parameter discovery
ffuf -u "https://target/page?FUZZ=test" -w /opt/wordlists/params.txt \
  -mc 200 -rate 50 -t 20 -of json -o ffuf-param.json
```

Always ingest with `ingest_scan_output` (`ffuf-json`) instead of pasting raw
output, and respect the task's noise profile (`-rate`/`-t` flags from the prompt).

## Contextual deep passes

Run the bundled `common.txt` first, then `fuzz-Bo0oM.txt` as an additional
check on each eligible authorized web origin. A 404 on `/` does not disqualify
an origin: a reachable web service can have useful nested paths. Calibrate
wildcard/soft-404 responses before interpreting hits. Run
`raft-large-directories.txt` at an eligible origin root and at high-interest
directories observed in HTML, JS, redirects, robots, sitemaps, or earlier
results. Deduplicate base URLs and record bases still pending when the request
budget ends; an incomplete pass is not evidence that the surface is empty.
The list contains 62,281 entries, so at 5 requests/s it takes about 3.5 hours
per base before network delays.

```bash
ffuf -u 'https://target/FUZZ' -w "$WORDLISTS_DIR/raft-large-directories.txt" \
  -mc all -ac -rate 5 -t 2 -of json -o raft-dirs.json
ffuf -u 'https://target/FUZZ' -w "$WORDLISTS_DIR/raft-large-files.txt" \
  -mc all -ac -rate 5 -t 2 -of json -o raft-files.json
ffuf -u 'https://target/FUZZ' -w "$WORDLISTS_DIR/fuzz-Bo0oM.txt" \
  -mc all -ac -rate 5 -t 2 -of json -o bo0om.json
```

The rates above are examples: use the task's actual noise profile. Apply backup
extensions only to a small set of file names observed on the target, or as a
budgeted deep pass when there is evidence of backup files. `ffuf -e` expands
every list entry, including file names that already end in an extension.

## Community tiers on demand (`fetch-seclists.sh`)

The bundled files are intentionally small. For a bigger engagement, pull the
community sets — SecLists, Assetnote, Jhaddix gists, OneListForAll, n0kovo,
chrislockard/api_wordlist — merged per bucket with an order-preserving
**unique check**:

```bash
./wordlists/fetch-seclists.sh --list    # inventory with sizes, no download
./wordlists/fetch-seclists.sh --check   # HEAD-check every URL, no download
./wordlists/fetch-seclists.sh --small   # fast tier, default (<1 MB)
./wordlists/fetch-seclists.sh --medium  # standard engagement tier (~55 MB)
./wordlists/fetch-seclists.sh --full    # deep tier (~400 MB: best-dns, 2m-subs, OLFA short, dir-list-big)
```

| Tier | Content | API | DNS | Params |
|---|---|---|---|---|
| `--small` | seclists common + raft-small-dirs | seclists api-endpoints + api-seen-in-wild + mazen160 + apilist (objects/actions/paths/seen-in-wild) | seclists top-5k | burp-parameter-names |
| `--medium` | + raft-large-dirs/files, OLFA micro, Jhaddix content_discovery | + assetnote apiroutes (dated file) | + top-20k, n0kovo-small, Jhaddix all | + assetnote parameters (dated file) |
| `--full` | + dir-list-2.3-medium/big, OLFA short | — | + n0kovo medium/large/huge, best-dns 10M, 2m-subs, assetnote subdomains (dated file) | — |

Outputs (scratch space, git-ignored, regenerated by the script, never committed):

- `wordlists/.cache/<tier>/<bucket>/*.txt` — raw downloads
- `wordlists/upstream/<bucket>.txt` — merged ffuf-ready sets (`content/api/dns/params.txt`)
- `wordlists/upstream/MANIFEST.txt` — tier, date, pinned revisions, the url and sha256 of
  every source, and per-bucket in/unique/dupes-removed counts

### Pinned sources

Every source of every tier is checked against a sha256 stored in the script, and a
source with no pinned hash is refused. A run therefore produces the same bytes, or
fails with `checksum mismatch`; upstream data never changes silently.

- GitHub sources (SecLists, OneListForAll, n0kovo, chrislockard) are pinned to a commit.
- The two Jhaddix gists are pinned to a gist revision.
- The Assetnote `automated` feeds are pinned to a dated CDN file (`2026_08_27`).
- The two Assetnote `manual` files (`best-dns-wordlist.txt`, `2m-subdomains.txt`) are not
  versioned upstream. If upstream replaces one, the run fails on its checksum rather than
  using the new content; nothing else is affected.

To move to newer upstream data, change the revision or file in the script together with
its hash (download the file and run `sha256sum` on it). If a pinned file disappears
upstream the run fails and says which one.

All results are built in a staging directory and moved into `wordlists/upstream/` only after
every download, checksum and merge succeeded. A failed run leaves the previous sets and
`MANIFEST.txt` untouched, so the two always match.

```bash
ffuf -u https://target/FUZZ -w wordlists/upstream/content.txt -mc 200,301,302,401,403 -of json -o ffuf.json
```

### Unique + case policy (why merges stay correct for ffuf)

- **Unique, exact match, case-sensitive**: `Admin`, `ADMIN` and `admin`
  are three different entries and all are kept — targets are
  case-sensitive (`/Admin` can be a different resource than `/admin`),
  so the merge **never lowercases, never case-folds, any bucket**.
- **First occurrence wins, order preserved**: frequency-ordered sources
  (raft, assetnote, n0kovo) keep their ranking, so hits come early;
  later sources only fill the gaps (their dupes are reported, not added).
- Normalization is limited to CRLF stripping, whitespace trimming, empty
  line and `#`-comment removal. Every run prints per-bucket
  `in / unique / dupes-removed (%)` plus a MANIFEST for audit.
