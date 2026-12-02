#!/usr/bin/env bash
# Swift from swift.org, signature checked, for the swift target. The same
# download and dependencies as Roundhouse's scripts/ci-swift-install.
set -euo pipefail
: "${SWIFT_VERSION:?}"
apt-get update -qq && apt-get install -y -qq --no-install-recommends \
  binutils binutils-gold gnupg2 libc6-dev libcurl4-openssl-dev libedit2 libpython3-dev \
  libsqlite3-0 libxml2-dev libncurses-dev libz3-dev pkg-config zlib1g-dev >/dev/null
# shellcheck source=/dev/null
platform="ubuntu$(. /etc/os-release && echo "$VERSION_ID")"
url="https://download.swift.org/swift-${SWIFT_VERSION}-release/${platform//./}/swift-${SWIFT_VERSION}-RELEASE/swift-${SWIFT_VERSION}-RELEASE-${platform}.tar.gz"
work=$(mktemp -d)
curl -fsSL --retry 3 "$url" -o "$work/swift.tar.gz"
curl -fsSL --retry 3 "$url.sig" -o "$work/swift.tar.gz.sig"
curl -fsSL --retry 3 --compressed https://www.swift.org/keys/all-keys.asc -o "$work/keys.asc"
export GNUPGHOME="$work/gnupg"; mkdir -m 700 "$GNUPGHOME"
gpg --batch --quiet --import "$work/keys.asc"
gpg --batch --verify "$work/swift.tar.gz.sig" "$work/swift.tar.gz"
mkdir -p /opt/swift && tar -xzf "$work/swift.tar.gz" -C /opt/swift --strip-components=1
rm -rf "$work"
/opt/swift/usr/bin/swift --version
