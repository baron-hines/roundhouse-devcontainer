"""Tests for bin/workbench-bundle, the image's `bundle`: an app's gems go to a
path of their own, never GEM_HOME, and roundhouse checkouts are left alone.

A fake `bundle` later on PATH stands in for Bundler: it records its arguments
and writes .bundle/config for `config set --local path`.
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

WRAPPER = Path(__file__).resolve().parent.parent / "bin" / "workbench-bundle"

FAKE_BUNDLE = """#!/usr/bin/env bash
echo "$PWD $*" >> "$FAKE_LOG"
if [ "$1 $2 $3 $4" = "config set --local path" ]; then
  mkdir -p .bundle && printf -- '---\\nBUNDLE_PATH: "%s"\\n' "$5" > .bundle/config
fi
"""


@unittest.skipUnless(shutil.which("bash") and shutil.which("git") and os.name != "nt", "needs bash and git")
class WorkbenchBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        own = self.tmp / "own"
        own.mkdir()
        shutil.copy(WRAPPER, own / "bundle")
        (own / "bundle").chmod(0o755)
        real = self.tmp / "real"
        real.mkdir()
        (real / "bundle").write_text(FAKE_BUNDLE)
        (real / "bundle").chmod(0o755)
        self.root = self.tmp / "app-gems"
        self.log = self.tmp / "log"
        self.env = {
            **{k: v for k, v in os.environ.items() if k not in ("BUNDLE_PATH", "BUNDLE_GEMFILE")},
            "PATH": f"{own}:{real}:{os.environ['PATH']}",
            "WORKBENCH_APP_GEMS": str(self.root),
            "FAKE_LOG": str(self.log),
        }

    def repo(self, name, files=("Gemfile",)):
        d = self.tmp / name
        d.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        for f in files:
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            (d / f).write_text("")
        return d.resolve()

    def bundle(self, cwd, *args, **env):
        return subprocess.run(["bash", str(self.tmp / "own" / "bundle"), *args], cwd=cwd,
                              env={**self.env, **env}, capture_output=True, text=True)

    def test_an_app_gets_its_own_path_and_the_command_still_runs(self):
        app = self.repo("caboose")
        res = self.bundle(app, "install")
        self.assertEqual(res.returncode, 0, res.stderr)
        want = self.root / str(app).lstrip("/").replace("/", "_")
        self.assertIn(f'BUNDLE_PATH: "{want}"', (app / ".bundle" / "config").read_text())
        self.assertTrue(want.is_dir())
        self.assertTrue(self.log.read_text().strip().endswith("install"))
        self.assertIn("/.bundle/", (app / ".git" / "info" / "exclude").read_text())
        self.assertIn("not GEM_HOME", res.stderr)

    def test_a_subfolder_app_is_found_from_inside_it_and_excluded_by_its_path(self):
        repo = self.repo("freighthouse", files=("flatcar/Gemfile",))
        (repo / "flatcar" / "config").mkdir()
        res = self.bundle(repo / "flatcar" / "config", "exec", "rails")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((repo / "flatcar" / ".bundle" / "config").is_file())
        self.assertIn("/flatcar/.bundle/", (repo / ".git" / "info" / "exclude").read_text())

    def test_a_roundhouse_checkout_is_left_alone(self):
        rh = self.repo("roundhouse", files=(".github/workflows/ci.yml", "bin/rh", "fixtures/real-blog/Gemfile"))
        (rh / "bin" / "rh").chmod(0o755)
        res = self.bundle(rh / "fixtures" / "real-blog", "install")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((rh / "fixtures" / "real-blog" / ".bundle").exists())
        self.assertIn("install", self.log.read_text())

    def test_a_path_already_set_bundle_path_or_off_is_left_alone(self):
        app = self.repo("set")
        (app / ".bundle").mkdir()
        (app / ".bundle" / "config").write_text('---\nBUNDLE_PATH: "vendor/bundle"\n')
        self.bundle(app, "install")
        self.assertIn("vendor/bundle", (app / ".bundle" / "config").read_text())
        for name, env in (("env", {"BUNDLE_PATH": "/x"}), ("off", {"WORKBENCH_APP_GEMS": "off"})):
            other = self.repo(name)
            self.assertEqual(self.bundle(other, "install", **env).returncode, 0)
            self.assertFalse((other / ".bundle").exists(), name)

    def test_no_gemfile_just_runs_bundle(self):
        res = self.bundle(self.tmp, "--version")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(self.root.exists())


if __name__ == "__main__":
    unittest.main()
