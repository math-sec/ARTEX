#!/usr/bin/env python3
"""Build an unsigned JWT candidate from a task-private token file; no network I/O."""

import argparse
import base64
import json
import os
from pathlib import Path


def b64url_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def build_unsigned(token: str, claim: str, value: str) -> str:
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("expected three JWT segments")
    header = json.loads(b64url_decode(parts[0]))
    payload = json.loads(b64url_decode(parts[1]))
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise ValueError("JWT header and payload must be objects")
    if claim not in payload:
        raise ValueError("claim absent in original token; do not invent payload shape")
    header["alg"] = "none"
    payload[claim] = value
    compact = lambda obj: json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode()
    return f"{b64url_encode(compact(header))}.{b64url_encode(compact(payload))}."


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--claim", required=True, help="existing top-level claim=value")
    args = parser.parse_args()
    if "=" not in args.claim:
        parser.error("--claim must be key=value")
    claim, value = args.claim.split("=", 1)
    if not claim or args.output.exists():
        parser.error("claim must be nonempty and output must not exist")
    if args.input.resolve() == args.output.resolve():
        parser.error("output cannot overwrite input")
    result = build_unsigned(args.input.read_text(), claim, value)
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as file:
        file.write(result + "\n")
    print(f"wrote unsigned candidate to {args.output}; token bytes are not displayed")


if __name__ == "__main__":
    main()
