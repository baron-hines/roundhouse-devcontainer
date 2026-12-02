# Instructions for AI agents

This is a public repo. Its own document, not a shared template.

## What this repo is

The images and compose file for a Roundhouse development container. It knows
nothing about any one person's setup: no hostnames, IP addresses, key paths,
model gateways or chat tools. Anything like that belongs in the repo of the
machine that uses this one, as a compose override or an image built `FROM`
these.

## Rules

- **Versions come from Roundhouse.** Never edit `versions.env` by hand: run
  `python scripts/sync_versions.py`. A new toolchain or a new pin is a change
  to `scripts/sync_versions.py` (and its tests) first.
- **One install script per target** in `images/install/`, run as root during
  the build, reading its versions from the environment. Toolchains go under
  `/opt/<name>`; caches under `/cache`. `images/base/Dockerfile` holds the one
  `PATH` for every image.
- **Check before you claim.** `python -m pytest -q scripts`, `shellcheck` on
  `bin/*`, `images/install/*.sh` and `scripts/build`, and for an image change,
  `scripts/build <tag>` then `docker run --rm ghcr.io/baron-hines/roundhouse-devcontainer:<tag> workbench doctor`.
  Say which images you built and which you didn't.
- Scripts that delete files list what they'd remove unless told to go ahead.

## Attribution

Everything an AI agent puts on GitHub says that an agent made it, and with
which model. PR descriptions and comments end with one footer line,
`· Generated with <agent> · <model> ·`; commit messages end with
`Co-Authored-By: <agent> <model> <email>`. Name the real model, read right
before posting.
