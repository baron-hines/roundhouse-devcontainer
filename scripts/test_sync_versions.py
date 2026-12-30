"""Tests for sync_versions.py: run with `python -m pytest scripts`."""
import json

import pytest

import sync_versions as sv

TOOLCHAIN = '[toolchain]\nchannel = "1.98.1"\nprofile = "minimal"\n'

# The shape of the lines sync_versions reads, as Roundhouse's ci.yml writes them.
CI = """
env:
  MRI_RUBY: '4.0.9'
  MRI_RUBY_NEXT: '4.1.0-preview1'
jobs:
  toolchain:
    steps:
      - uses: crystal-lang/install-crystal@v1
        with:
          crystal: latest
      - uses: actions/setup-java@v6
        with:
          java-version: '21'
      - uses: gradle/actions/setup-gradle@v5
        with:
          gradle-version: '9.5.1'
      - name: Install Swift
        run: '"$GITHUB_WORKSPACE/scripts/ci-swift-install" 6.4.1'
      - uses: actions/setup-dotnet@v6
        with:
          dotnet-version: '10.0.x'
      - uses: actions/setup-node@v7
        with:
          node-version: '24'
      - uses: actions/setup-node@v7
        with:
          node-version: '24'
      - uses: actions/setup-go@v7
        with:
          go-version: '1.24'
      - uses: erlef/setup-beam@v1
        with:
          elixir-version: '1.18'
          otp-version: '27'
      - uses: actions/setup-python@v7
        with:
          python-version: '3.14'
      - uses: ruby/setup-ruby@v1
        with:
          ruby-version: ${{ env.MRI_RUBY }}
      - uses: ruby/setup-ruby@v1
        with:
          ruby-version: 'jruby-10.0'
      - run: gem install rails -v 8.1.4 --no-document
      - run: |
          gem install --no-document rails -v 8.1.4
"""

# The same for scripts/ci-unit-gems.sh.
GEMS = """
gem install --no-document rails -v 8.1.4
gem install --no-document sequel -v 5.99.0
gem install --no-document --ignore-dependencies audited -v 5.8.0
"""


def test_extract_reads_every_pin():
    pins = sv.extract(TOOLCHAIN, "4.0.9\n", CI, GEMS)
    assert pins == {
        "RUST_TOOLCHAIN": "1.98.1", "RUBY_VERSION": "4.0.9", "NODE_VERSION": "24",
        "GO_VERSION": "1.24", "PYTHON_VERSION": "3.14", "OTP_VERSION": "27",
        "ELIXIR_VERSION": "1.18", "CRYSTAL_VERSION": "latest", "JAVA_VERSION": "21",
        "GRADLE_VERSION": "9.5.1", "JRUBY_VERSION": "10.0", "DOTNET_VERSION": "10.0",
        "SWIFT_VERSION": "6.4.1", "SPINEL_COMMIT": "master",
        "RAILS_VERSION": "8.1.4", "SEQUEL_VERSION": "5.99.0",
        "MONGODB_VERSION": "8.0.34",
    }


def test_ruby_version_must_match_ci():
    with pytest.raises(sv.SyncError, match="MRI_RUBY is 4.0.9"):
        sv.extract(TOOLCHAIN, "4.0.8", CI, GEMS)


def test_two_different_pins_for_one_tool_is_an_error():
    with pytest.raises(sv.SyncError, match="go-version"):
        sv.extract(TOOLCHAIN, "4.0.9", CI + "\n          go-version: '1.25'\n", GEMS)


def test_missing_pin_is_an_error():
    with pytest.raises(sv.SyncError, match="gradle-version"):
        sv.extract(TOOLCHAIN, "4.0.9", CI.replace("gradle-version: '9.5.1'", ""), GEMS)


def test_missing_gem_pin_names_its_file():
    with pytest.raises(sv.SyncError, match="sequel -v in ci-unit-gems.sh"):
        sv.extract(TOOLCHAIN, "4.0.9", CI, "gem install --no-document rails -v 8.1.4\n")


def test_resolve_picks_the_newest_in_each_line(monkeypatch):
    pages = {
        "https://nodejs.org/dist/index.json": json.dumps(
            [{"version": "v25.1.0"}, {"version": "v24.12.0"}, {"version": "v24.9.1"}]),
        "https://go.dev/dl/?mode=json&include=all": json.dumps(
            [{"version": "go1.25.0", "stable": True}, {"version": "go1.24.11", "stable": True},
             {"version": "go1.24.12rc1", "stable": False}, {"version": "go1.24.2", "stable": True}]),
        "https://builds.hex.pm/builds/otp/amd64/ubuntu-26.04/builds.txt":
            "OTP-27.3.4.9 sha date x\nOTP-27.3.4.10 sha date x\nOTP-28.1 sha date x\nmaster sha date x\n",
        "https://builds.hex.pm/builds/elixir/builds.txt":
            "v1.18.6-otp-27 sha\nv1.18.7-otp-28 sha\nv1.19.0-otp-27 sha\nmain-otp-27 sha\n",
        "https://api.github.com/repos/crystal-lang/crystal/releases/latest": json.dumps({"tag_name": "1.19.1"}),
        "https://repo1.maven.org/maven2/org/jruby/jruby-dist/maven-metadata.xml":
            "<version>9.4.14.0</version><version>10.0.2.0</version><version>10.0.10.0</version>",
        "https://dotnetcli.blob.core.windows.net/dotnet/release-metadata/10.0/releases.json":
            json.dumps({"latest-sdk": "10.0.103"}),
    }

    class Done:
        stdout = "abc123\trefs/heads/master\n"

    monkeypatch.setattr(sv.subprocess, "run", lambda *a, **k: Done())
    out = sv.resolve(sv.extract(TOOLCHAIN, "4.0.9", CI, GEMS), get=pages.__getitem__)
    assert out["NODE_VERSION"] == "24.12.0"
    assert out["GO_VERSION"] == "1.24.11"
    assert out["OTP_VERSION"] == "27.3.4.10"
    assert out["ELIXIR_VERSION"] == "1.18.6"
    assert out["CRYSTAL_VERSION"] == "1.19.1"
    assert out["JRUBY_VERSION"] == "10.0.10.0"
    assert out["DOTNET_VERSION"] == "10.0.103"
    assert out["SPINEL_COMMIT"] == "abc123"
    assert out["PYTHON_VERSION"] == "3.14"  # uv resolves the newest 3.14 at build time


def test_render_and_check_round_trip(tmp_path):
    out = tmp_path / "versions.env"
    src = tmp_path / "rh"
    (src / ".github/workflows").mkdir(parents=True)
    (src / "rust-toolchain.toml").write_text(TOOLCHAIN)
    (src / ".ruby-version").write_text("4.0.9\n")
    (src / ".github/workflows/ci.yml").write_text(CI)
    (src / "scripts").mkdir()
    (src / "scripts/ci-unit-gems.sh").write_text(GEMS)
    args = ["--roundhouse", str(src), "--no-resolve", "--out", str(out)]
    assert sv.main(args) == 0
    assert "RUST_TOOLCHAIN=1.98.1\n" in out.read_text()
    assert "MONGODB_VERSION=8.0.34\n" in out.read_text()
    assert sv.main(args + ["--check"]) == 0
    out.write_text(out.read_text().replace("1.98.1", "1.97.0"))
    assert sv.main(args + ["--check"]) == 1
