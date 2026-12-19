#!/usr/bin/env python3
"""Verify or retrieve the exact Step 2 PDF candidates, outside the repository.

Requires Python 3.10+; retrieval also requires curl. No Quarto build dependency.
"""
import argparse
import csv
import hashlib
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

REGISTER = Path(__file__).with_name("lecture_sources.csv")
DEFAULT_CACHE = Path.home() / ".cache" / "compass" / "lectures"


def digest(path):
    with path.open("rb") as file:
        if file.read(5) != b"%PDF-":
            raise ValueError("file does not have a PDF signature")
        file.seek(0)
        hasher = hashlib.sha256()
        for block in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(block)
        return hasher.hexdigest()


def verify_or_fetch(row, cache, check_only, refresh):
    source_id = row["source_id"]
    expected = row["sha256"]
    pinned = cache / f"{source_id}-{expected}.pdf"
    existing = cache / f"{source_id}.pdf"  # Initial editorial cache convention.
    if not refresh:
        for path in (pinned, existing):
            if path.exists() and digest(path) == expected:
                return "verified"
    if check_only:
        raise ValueError("registered PDF bytes not present")
    url = row["url"]
    if urlsplit(url).scheme != "https" or urlsplit(url).hostname != "pascua.iit.comillas.edu":
        raise ValueError("source outside the reviewed university host")
    # Keep an existing edition intact. A changed upstream file is retained under
    # its actual hash for manual review, without changing the register.
    with tempfile.TemporaryDirectory(dir=cache) as directory:
        tmp = Path(directory) / "download.pdf"
        subprocess.run(
            ["curl", "--fail", "--silent", "--show-error", "--location",
             "--proto", "=https", "--proto-redir", "=https",
             "--connect-timeout", "15", "--max-time", "180",
             "--retry", "1", "--retry-delay", "3", "--output", str(tmp), url],
            check=True,
        )
        actual = digest(tmp)
        destination = cache / f"{source_id}-{actual}.pdf"
        if not destination.exists():
            tmp.replace(destination)
        elif digest(destination) != actual:
            raise ValueError(f"existing content-addressed file is corrupt: {destination}")
        if actual != expected:
            raise ValueError(f"upstream changed: review {destination.name}; register unchanged")
    return "retrieved and verified"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--check-only", action="store_true", help="Do not make requests")
    parser.add_argument("--refresh", action="store_true", help="Check the current upstream bytes even if cached")
    parser.add_argument("--id", action="append", help="Repeat to select particular source IDs")
    args = parser.parse_args()
    if args.check_only and args.refresh:
        parser.error("--check-only and --refresh are mutually exclusive")
    cache = args.cache.expanduser().resolve()
    repo = REGISTER.resolve().parent.parent
    # The private cache must not be under the book working tree.
    if (repo / ".git").exists() and cache.is_relative_to(repo):
        parser.error("choose a cache outside the repository")
    cache.mkdir(parents=True, exist_ok=True)
    with REGISTER.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    keys = {row["source_id"] for row in rows}
    unknown = set(args.id or []) - keys
    if unknown:
        parser.error(f"unknown ID(s): {', '.join(sorted(unknown))}")
    failures = 0
    for row in rows:
        if args.id and row["source_id"] not in args.id:
            continue
        try:
            result = verify_or_fetch(row, cache, args.check_only, args.refresh)
            print(f"{row['source_id']}: {result} ({row['validation']})")
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            failures += 1
            print(f"{row['source_id']}: FAILED — {error}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
