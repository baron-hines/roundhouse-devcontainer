#!/usr/bin/env python3
"""Write versions.env from Roundhouse's own toolchain pins.

Roundhouse decides which toolchains it supports; this image follows. The
script reads, from roundhouse-rb/roundhouse `main` (or a local checkout):

- rust-toolchain.toml  -> RUST_TOOLCHAIN
- .ruby-version        -> RUBY_VERSION (checked against ci.yml's MRI_RUBY)
- .github/workflows/ci.yml -> the version each setup step asks for
- scripts/ci-unit-gems.sh -> SEQUEL_VERSION (the unit jobs' gems)

then resolves every "major" pin (Node 24, Go 1.24, ...) to the newest release
in that line, so an image build is reproducible from versions.env alone, and
pins Spinel to the current matz/spinel master commit, which Roundhouse's CI
also tracks. MongoDB is the exception: Roundhouse's CI names no server version
yet, so MONGODB_VERSION is set here.

    scripts/sync_versions.py                       # fetch from GitHub, write versions.env
    scripts/sync_versions.py --roundhouse ../roundhouse --check   # compare only
    scripts/sync_versions.py --no-resolve          # write the unresolved pins (tests, offline)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

RAW = "https://raw.githubusercontent.com/roundhouse-rb/roundhouse/main/"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "versions.env"
# The mongod in the base image. The same as spinel-mongo's CI (MONGODB_IMAGE).
# Read it from Roundhouse's ci.yml instead once that names one.
MONGODB_VERSION = "8.0.34"
UA = {"User-Agent": "roundhouse-devcontainer-sync-versions"}

# Written in this order, each with the comment that says where it comes from.
FIELDS = [
    ("RUST_TOOLCHAIN", "rust-toolchain.toml channel"),
    ("RUBY_VERSION", ".ruby-version (= ci.yml MRI_RUBY)"),
    ("NODE_VERSION", "ci.yml setup-node node-version"),
    ("GO_VERSION", "ci.yml setup-go go-version"),
    ("PYTHON_VERSION", "ci.yml setup-python python-version"),
    ("OTP_VERSION", "ci.yml setup-beam otp-version"),
    ("ELIXIR_VERSION", "ci.yml setup-beam elixir-version"),
    ("CRYSTAL_VERSION", "ci.yml install-crystal crystal"),
    ("JAVA_VERSION", "ci.yml setup-java java-version (Temurin)"),
    ("GRADLE_VERSION", "ci.yml setup-gradle gradle-version"),
    ("JRUBY_VERSION", "ci.yml setup-ruby jruby-<line>"),
    ("DOTNET_VERSION", "ci.yml setup-dotnet dotnet-version"),
    ("SWIFT_VERSION", "ci.yml scripts/ci-swift-install <version>"),
    ("SPINEL_COMMIT", "matz/spinel master, which Roundhouse's CI tracks"),
    ("RAILS_VERSION", "ci.yml gem install rails -v (the fixture's Rails)"),
    ("SEQUEL_VERSION", "scripts/ci-unit-gems.sh gem install sequel -v"),
    ("MONGODB_VERSION", "set in scripts/sync_versions.py (= spinel-mongo's CI)"),
]


class SyncError(Exception):
    pass


def _one(pattern: str, text: str, what: str, where: str = "ci.yml") -> str:
    found = sorted(set(re.findall(pattern, text, re.M)))
    if len(found) != 1:
        raise SyncError(f"expected one {what} in {where}, found {found or 'none'}")
    return found[0]


def extract(toolchain: str, ruby_version: str, ci: str, gems: str) -> dict[str, str]:
    """The pins as Roundhouse writes them, before any resolving."""
    m = re.search(r'^\s*channel\s*=\s*"([^"]+)"', toolchain, re.M)
    if not m:
        raise SyncError("rust-toolchain.toml has no channel")
    ruby = ruby_version.strip()
    mri = _one(r"^\s*MRI_RUBY:\s*'([^']+)'", ci, "MRI_RUBY")
    if mri != ruby:
        raise SyncError(f".ruby-version says {ruby} but ci.yml's MRI_RUBY is {mri}")
    return {
        "RUST_TOOLCHAIN": m.group(1),
        "RUBY_VERSION": ruby,
        "NODE_VERSION": _one(r"^\s*node-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "node-version"),
        "GO_VERSION": _one(r"^\s*go-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "go-version"),
        "PYTHON_VERSION": _one(r"^\s*python-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "python-version"),
        "OTP_VERSION": _one(r"^\s*otp-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "otp-version"),
        "ELIXIR_VERSION": _one(r"^\s*elixir-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "elixir-version"),
        "CRYSTAL_VERSION": _one(r"^\s*crystal:\s*'?([A-Za-z0-9.]+)'?\s*$", ci, "crystal version"),
        "JAVA_VERSION": _one(r"^\s*java-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "java-version"),
        "GRADLE_VERSION": _one(r"^\s*gradle-version:\s*'?([0-9][0-9.]*)'?\s*$", ci, "gradle-version"),
        "JRUBY_VERSION": _one(r"^\s*ruby-version:\s*'jruby-([0-9][0-9.]*)'\s*$", ci, "jruby ruby-version"),
        "DOTNET_VERSION": re.sub(r"\.x$", "", _one(r"^\s*dotnet-version:\s*'?([0-9][0-9.x]*)'?\s*$", ci, "dotnet-version")),
        "SWIFT_VERSION": _one(r'ci-swift-install"?\s+([0-9][0-9.]*)', ci, "ci-swift-install version"),
        "SPINEL_COMMIT": "master",
        "RAILS_VERSION": _one(r"gem install\b[^\n]*?\brails -v '?([0-9][0-9.]*)'?", ci, "gem install rails -v"),
        "SEQUEL_VERSION": _one(r"gem install\b[^\n]*?\bsequel -v '?([0-9][0-9.]*)'?", gems,
                               "gem install sequel -v", "ci-unit-gems.sh"),
        "MONGODB_VERSION": MONGODB_VERSION,
    }


# --- resolving a line to its newest release ---------------------------------

def _get(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode()


def _key(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def _newest(candidates: list[str], line: str, what: str) -> str:
    pick = [c for c in candidates if c == line or c.startswith(line + ".")]
    if not pick:
        raise SyncError(f"no {what} release in the {line} line")
    return max(pick, key=_key)


def resolve(pins: dict[str, str], get=_get) -> dict[str, str]:
    out = dict(pins)
    node = [r["version"].lstrip("v") for r in json.loads(get("https://nodejs.org/dist/index.json"))]
    out["NODE_VERSION"] = _newest(node, pins["NODE_VERSION"], "Node")
    go = [r["version"].removeprefix("go") for r in json.loads(get("https://go.dev/dl/?mode=json&include=all"))
          if r.get("stable")]
    out["GO_VERSION"] = _newest(go, pins["GO_VERSION"], "Go")
    otp = [l.split()[0].removeprefix("OTP-") for l in get(
        "https://builds.hex.pm/builds/otp/amd64/ubuntu-26.04/builds.txt").splitlines()
        if re.match(r"OTP-\d+(\.\d+)*\s", l)]
    out["OTP_VERSION"] = _newest(otp, pins["OTP_VERSION"], "OTP")
    otp_major = out["OTP_VERSION"].split(".")[0]
    elixir = [m.group(1) for l in get("https://builds.hex.pm/builds/elixir/builds.txt").splitlines()
              if (m := re.match(rf"v(\d+\.\d+\.\d+)-otp-{otp_major}\s", l))]
    out["ELIXIR_VERSION"] = _newest(elixir, pins["ELIXIR_VERSION"], "Elixir")
    if pins["CRYSTAL_VERSION"] == "latest":
        rel = json.loads(get("https://api.github.com/repos/crystal-lang/crystal/releases/latest"))
        out["CRYSTAL_VERSION"] = rel["tag_name"]
    jruby = re.findall(r"<version>([0-9.]+)</version>",
                       get("https://repo1.maven.org/maven2/org/jruby/jruby-dist/maven-metadata.xml"))
    out["JRUBY_VERSION"] = _newest(jruby, pins["JRUBY_VERSION"], "JRuby")
    dotnet = json.loads(get(
        f"https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/{pins['DOTNET_VERSION']}/releases.json"))
    out["DOTNET_VERSION"] = dotnet["latest-sdk"]
    if pins["SPINEL_COMMIT"] == "master":
        ls = subprocess.run(["git", "ls-remote", "https://github.com/matz/spinel", "refs/heads/master"],
                            capture_output=True, text=True, check=True).stdout.split()
        out["SPINEL_COMMIT"] = ls[0]
    return out


def render(values: dict[str, str]) -> str:
    lines = ["# Toolchain versions for every image. Written by scripts/sync_versions.py",
             "# from roundhouse-rb/roundhouse main; don't edit by hand, run the script.", ""]
    for name, source in FIELDS:
        lines.append(f"# {source}")
        lines.append(f"{name}={values[name]}")
    return "\n".join(lines) + "\n"


def read_sources(roundhouse: str | None) -> tuple[str, str, str, str]:
    names = ("rust-toolchain.toml", ".ruby-version", ".github/workflows/ci.yml", "scripts/ci-unit-gems.sh")
    if roundhouse:
        return tuple((Path(roundhouse) / n).read_text(encoding="utf-8") for n in names)
    return tuple(_get(RAW + n) for n in names)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--roundhouse", help="a local roundhouse checkout instead of GitHub")
    ap.add_argument("--check", action="store_true", help="exit 1 if versions.env would change")
    ap.add_argument("--no-resolve", action="store_true", help="keep the pins as Roundhouse writes them")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    try:
        pins = extract(*read_sources(a.roundhouse))
        values = pins if a.no_resolve else resolve(pins)
    except SyncError as e:
        print(f"sync_versions: {e}", file=sys.stderr)
        return 2
    text = render(values)
    out = Path(a.out)
    old = out.read_text(encoding="utf-8") if out.exists() else ""
    if a.check:
        if old != text:
            print("versions.env is out of date:", file=sys.stderr)
            for line in sorted(set(text.splitlines()) - set(old.splitlines())):
                if not line.startswith("#") and line:
                    print(f"  {line}", file=sys.stderr)
            return 1
        return 0
    out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
