# roundhouse-devcontainer

A ready-to-use development container for [Roundhouse](https://github.com/roundhouse-rb/roundhouse),
the compiler that transpiles a Rails app into Spinel, Go, Python, Elixir,
Crystal, Kotlin, C#, Swift, TypeScript and Ruby.

Building and testing Roundhouse needs Rust, MRI Ruby with Rails, Spinel, and one
toolchain per target, plus Redis, PostgreSQL and MongoDB for some suites. Set
up by hand, that's an afternoon. A fresh container per task spends most of its
time compiling. This one keeps toolchains in the image and caches, checkouts
and build output in volumes. So the second build is warm, whether a person or
an agent runs it.

## Use it

You need Docker with a Linux engine (Docker Desktop on Windows or macOS is
fine) and an x86-64 machine.

```sh
git clone https://github.com/baron-hines/roundhouse-devcontainer
cd roundhouse-devcontainer
docker compose up -d                       # the `all` image: every target
docker compose exec workbench bash
```

Inside:

```sh
workbench clone https://github.com/roundhouse-rb/roundhouse
cd roundhouse
workbench ci-prep --fixtures                # fixtures and gems, as roundhouse's CI makes them
bin/rh doctor
workbench test-batches                     # the default suite, in batches (see Disk)
bin/rh verify --toolchain go               # one target's suite
```

Or open the folder in VS Code and choose **Reopen in Container**.

Work happens in `/workspace`, which is a volume. Keep your checkouts there,
not in a folder mounted from the host: Rust builds over a Windows or macOS
mount are slow.

## Images

All on `ghcr.io/baron-hines/roundhouse-devcontainer`. Pick one with
`WORKBENCH_TAG` in `.env` (see [.env.example](.env.example)).

| Tag | What's in it |
|---|---|
| `base` | Rust (the toolchain in Roundhouse's `rust-toolchain.toml`), cargo-nextest, MRI Ruby with Rails and the default suite's gems, libvips, Spinel with jemalloc, Node |
| `go` | base + Go |
| `python` | base + Python and uv |
| `elixir` | base + Erlang/OTP and Elixir |
| `crystal` | base + Crystal |
| `jvm` | base + Temurin JDK, Gradle (Kotlin) and JRuby |
| `dotnet` | base + the .NET SDK (C#) |
| `swift` | base + Swift |
| `all` | every one of the above |

Each tag also has a `<tag>-<commit>` version for pinning.

**Versions follow Roundhouse.** [versions.env](versions.env) is written by
[scripts/sync_versions.py](scripts/sync_versions.py) from Roundhouse's
`rust-toolchain.toml`, `.ruby-version` and CI workflow. A daily workflow opens a
PR when they change, or when Spinel's `master` moves. If your checkout pins a
newer Rust than the image has, rustup downloads it the first time.

## Databases

They start only when asked for, and they're reachable only from the dev
container:

```sh
docker compose --profile redis --profile mongo up -d
workbench services
```

| Profile | Service | In the container |
|---|---|---|
| `redis` | Redis 7.4 | `REDIS_URL=redis://redis:6379` |
| `postgres` | PostgreSQL 17 | `PGHOST=postgres`, `PGUSER=postgres`. `DATABASE_URL` isn't set, because Rails would pick it up in every app; pass `DATABASE_URL=postgres://postgres@postgres:5432/postgres` to the command that needs it |
| `mongo` | MongoDB 8.0, a one-node replica set `rs0` | `MONGODB_URI=mongodb://mongo:27017/?replicaSet=rs0`, with no database: each app names its own, `<lane>_<app>_<env>`, from `LANE=workbench` (Flatcar: `workbench_flatcar_development`) |

## What's kept where

| Path | Volume | Holds |
|---|---|---|
| `/workspace` | `workspace` | your checkouts, with their `target/` and generated fixtures |
| `/cache/cargo` | `cache` | `CARGO_HOME`: the crates registry and git dependencies |
| `/cache/gems` | `cache` | `GEM_HOME`: roundhouse's test gems (`workbench ci-prep`) and gems you `gem install` |
| `/cache/app-gems` | `cache` | each app's bundle, in a folder named for its path. The image's `bundle` sets the app's own path in its `.bundle/config` (kept out of git) before it runs, so an app's gems never reach `GEM_HOME`, where roundhouse's tests would read them as source (a second rack broke 17 of them). It leaves roundhouse checkouts, apps with a path already and runs with `BUNDLE_PATH` alone; `WORKBENCH_APP_GEMS=off` turns it off |
| `/cache/target` | `cache` | build output for throwaway checkouts (set `CARGO_TARGET_DIR` to a folder here) |
| `/cache/tmp` | `cache` | `TMPDIR` (a full suite can run a small `/tmp` out of inodes) |
| `/cache/go`, `gradle`, `nuget`, `uv`, `mix`, `hex` | `cache` | each target's package cache |

### Disk

Rust build output is big: each of the ~1,600 files in roundhouse's `tests/`
links its own ~300 MB binary, so a plain `cargo test` needs about 500 GB. Run
the full suite with `workbench test-batches` instead: it runs the same tests,
100 test files at a time, and deletes each batch's binaries before the next,
so it stays at a few tens of GB. One test file (`cargo test --test <name>`) or
`bin/rh verify --toolchain <target>` is fine as it is.

The image sets `CARGO_INCREMENTAL=0`, which drops Cargo's incremental caches
and changes nothing else, and leaves debug info to each repo's own profiles.
`workbench exec` and `workbench test-batches` refuse to start below
`WORKBENCH_MIN_FREE_GB`. On Docker Desktop (WSL 2) the volumes live in one
virtual disk on the host, and the free space the container sees is that
disk's, not the host drive's: check the host drive yourself before a long
build. Space deleted in the container goes back to the host only after a trim
(`fstrim` from a privileged container).

## The `workbench` command

Inside the container:

| Command | Does |
|---|---|
| `workbench doctor` | prints the version of every toolchain in the image |
| `workbench clone <url> [dir]` | clones into `/workspace`, borrowing objects from `$WORKBENCH_REFERENCE/<name>.git` if you mount local bare copies there |
| `workbench exec --lock <name> -- <cmd>` | runs a command holding `/cache/locks/<name>.lock`, so two processes that write one cache take turns |
| `workbench test-batches [--size 100] [--from N] [-- <cargo test args>]` | in a Cargo checkout, runs what `cargo test --locked --no-fail-fast` runs, a batch of integration-test files at a time, deleting each batch's binaries. Runs every batch, then lists the failed ones; `--from` resumes at a batch. In roundhouse it first runs `ci-prep` if CI's gems changed |
| `workbench ci-prep [--fixtures]` | in a roundhouse checkout, runs the steps of its `ci.yml` that install the gems its tests run (once per version of them), and with `--fixtures` the ones that generate `fixtures/` with the Rails the tests assume. It also bundles `runtime/spinel/scaffold` into `/cache/scaffold-gems`, kept apart from the default suite's gems, for `bin/rh verify --toolchain ruby` |
| `workbench free` | free space on `/cache` and `/workspace` |
| `workbench services` | which databases answer |
| `workbench clean [--days 14] [--max-gb 100] [--yes]` | removes Cargo build output unused for 14 days, then the oldest until the rest fits. Lists what it would remove unless you pass `--yes` |

## Build the images yourself

```sh
scripts/build                  # every image, into your local Docker
scripts/build base go          # just those
```

`scripts/build` reads `versions.env` and runs `docker buildx bake`
([docker-bake.hcl](docker-bake.hcl)). Images are built from
[images/base/Dockerfile](images/base/Dockerfile) and
[images/variant/Dockerfile](images/variant/Dockerfile), which runs the install
scripts in [images/install/](images/install/).

## License

Dual-licensed under [MIT](LICENSE-MIT) or [Apache-2.0](LICENSE-APACHE), at your
option, as Roundhouse is.
