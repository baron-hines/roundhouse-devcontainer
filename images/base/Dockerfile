# syntax=docker/dockerfile:1.7
# The base image: what Roundhouse's default suite needs (Rust, MRI Ruby and its
# gems, cargo-nextest, Spinel) plus Node for the TypeScript lane and mongod. Every version
# comes from versions.env; build with scripts/build, not by hand.
FROM ubuntu:26.04

ARG RUST_TOOLCHAIN
ARG RUBY_VERSION
ARG NODE_VERSION
ARG SPINEL_COMMIT
ARG RAILS_VERSION
ARG SEQUEL_VERSION
ARG MONGODB_VERSION

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8

RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends \
      ca-certificates curl git gnupg sudo less procps file jq ripgrep \
      unzip xz-utils zstd bzip2 \
      build-essential clang pkg-config make autoconf bison \
      libssl-dev libyaml-dev libffi-dev zlib1g-dev libreadline-dev libgmp-dev \
      libgdbm-dev libncurses-dev libsqlite3-dev sqlite3 libpq-dev \
      postgresql-client redis-tools \
      libvips42t64 imagemagick libjemalloc-dev \
      python3 python3-venv \
 && rm -rf /var/lib/apt/lists/*

COPY images/install/ /usr/local/lib/workbench/install/
RUN /usr/local/lib/workbench/install/base.sh

# The user. Ubuntu's image ships `ubuntu` as uid 1000; ours is `dev`.
RUN (userdel -r ubuntu 2>/dev/null || true) \
 && useradd -u 1000 -m -s /bin/bash dev \
 && echo 'dev ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/dev \
 && mkdir -p /workspace /cache/cargo /cache/gems /cache/app-gems /cache/tmp /cache/target /cache/locks \
      /cache/go /cache/gradle /cache/nuget /cache/uv /cache/mix /cache/hex /cache/claude \
 && chown -R dev:dev /workspace /cache /opt/rustup /opt/cargo

COPY bin/workbench bin/workbench-entrypoint /usr/local/bin/
# Our `bundle`, first on PATH: it gives each app a gem path of its own, so
# app gems stay out of GEM_HOME, which roundhouse's tests read.
COPY bin/workbench-bundle /usr/local/lib/workbench/bin/bundle

# Caches live under /cache, a volume, so they survive the container. Toolchains
# live in the image. Paths for the variants' toolchains are listed here too, so
# every image has one PATH; a missing directory is harmless. JRuby comes last,
# so MRI's `ruby` and `gem` win.
ENV RUSTUP_HOME=/opt/rustup \
    CARGO_HOME=/cache/cargo \
    GEM_HOME=/cache/gems \
    TMPDIR=/cache/tmp \
    SPINEL=/usr/local/bin/spinel \
    GOPATH=/cache/go \
    GRADLE_USER_HOME=/cache/gradle \
    NUGET_PACKAGES=/cache/nuget \
    UV_CACHE_DIR=/cache/uv \
    MIX_HOME=/cache/mix \
    HEX_HOME=/cache/hex \
    JAVA_HOME=/opt/jdk \
    DOTNET_ROOT=/opt/dotnet \
    DOTNET_CLI_TELEMETRY_OPTOUT=1 \
    DOTNET_NOLOGO=1 \
    PATH=/usr/local/lib/workbench/bin:/cache/cargo/bin:/opt/cargo/bin:/cache/gems/bin:/opt/python/bin:/opt/go/bin:/cache/go/bin:/opt/otp/bin:/opt/elixir/bin:/opt/crystal/bin:/opt/jdk/bin:/opt/gradle/bin:/opt/dotnet:/opt/swift/usr/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/opt/jruby/bin

# Smaller Rust build output, and a floor under free disk. Every file in
# roundhouse's tests/ links its own binary, and one `cargo test` took the
# volumes past 380 GB. No incremental caches; debug info is left to each
# repo's own profiles (roundhouse's tests rely on its file:line backtraces).
# `workbench exec` refuses to start below WORKBENCH_MIN_FREE_GB; `workbench
# clean` caps build output at WORKBENCH_TARGET_GB.
ENV CARGO_INCREMENTAL=0 \
    WORKBENCH_MIN_FREE_GB=100 \
    WORKBENCH_TARGET_GB=100

USER dev
WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/workbench-entrypoint"]
CMD ["sleep", "infinity"]
