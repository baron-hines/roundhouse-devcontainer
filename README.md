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
fine) and an x86-64 machine. Compiling Roundhouse takes about 9 GB of memory, so
the container may use up to 12 GB. Change that with `WORKBENCH_MEMORY` in `.env`
(see [.env.example](.env.example)).

```sh
git clone https://github.com/baron-hines/roundhouse-devcontainer
cd roundhouse-devcontainer
docker compose up -d                       # the `all` image: every target
docker compose exec workbench bash
```

Or open the folder in VS Code and choose **Reopen in Container**.

Inside, get Roundhouse and the Rails apps and gems its tests use:

```sh
workbench clone https://github.com/roundhouse-rb/roundhouse
cd roundhouse
workbench ci-prep --fixtures                # as roundhouse's own CI makes them
bin/rh doctor                               # what's installed, and what works today
```

Work happens in `/workspace`, which is a volume. Keep your checkouts there,
not in a folder mounted from the host: Rust builds over a Windows or macOS
mount are slow.

## Examples

Run these in `/workspace/roundhouse` after the steps above, unless the example
says otherwise. The output is from real runs in the `all` image with 6 CPUs
and 12 GB of memory, shortened where you see `...`.

### Check that a Go app matches the Rails app it came from

Roundhouse's test blog is an ordinary Rails app. This command turns it into a
Go program, starts Rails and the Go server side by side, requests the same
pages from both and compares the answers:

```console
$ GEM_PATH="$GEM_HOME:/cache/fixture-gems:" bin/rh compare go
...
  / ... match
  /articles ... match
  /articles/1 ... match
  /articles/new ... match
  /articles/1/edit ... match
  /articles.json ... match
  /articles/1.json ... match

7/7 paths match
```

Change `go` to `elixir` or `python` and it does the same with that language.
There's nothing to install in between, because the image has every toolchain.
The first run compiles Roundhouse too, and took 1 minute 44 seconds. After
that, Go took 3 seconds, Python 4 and Elixir 15.

`GEM_PATH` lets Rails find the blog's gems. `ci-prep` keeps them in a folder of
their own, so Roundhouse's tests don't pick them up.

### Read and run the Go version yourself

```sh
cargo build --locked
target/debug/roundhouse --target go -o /workspace/blog-go fixtures/real-blog
cd /workspace/blog-go
go mod tidy && go build -o server .
sqlite3 storage/development.sqlite3 < db/seed.sql
./server &
curl localhost:3000/articles/1.json
```

The model in `fixtures/real-blog/app/models/article.rb` is now in
`app/v2/article.go`, and the blog's own tests came along too: run them with
`go test ./...`.

### See how ready a Rails app is

`roundhouse check` reads an app without starting it and lists what Roundhouse
can't convert yet, with the file and line. Try it on [Lobsters](https://github.com/lobsters/lobsters),
or on an app of yours:

```console
$ workbench clone https://github.com/lobsters/lobsters
$ target/debug/roundhouse check --continue /workspace/lobsters
...
  12. [1×] send_dispatch_failed:no-known-method--to-i--on-IPAddr ...
       app/controllers/banned_ips_controller.rb:43:24
         no known method `to_i` on IPAddr
         | [ip.ipv4? ? 4 : 6, ip.to_i]
...
roundhouse-check: /workspace/lobsters — 0 parse error(s), 17 error(s), 1391 warning(s), ...
```

That took 2 seconds. It needs `target/debug/roundhouse` from the example above.

### Test a change to Roundhouse

Start with one test file, then one language, then everything:

```sh
cargo test --locked --test emit_python     # one test file
bin/rh verify --toolchain go               # one language's suite
bin/rh verify --all                        # the whole default suite (see Disk and memory)
```

The test file took 2 seconds with Roundhouse already built. After an edit to the
compiler's source, Cargo rebuilds Roundhouse first, and the same command took 2
minutes 43 seconds. The Go suite took 4 minutes 21 seconds.

### Give the work to a script or a coding agent

Every command also works from outside the container, without opening a shell in
it. Run this on your own machine, in the folder with `compose.yaml`:

```sh
docker compose exec -T -w /workspace/roundhouse workbench bin/rh verify --toolchain go
```

It exits with the command's own status, so a script or an agent can tell
whether the tests passed. The checkout and caches stay in their volumes when
the container is replaced, so the next task doesn't start from a cold build.

### Run Claude Code in the container

The image doesn't include [Claude Code](https://claude.com/claude-code), but
Node is there to install it with. Run this once, inside the container:

```sh
npm install -g --prefix /cache/claude @anthropic-ai/claude-code
```

Then start it from your checkout, and sign in the first time:

```sh
cd /workspace/roundhouse
CLAUDE_CONFIG_DIR=/cache/claude/config /cache/claude/bin/claude
```

The program and its settings, your sign-in included, are in the `cache` volume,
so a new container still has them. Run the install again to update it.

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
| `mongo` | MongoDB 8.0, a one-node replica set `rs0` | `MONGODB_URI=mongodb://mongo:27017/?replicaSet=rs0`, with no database. Flatcar reads its database from the URI, so name one on the command: `MONGODB_URI="mongodb://mongo:27017/flatcar_development?replicaSet=rs0" bin/rails server`. Its tests use `MONGODB_HOST=mongo:27017` and `LANE=workbench`, and need nothing set |

`mongod` 8.0 is also in every image, for suites that start a server of their own,
like [spinel-mongo](https://github.com/baron-hines/spinel-mongo)'s live tests. It
doesn't run by itself.

## What's kept where

| Path | Volume | Holds |
|---|---|---|
| `/workspace` | `workspace` | your checkouts, with their `target/` and generated fixtures |
| `/cache/cargo` | `cache` | `CARGO_HOME`: the crates registry and git dependencies |
| `/cache/gems` | `cache` | `GEM_HOME`: roundhouse's test gems (`workbench ci-prep`) and gems you `gem install` |
| `/cache/app-gems` | `cache` | each app's bundle, in a folder named for its path. The image's `bundle` sets the app's own path in its `.bundle/config` (kept out of git) before it runs, so an app's gems never reach `GEM_HOME`, where roundhouse's tests would read them as source (a second rack broke 17 of them). It leaves roundhouse checkouts, apps with a path already and runs with `BUNDLE_PATH` alone; `WORKBENCH_APP_GEMS=off` turns it off |
| `/cache/target` | `cache` | build output for throwaway checkouts (set `CARGO_TARGET_DIR` to a folder here) |
| `/cache/tmp` | `cache` | `TMPDIR` (a full suite can run a small `/tmp` out of inodes) |
| `/cache/claude` | `cache` | Claude Code and its settings, if you [install it](#run-claude-code-in-the-container) |
| `/cache/go`, `gradle`, `nuget`, `uv`, `mix`, `hex` | `cache` | each target's package cache |

### Disk and memory

Run the full suite with `bin/rh verify --all`. It links all of roundhouse's
`tests/` into one binary: about 9 GB of build output. A plain `cargo test` links
one ~300 MB binary for each of the ~1,600 files instead, about 500 GB. On a
checkout without `--all`, `workbench test-batches` runs the same tests 100 files
at a time and deletes each batch's binaries before the next.

**Building the tests takes a lot of memory.** One compile of roundhouse's library
peaks at about 12.4 GB, and the full suite runs two at once, so 12 and 18 GB
containers had a compiler killed. With `WORKBENCH_MEMORY=32g` and
`WORKBENCH_CPUS=6` in `.env`, the first full run took 34 minutes 38 seconds, 8 of
them compiling.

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

---

· Written by Claude Opus with [Claude Code](https://claude.com/claude-code) ·
