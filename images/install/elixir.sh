#!/usr/bin/env bash
# Erlang/OTP and Elixir from builds.hex.pm (the builds setup-beam uses), for the
# elixir target.
set -euo pipefail
: "${OTP_VERSION:?}" "${ELIXIR_VERSION:?}"
work=$(mktemp -d)
# shellcheck source=/dev/null
release=$(. /etc/os-release && echo "ubuntu-$VERSION_ID")
curl -fsSL "https://builds.hex.pm/builds/otp/amd64/$release/OTP-${OTP_VERSION}.tar.gz" | tar -xz -C "$work"
# Install rewrites the release's scripts for the directory it sits in, so move first.
mv "$work"/OTP-* /opt/otp
/opt/otp/Install -minimal /opt/otp >/dev/null
curl -fsSL "https://builds.hex.pm/builds/elixir/v${ELIXIR_VERSION}-otp-${OTP_VERSION%%.*}.zip" -o "$work/elixir.zip"
mkdir -p /opt/elixir && unzip -q "$work/elixir.zip" -d /opt/elixir
rm -rf "$work"
PATH=/opt/otp/bin:/opt/elixir/bin:$PATH elixir --version
