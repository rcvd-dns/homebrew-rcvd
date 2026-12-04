#!/usr/bin/env python3
"""Bump Formula/rcvd.rb to a new rcvd release.

The formula installs the prebuilt release binaries, so `brew bump` cannot
update it (it only rewrites a single top-level url). This script rewrites the
four per-OS binary urls and the extras tarball url, taking the binary hashes
from the release's SHA256SUMS and hashing the source tarball.

Usage: bump-rcvd.py [VERSION]   (default: latest rcvd release)
Prints the new version on success, or nothing if the formula is current.
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

REPO = "rcvd-dns/rcvd"
FORMULA = "Formula/rcvd.rb"
BINARIES = ["rcvd-macos-arm64", "rcvd-macos-amd64", "rcvd-linux-arm64", "rcvd-linux-amd64"]


def fetch(url):
    headers = {"User-Agent": "homebrew-rcvd-autobump"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    if len(sys.argv) > 1:
        new = sys.argv[1].lstrip("v")
    else:
        rel = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest"))
        new = rel["tag_name"].lstrip("v")

    src = open(FORMULA).read()
    m = re.search(r"/releases/download/v([0-9][^/]*)/rcvd-", src)
    if not m:
        sys.exit("cannot find the current version in " + FORMULA)
    old = m.group(1)
    if old == new:
        return

    base = f"https://github.com/{REPO}/releases/download/v{new}"
    sums = {}
    for line in fetch(f"{base}/SHA256SUMS").decode().splitlines():
        parts = line.split()
        if len(parts) == 2:
            sums[parts[1]] = parts[0]

    for name in BINARIES:
        if name not in sums:
            sys.exit(f"{name} missing from SHA256SUMS for v{new}")
        pat = re.compile(
            r'(url "https://github\.com/' + re.escape(REPO) + r'/releases/download/)v[^/]+(/'
            + re.escape(name) + r'"\n\s*sha256 ")[0-9a-f]{64}"'
        )
        src, n = pat.subn(lambda mm: f'{mm.group(1)}v{new}{mm.group(2)}{sums[name]}"', src)
        if n != 1:
            sys.exit(f"expected one url/sha256 pair for {name}, found {n}")

    tarball = f"https://github.com/{REPO}/archive/refs/tags/v{new}.tar.gz"
    tar_sha = hashlib.sha256(fetch(tarball)).hexdigest()
    pat = re.compile(
        r'(url "https://github\.com/' + re.escape(REPO) + r'/archive/refs/tags/)v[^"]+'
        r'(\.tar\.gz"\n\s*sha256 ")[0-9a-f]{64}"'
    )
    src, n = pat.subn(lambda mm: f'{mm.group(1)}v{new}{mm.group(2)}{tar_sha}"', src)
    if n != 1:
        sys.exit(f"expected one extras tarball url/sha256 pair, found {n}")

    open(FORMULA, "w").write(src)
    print(new)


if __name__ == "__main__":
    main()
