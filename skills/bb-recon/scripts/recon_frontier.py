#!/usr/bin/env python3
"""Offline, scope-confined merger for recon URL and parameter evidence.

No network access. Inputs and outputs must remain in the current task directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
from collections import Counter
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit

PARAM = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\[\]-]{0,79}$")


def confined(path: str, cwd: Path) -> Path:
    candidate = Path(path).resolve()
    if not candidate.is_relative_to(cwd):
        raise ValueError(f"path outside task directory: {path}")
    return candidate


def canonical_url(raw: str, base: str | None = None) -> tuple[str, list[str]] | None:
    raw = raw.strip()
    if not raw:
        return None
    if base and raw.startswith("/"):
        raw = urljoin(base, raw)
    parts = urlsplit(raw)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        return None
    host = parts.hostname.lower().rstrip(".")
    try:
        port = parts.port
    except ValueError:
        return None
    if port and port not in (80 if parts.scheme.lower() == "http" else 443,):
        host = f"{host}:{port}"
    origin = f"{parts.scheme.lower()}://{host}"
    decoded = unquote(parts.path or "/")
    if "\x00" in decoded or "\\" in decoded:
        return None
    path = posixpath.normpath("/" + decoded.lstrip("/"))
    if decoded.endswith("/") and not path.endswith("/"):
        path += "/"
    path = quote(path, safe="/%:@!$&'()*+,;=-._~")
    names = sorted({key for key, _ in parse_qsl(parts.query, keep_blank_values=True) if PARAM.fullmatch(key)})
    return urlunsplit((parts.scheme.lower(), host, path, "", "")), names


def allowed(url: str, rules: dict[str, list[str]]) -> bool:
    parts = urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    prefixes = rules.get(origin)
    if prefixes is None:
        return False
    decoded = unquote(parts.path)
    return any(prefix == "/" or decoded == prefix or decoded.startswith(prefix.rstrip("/") + "/") for prefix in prefixes)


def line_record(line: str) -> tuple[str, dict] | None:
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            return None
        if not isinstance(obj, dict):
            return None
        context: dict = {}
        source_url = obj.get("source_url")
        if isinstance(source_url, str):
            parsed_source = canonical_url(source_url)
            if parsed_source:
                context["source_url"] = parsed_source[0]
        for input_key, output_key, minimum in (("source_line", "source_line", 1), ("source_offset", "source_offset", 0)):
            value = obj.get(input_key)
            if isinstance(value, int) and not isinstance(value, bool) and value >= minimum:
                context[output_key] = value
        traffic_id = obj.get("traffic_id")
        if isinstance(traffic_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", traffic_id):
            context["traffic_id"] = traffic_id
        status_code = obj.get("status_code")
        if isinstance(status_code, int) and not isinstance(status_code, bool) and 100 <= status_code <= 599:
            context["status_code"] = status_code
        for key in ("url", "input", "data"):
            value = obj.get(key)
            if isinstance(value, str) and (value.startswith(("http://", "https://", "/"))):
                return value, context
        return None
    return line.split()[0], {}


def ancestors(url: str) -> list[str]:
    parts = urlsplit(url)
    segments = [segment for segment in parts.path.split("/") if segment]
    paths = ["/"]
    for i in range(1, len(segments)):
        paths.append("/" + "/".join(segments[:i]) + "/")
    return [urlunsplit((parts.scheme, parts.netloc, path, "", "")) for path in paths]


def parse_source(value: str) -> tuple[str, str]:
    label, sep, path = value.partition("=")
    if not sep or not label or not path or not re.fullmatch(r"[A-Za-z0-9_-]+", label):
        raise ValueError("--source needs label=path")
    return label, path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", required=True, help="JSON mapping exact origins to allowed path prefixes")
    parser.add_argument("--source", action="append", default=[], help="label=path; URL lines or JSONL")
    parser.add_argument("--live-source", action="append", default=[], help="label=path; JSONL with URL, status_code and ARTEX traffic_id")
    parser.add_argument("--params", action="append", default=[], help="file of URL<TAB>comma-separated parameter names")
    parser.add_argument("--base", help="base origin for relative paths")
    parser.add_argument("--out", required=True, help="output directory inside the task directory")
    args = parser.parse_args()
    cwd = Path.cwd().resolve()
    scope_path = confined(args.scope, cwd)
    out = confined(args.out, cwd)
    scope = json.loads(scope_path.read_text(encoding="utf-8"))
    if not isinstance(scope, dict) or not scope:
        raise ValueError("scope must be a nonempty origin:prefix-list object")
    rules: dict[str, list[str]] = {}
    for origin, prefixes in scope.items():
        parsed = urlsplit(origin)
        if not parsed.scheme in ("http", "https") or not parsed.hostname or not isinstance(prefixes, list):
            raise ValueError(f"invalid scope rule: {origin}")
        if origin != f"{parsed.scheme}://{parsed.netloc}" or not prefixes or any(not isinstance(p, str) or not p.startswith("/") for p in prefixes):
            raise ValueError(f"invalid scope rule: {origin}")
        rules[origin] = prefixes
    if args.base and canonical_url(args.base) is None:
        raise ValueError("invalid --base")
    endpoints: set[str] = set()
    dirs: set[str] = set()
    params: set[str] = set()
    single_params: set[str] = set()
    live_endpoints: set[str] = set()
    live_dirs: set[str] = set()
    live_params: set[str] = set()
    provenance: list[dict] = []
    stats: Counter[str] = Counter()

    def accept(raw: str, source: str, source_file: str, digest: str, line_no: int, extra: list[str] | None = None, live: bool = False, context: dict | None = None) -> None:
        stats["lines_seen"] += 1
        parsed = canonical_url(raw, args.base)
        if not parsed:
            stats["invalid_url"] += 1
            return
        url, names = parsed
        if not allowed(url, rules):
            stats["outside_scope"] += 1
            return
        if extra:
            names = sorted(set(names) | {n for n in extra if PARAM.fullmatch(n)})
        stats["accepted_lines"] += 1
        if live:
            stats["live_accepted_lines"] += 1
        endpoints.add(url)
        dirs.update(a for a in ancestors(url) if allowed(a, rules))
        if live:
            live_endpoints.add(url)
            live_dirs.update(a for a in ancestors(url) if allowed(a, rules))
        if names:
            params.add(url + "?" + urlencode([(name, "FUZZ") for name in names]))
            single_params.update(url + "?" + urlencode([(name, "FUZZ")]) for name in names)
            if live:
                live_params.add(url + "?" + urlencode([(name, "FUZZ") for name in names]))
        provenance.append({"url": url, "parameter_names": names, "source": source, "source_file": source_file, "sha256": digest, "line": line_no, "observed_live": live, **(context or {})})

    for source, is_live in [(item, False) for item in args.source] + [(item, True) for item in args.live_source]:
        label, input_path = parse_source(source)
        path = confined(input_path, cwd)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        for line_no, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            record = line_record(line)
            if record:
                candidate, context = record
                if is_live and not ("traffic_id" in context and "status_code" in context):
                    stats["unverified_live_line"] += 1
                    continue
                accept(candidate, label, str(path.relative_to(cwd)), digest, line_no, live=is_live, context=context)
    for source in args.params:
        path = confined(source, cwd)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        for line_no, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            url, sep, names = line.partition("\t")
            if sep:
                accept(url, "params:" + path.name, str(path.relative_to(cwd)), digest, line_no, [x.strip() for x in names.split(",")])
            elif line.strip():
                stats["invalid_parameter_line"] += 1
    out.mkdir(parents=True, exist_ok=True)
    for name, values in (("endpoints_master.txt", endpoints), ("arvore_dirs.txt", dirs), ("param_targets.txt", params), ("param_targets_single.txt", single_params), ("endpoints_live.txt", live_endpoints), ("arvore_dirs_from_live.txt", live_dirs), ("param_targets_from_live.txt", live_params)):
        (out / name).write_text("".join(value + "\n" for value in sorted(values)), encoding="utf-8")
    (out / "provenance.jsonl").write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in provenance), encoding="utf-8")
    stats.update({"unique_endpoints": len(endpoints), "unique_directories": len(dirs), "unique_parameter_targets": len(params), "unique_single_parameter_targets": len(single_params), "unique_live_endpoints": len(live_endpoints), "unique_directories_from_live": len(live_dirs), "unique_parameter_targets_from_live": len(live_params)})
    (out / "stats.json").write_text(json.dumps(stats, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
