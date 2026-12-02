#!/usr/bin/env bash
# Crystal from its release tarball, for the crystal target.
set -euo pipefail
: "${CRYSTAL_VERSION:?}"
apt-get update -qq && apt-get install -y -qq --no-install-recommends \
  libpcre2-dev libevent-dev libxml2-dev libgc-dev >/dev/null
mkdir -p /opt/crystal
curl -fsSL "https://github.com/crystal-lang/crystal/releases/download/${CRYSTAL_VERSION}/crystal-${CRYSTAL_VERSION}-1-linux-x86_64.tar.gz" \
  | tar -xz -C /opt/crystal --strip-components=1
/opt/crystal/bin/crystal --version
