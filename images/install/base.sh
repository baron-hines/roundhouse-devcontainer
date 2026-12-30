#!/usr/bin/env bash
# Installs the base image's toolchains. Runs as root during the image build,
# with the versions from versions.env in the environment.
set -euo pipefail
: "${RUST_TOOLCHAIN:?}" "${RUBY_VERSION:?}" "${NODE_VERSION:?}" "${SPINEL_COMMIT:?}"
: "${RAILS_VERSION:?}" "${SEQUEL_VERSION:?}" "${MONGODB_VERSION:?}"
[ "$(dpkg --print-architecture)" = amd64 ] || { echo "only amd64 is built" >&2; exit 1; }
jobs=$(nproc)
work=$(mktemp -d)

# Node, for the TypeScript lane and JavaScript tooling.
curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
  | tar -xJ -C /usr/local --strip-components=1 --exclude CHANGELOG.md --exclude README.md --exclude LICENSE

# Rust through rustup. The toolchain Roundhouse pins is installed; a checkout
# that pins another one has rustup fetch it into /opt/rustup at first use.
export RUSTUP_HOME=/opt/rustup CARGO_HOME=/opt/cargo
curl -fsSL https://sh.rustup.rs | sh -s -- -y --no-modify-path --profile minimal \
  --default-toolchain "$RUST_TOOLCHAIN" --component rustfmt --component clippy

# MRI Ruby, built by ruby-build into /usr/local. After Rust, with rustc on the
# PATH: Ruby's build leaves YJIT out without it, and Roundhouse's tests use YJIT.
export PATH="/opt/cargo/bin:$PATH"
git clone -q --depth 1 https://github.com/rbenv/ruby-build.git "$work/ruby-build"
RUBY_CONFIGURE_OPTS=--disable-install-doc MAKE_OPTS="-j$jobs" \
  "$work/ruby-build/bin/ruby-build" "$RUBY_VERSION" /usr/local
ruby --yjit -e 'exit RubyVM::YJIT.enabled?' || { echo "Ruby was built without YJIT" >&2; exit 1; }
# The default suite's gems (roundhouse docs/development/README.md), in the image's
# own gem dir, which stays on the path when GEM_HOME points at /cache/gems.
gem install --no-document "rails:$RAILS_VERSION" "activerecord:$RAILS_VERSION" "sequel:$SEQUEL_VERSION" \
  rails-html-sanitizer sqlite3 bcrypt rack minitest rake bundler

# cargo-nextest, which Roundhouse's full suite runs with.
curl -fsSL https://get.nexte.st/latest/linux | tar -xz -C /usr/local/bin

# Spinel, at the commit Roundhouse's CI was tracking when versions.env was written.
git clone -q https://github.com/matz/spinel.git "$work/spinel"
git -C "$work/spinel" checkout -q "$SPINEL_COMMIT"
make -C "$work/spinel" deps
make -C "$work/spinel" -j"$jobs" all
make -C "$work/spinel" install PREFIX=/usr/local

# mongod, for test suites that start their own (spinel-mongo's live tests). The
# compose file's `mongo` service is separate. From MongoDB's apt repository for
# Ubuntu 24.04 (noble): the one for 26.04 has no 8.0 server.
curl -fsSL "https://pgp.mongodb.com/server-${MONGODB_VERSION%.*}.asc" | gpg --dearmor -o "$work/mongodb.gpg"
echo "deb [arch=amd64 signed-by=$work/mongodb.gpg] https://repo.mongodb.org/apt/ubuntu noble/mongodb-org/${MONGODB_VERSION%.*} multiverse" \
  > /etc/apt/sources.list.d/mongodb.list
chmod 755 "$work"   # apt reads the key as its own user
apt-get update -qq
apt-get install -y -qq --no-install-recommends "mongodb-org-server=$MONGODB_VERSION"
rm -rf /etc/apt/sources.list.d/mongodb.list /var/lib/apt/lists/*

rm -rf "$work"
ruby --version; node --version; /opt/cargo/bin/rustc --version; cargo-nextest --version; spinel --version || true; mongod --version | head -n1
